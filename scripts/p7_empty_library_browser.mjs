import assert from "node:assert/strict";
import { createHash, randomUUID } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { chromium } from "../frontend/node_modules/playwright-core/index.mjs";

const [manifest, phase] = process.argv.slice(2);
const { base, pdf, sha, owner, owner_p7: operator, peer, peer_product: peerProduct, reference, targets, out, unreviewed_pdf: unreviewedPdf, run_id: publishedRun, doc_id: publishedDoc, rejected_runs: rejectedRuns = [], historical, cash_reference: cashReference } = JSON.parse(await readFile(manifest, "utf8"));
const { ticker, fiscal_year: fiscalYear, source_version: sourceVersion, issuer_name: issuer, exchange_namespace: market } = reference.review;
const pageNumber = reference.page;
const save = (name, data) => writeFile(join(out, `${name}.json`), JSON.stringify(data, null, 2), { flag: "wx" });
const digest = (data) => createHash("sha256").update(data).digest("hex");
const browser = await chromium.launch({ executablePath: process.env.FINTRACE_BROWSER ?? "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true });
const storageState = join(dirname(manifest), "browser-state.json");
const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, ...(phase === "finish" ? { storageState } : {}) });
page.setDefaultTimeout(30_000);
const httpOK = (response, method, suffix) => response.request().method() === method && new URL(response.url()).pathname.endsWith(suffix) && response.ok();
const data = async (response) => (await (await response).json()).data;

async function signInProduct() {
  const field = page.getByLabel("产品访问令牌");
  await field.fill(owner);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await page.getByRole("button", { name: "切换产品身份" }).waitFor();
}

const authorization = (token) => ({ Authorization: `Bearer ${token}` });
const p7 = "/api/v1/p7";
const screenshot = (name) => page.screenshot({ path: join(out, `${name}.png`), fullPage: true });

async function pollProduct(path, isDone) {
  const deadline = Date.now() + 480_000;
  let last;
  while (Date.now() < deadline) {
    const response = await page.request.get(`${base}/api/v1${path}`, { timeout: 6_000 }).catch(() => null);
    if (response?.ok()) {
      last = await data(response);
      if (isDone(last)) return last;
    } else if (response && response.status() < 500) {
      throw new Error(`${path} returned ${response.status()}`);
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  throw new Error(`${path} did not finish: ${JSON.stringify(last)}`);
}

async function uploadPdf(path, expectedSha, prefix) {
  await page.locator('input[type="file"]').setInputFiles(path);
  const uploaded = page.waitForResponse((r) => httpOK(r, "POST", "/documents"));
  await page.getByRole("button", { name: /上传/ }).click();
  const { job_id } = await data(uploaded);
  await save(`${prefix}-start`, { sha: expectedSha, job_id });
  const ingested = await pollProduct(`/ingest-jobs/${job_id}`, (state) => !["pending", "running"].includes(state.status));
  await save(`${prefix}-ingest`, ingested);
  assert.equal(ingested.status, "succeeded");
  return { doc_id: ingested.doc_id, source_sha256: expectedSha, source_version: 1 };
}

async function collectEvents(path, after = 0, stopAfter = Infinity) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 120_000);
  const headers = { ...authorization(operator), "Last-Event-ID": String(after) };
  const records = [];
  try {
    const response = await fetch(base + path + "/stream", { headers, signal: controller.signal });
    assert.equal(response.status, 200);
    let buffer = "";
    for await (const chunk of response.body.pipeThrough(new TextDecoderStream())) {
      buffer += chunk;
      for (let index; (index = buffer.indexOf("\n\n")) !== -1;) {
        const frame = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        if (/^:/.test(frame)) continue;
        const event = /^event: (.*)$/m.exec(frame)?.[1];
        const id = Number(/^id: (\d+)$/m.exec(frame)?.[1]);
        assert.ok(event && Number.isSafeInteger(id), frame);
        records.push({ event, id });
        if (records.length === stopAfter) {
          controller.abort();
          return records;
        }
      }
    }
    return records;
  } finally {
    clearTimeout(timer);
    controller.abort();
  }
}

async function openAskCell(trigger, name) {
  const pdfResponse = page.waitForResponse((r) => httpOK(r, "GET", "/source-pdf"));
  await trigger.focus();
  await trigger.press("Enter");
  const reader = page.getByRole("complementary", { name: "来源原文" });
  await reader.getByRole("img", { name: `PDF 第 ${pageNumber} 页` }).waitFor();
  const marker = reader.getByRole("note", { name: `PDF 目标区域，第 ${pageNumber} 页` });
  await marker.waitFor();
  assert.equal(await reader.evaluate((panel) => panel.contains(document.activeElement)), true);
  await reader.getByRole("button", { name: "回到目标" }).click();
  await page.waitForFunction(() => {
    const target = document.querySelector(".ask-reader [data-pdf-target]");
    const stage = target?.closest(".pdf-stage");
    if (!target || !stage) return false;
    const item = target.getBoundingClientRect();
    const view = stage.getBoundingClientRect();
    return item.width > 0 && item.left >= view.left && item.right <= view.right && item.top >= view.top && item.bottom <= view.bottom;
  });
  const response = await pdfResponse;
  assert.equal(digest(await response.body()), sha);
  const area = await marker.getAttribute("style");
  await reader.screenshot({ path: join(out, `${name}.png`) });
  await page.keyboard.press("Escape");
  await reader.waitFor({ state: "hidden" });
  assert.equal(await trigger.evaluate((button) => document.activeElement === button), true);
  return area;
}

async function finishChain() {
  const uploaded = JSON.parse(await readFile(join(out, "upload-processing.json"), "utf8"));
  const doc = uploaded.doc_id;
  await page.goto(`${base}/acquisitions/import?doc=${doc}`);
  const importHandoff = page.getByRole("link", { name: "核对尽调登记" });
  await importHandoff.waitFor();
  const handoffPath = await importHandoff.getAttribute("href");
  const handoff = new URL(handoffPath, base);
  assert.equal(handoff.pathname, "/tasks/new");
  assert.deepEqual(Object.fromEntries(handoff.searchParams), { doc, sha, version: String(sourceVersion) });
  await page.getByRole("link", { name: "选择此财报提问" }).click();
  await page.waitForURL(`**/ask?doc=${doc}`);
  const response = page.waitForResponse((r) => httpOK(r, "POST", "/conversations"));
  await page.getByRole("button", { name: "开始连续问答" }).click();
  const session = await data(response);
  assert.deepEqual(session.selected_doc_ids, [doc]);
  const turnPath = `/conversations/${session.session_id}/turns`;

  async function ask(question, expected) {
    await page.getByRole("textbox", { name: "问题" }).fill(question);
    const answer = page.waitForResponse((r) => httpOK(r, "POST", turnPath));
    await page.getByRole("button", { name: "提问", exact: true }).click();
    const submitted = await data(answer);
    const article = page.locator("article").filter({ has: page.getByRole("heading", { name: question, exact: true }) });
    await article.getByText(expected).first().waitFor();
    return { article, submitted };
  }

  const current = await ask(`${reference.short_name} ${fiscalYear} 年合并营业收入是多少？`,
    new RegExp(reference.revenue.replaceAll(",", ",?").replace(".", "\\.")));
  const comparison = await ask("那同比下降了多少？",
    new RegExp(reference.yoy_percent.replace(".", "\\.") + "\\s*[%％]"));
  const conversation = await page.request.get(`${base}/api/v1${turnPath}`, { headers: { "X-FinTrace-Answer-View": "1" } });
  assert.equal(conversation.status(), 200);
  const receipt = await data(conversation);
  await save("conversation", { session_id: session.session_id, doc_id: doc, sha,
    turn_ids: [current.submitted.turn_id, comparison.submitted.turn_id], receipt });
  const answer = receipt.items.at(-1).answer;
  const segment = answer.segments.find((item) => item.numeric?.calc_formula?.includes("current"));
  const areas = [];
  for (const [index, [amount, boxes]] of Object.entries(targets).entries()) {
    const ref = segment.source_refs.find((ref) => {
      const source = answer.sources.find((item) => item.source_ref === ref);
      const locator = source?.locators[answer.answer_view.preferred_locators?.[ref] ?? 0];
      return source?.doc_id === doc && source?.document_hash === sha && locator?.page_no === pageNumber &&
        locator.row_idx !== null && locator.col_idx !== null && locator.bbox && boxes.some(([x1, y1, x2, y2]) => {
          const x = (x1 + x2) / 2, y = (y1 + y2) / 2;
          return locator.bbox[0] <= x && x <= locator.bbox[2] && locator.bbox[1] <= y && y <= locator.bbox[3];
        });
    });
    assert.ok(ref, `No cited cell overlays ${amount} on page ${pageNumber}`);
    const trigger = comparison.article.getByRole("button", { name: `${ref} · 数值原格 · 文件第 ${pageNumber} 页`, exact: true }).first();
    areas.push({ amount, ref, region: await openAskCell(trigger, index === 0 ? "ask-yoy-current" : "ask-yoy-prior") });
  }
  assert.ok(areas[0].region && areas[1].region && areas[0].region !== areas[1].region);
  await save("ask-source-regions", areas);

  const createHandoff = page.getByRole("link", { name: "创建尽调任务" });
  assert.equal(await createHandoff.getAttribute("href"), handoffPath);
  await createHandoff.click();
  await page.getByLabel("访问令牌", { exact: true }).fill(operator);
  await page.getByRole("button", { name: "进入工作台" }).click();
  const endpoint = base + p7 + "/inputs/from-document";
  const source = { doc_id: doc, source_sha256: sha, source_version: sourceVersion };
  const wrong = await page.request.post(endpoint, { headers: authorization(operator), data: { ...source, source_version: sourceVersion + 1 } });
  assert.equal(wrong.status(), 422);
  const rejected = { wrong_version: { status: wrong.status(), body: await wrong.json() } };
  if (unreviewedPdf) {
    const unreviewed = JSON.parse(await readFile(join(out, "unreviewed-source.json"), "utf8"));
    const original = await page.request.get(`${base}/api/v1/product-documents/${unreviewed.doc_id}/source-pdf?sha256=${unreviewed.source_sha256}`);
    assert.equal(original.status(), 200);
    assert.equal(digest(await original.body()), unreviewed.source_sha256);
    const refused = await page.request.post(endpoint, { headers: authorization(operator), data: unreviewed });
    assert.equal(refused.status(), 422);
    const refusal = await refused.json();
    assert.equal(refusal.details.reason, "profile_source_unverified");
    rejected.unreviewed = { source: unreviewed, readable: original.status(), status: refused.status(), body: refusal };
  }
  const outsider = await browser.newContext();
  const productSignIn = await outsider.request.post(base + "/api/v1/product-session", {
    headers: { "x-fintrace-request": "1" }, data: { token: peerProduct },
  });
  assert.equal(productSignIn.status(), 200);
  const denied = await outsider.request.post(endpoint, { headers: authorization(peer), data: source });
  assert.equal(denied.status(), 404);

  const registered = page.waitForResponse((r) => httpOK(r, "POST", "/inputs/from-document"));
  await page.getByRole("button", { name: "核对并登记此财报" }).click();
  const input = await data(registered);
  await save("registered-input", input);
  assert.deepEqual(input.source, source);
  assert.equal(input.fiscal_year, fiscalYear);
  assert.equal(input.ticker, ticker);
  assert.equal(input.input.entity_id, uploaded.facts.entity_id);
  const malformed = await page.request.post(endpoint, { headers: authorization(operator), data: { ...source, source_sha256: "0".repeat(64) } });
  assert.equal(malformed.status(), 422);
  const runPayload = { kind: "due_diligence", diligence: { create_request_id: randomUUID(), input_sha256: input.input.input_sha256 },
    budget_limits: { tokens: "30000", tool_calls: "1", replans: "2" } };
  const otherRun = await outsider.request.post(base + p7 + "/runs", { headers: authorization(peer), data: runPayload });
  assert.equal(otherRun.status(), 404);
  const unauthorizedSource = await denied.json();
  const unauthorizedRun = await otherRun.json();
  await outsider.close();
  const noBudget = await page.request.post(base + p7 + "/runs", {
    headers: authorization(operator), data: { ...runPayload, budget_limits: { ...runPayload.budget_limits, tokens: "29999" } },
  });
  assert.equal(noBudget.status(), 422);
  const beforeCreate = await data(await page.request.get(base + p7 + "/runs?kind=due_diligence", { headers: authorization(operator) }));
  assert.equal(beforeCreate.items.length, 0);
  await save("rejected", { ...rejected, wrong_digest: { status: malformed.status(), body: await malformed.json() },
    runs_before_create: beforeCreate.items.length,
    unauthorized_source: unauthorizedSource, unauthorized_run: unauthorizedRun, no_budget: await noBudget.json() });

  await page.getByText(`PDF SHA-256 ${sha}`, { exact: true }).waitFor();
  const submit = page.getByRole("button", { name: "开始分析并生成报告" });
  assert.equal(await submit.isDisabled(), true);
  await page.getByLabel("已确认材料、期间和用量上限").check();
  await screenshot("create-confirmed");
  const accepted = page.waitForResponse((r) => httpOK(r, "POST", "/p7/runs"));
  await submit.click();
  const run = await data(accepted);
  const runPath = p7 + `/runs/${run.run_id}`;
  await save("run-start", run);
  const before = await collectEvents(runPath, 0, 1);
  const during = await page.request.get(base + runPath, { headers: authorization(operator) });
  const executing = await data(during);
  assert.equal(executing.report.state, "not_published");
  assert.equal(await page.getByRole("link", { name: "打开报告", exact: true }).count(), 0);
  const after = await collectEvents(runPath, before.at(-1).id);
  const eventRecords = [...before, ...after];
  await save("run-events", { run_id: run.run_id, resumed_from: before.at(-1).id, events: eventRecords });
  assert.ok(after.length > 0);
  assert.deepEqual(eventRecords.map(({ id }) => id), Array.from({ length: eventRecords.length }, (_, index) => index + 1));
  const stable = await data(await page.request.get(base + runPath, { headers: authorization(operator) }));
  assert.equal(stable.event_watermark, eventRecords.at(-1).id);
  await save("run-completed", stable);
  assert.equal(eventRecords.filter(({ event }) => event === "diligence_report_published").length, 1, `Run ${stable.status}, report ${stable.report.state}`);

  await inspectPublishedReport(run.run_id, doc);
  await page.goto(`${base}/tasks/${run.run_id}/replay`);
  const replayRequest = page.waitForResponse((r) => httpOK(r, "GET", `${runPath}/replay/page`));
  await page.getByLabel("访问令牌", { exact: true }).fill(operator);
  await page.getByRole("button", { name: "进入工作台" }).click();
  await page.getByText(/冻结水位/).first().waitFor();
  const replayed = await data(await page.request.get(base + runPath, { headers: authorization(operator) }));
  assert.equal(replayed.event_watermark, stable.event_watermark);
  assert.equal((await data(replayRequest)).watermark, stable.event_watermark);
  await save("replay-stability", { before: stable.event_watermark, after: replayed.event_watermark });
}

async function inspectPublishedReport(runId, doc) {
  const runPath = `${p7}/runs/${runId}`;
  await page.getByRole("link", { name: "打开报告", exact: true }).click();
  const reportResponse = await page.request.get(base + runPath + "/report", { headers: authorization(operator) });
  assert.equal(reportResponse.status(), 200);
  const report = await data(reportResponse);
  const reportUrl = `${base}/reports/${runId}`;
  await save("new-report", report);
  assert.equal(report.source_run_id, runId);
  assert.equal(report.payload.reader.sections.length, 6);
  assert.equal(report.payload.report.analysis_scope.documents[0].doc_id, doc);
  assert.equal(report.payload.report.analysis_scope.documents[0].file_sha256, sha);
  assert.ok(report.payload.report.rules.some((rule) => rule.outcome === "unassessed"));
  await page.locator(".report-body__section").last().waitFor();
  assert.equal(await page.locator(".report-body__section").count(), 6);
  await screenshot("new-report");
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
  await screenshot("new-report-mobile");
  await page.setViewportSize({ width: 1440, height: 960 });

  const sourceLink = page.locator("article.citation").filter({ hasText: reference.revenue })
    .filter({ hasText: `PDF 第 ${pageNumber} 页 · 区域定位` }).first().getByRole("link", { name: "查看原文" });
  await page.getByRole("navigation", { name: "报告目录" }).getByText("数字与来源").click();
  const sourceFile = `/sources/${doc}/file`;
  const ranged = page.waitForResponse((r) => httpOK(r, "GET", sourceFile));
  await sourceLink.click();
  await page.getByRole("note", { name: `PDF 目标区域，第 ${pageNumber} 页` }).waitFor();
  assert.equal((await ranged).headers().etag, `"${sha}"`);
  const original = await page.request.get(base + runPath + sourceFile, { headers: authorization(operator) });
  assert.equal(original.status(), 200);
  assert.equal(digest(await original.body()), sha);
  await screenshot("report-original-cell");
  if (cashReference) {
    await page.getByRole("link", { name: "返回报告", exact: true }).click();
    await page.waitForURL(reportUrl);
    await page.getByRole("navigation", { name: "报告目录" }).getByText("数字与来源").click();
    const cashLink = page.locator("article.citation").filter({ hasText: cashReference.amount })
      .filter({ hasText: `PDF 第 ${cashReference.page} 页 · 区域定位` }).first().getByRole("link", { name: "查看原文" });
    const cashRange = page.waitForResponse((r) => httpOK(r, "GET", sourceFile));
    await cashLink.click();
    await page.getByRole("note", { name: `PDF 目标区域，第 ${cashReference.page} 页` }).waitFor();
    assert.equal((await cashRange).headers().etag, `"${sha}"`);
    await screenshot("report-cash-flow-cell");
  }
  return { run_id: runId, doc_id: doc, sha256: sha, page: pageNumber, cash_page: cashReference?.page, sections: report.payload.reader.sections.length };
}

async function inspectPublication() {
  const signIn = await page.request.post(base + "/api/v1/product-session", {
    headers: { "x-fintrace-request": "1" }, data: { token: owner },
  });
  assert.equal(signIn.status(), 200);
  async function openTask(runId) {
    await page.goto(`${base}/tasks/${runId}`);
    await page.getByLabel("访问令牌", { exact: true }).fill(operator);
    await page.getByRole("button", { name: "进入工作台" }).click();
  }
  for (const runId of rejectedRuns) {
    await openTask(runId);
    await page.getByText("任务未完成，正文尚未发布", { exact: true }).waitFor();
    assert.equal(await page.getByRole("link", { name: "打开报告", exact: true }).count(), 0);
  }
  let historicalReport;
  if (historical) {
    const path = `${base}${p7}/runs/${historical.run_id}`;
    const get = (suffix = "") => page.request.get(path + suffix, { headers: authorization(operator) });
    await openTask(historical.run_id);
    const before = await data(get());
    const response = await get("/report");
    assert.equal(response.status(), 200);
    const report = await data(response);
    const promptVersion = report.payload.reader.generation.prompt_version;
    assert.equal(promptVersion, "p7-report-writer-prompt-v3");
    assert.equal(report.published_sha256, historical.sha256);
    assert.equal(report.source_run_id, historical.run_id);
    await page.getByRole("link", { name: "打开报告", exact: true }).click();
    await page.locator(".report-body__section").last().waitFor();
    assert.equal(await page.locator(".report-body__section").count(), 6);
    const after = await data(get());
    assert.equal(after.event_watermark, before.event_watermark);
    historicalReport = { run_id: historical.run_id, prompt_version: promptVersion,
      sha256: report.published_sha256, sections: 6, event_watermark: after.event_watermark };
  }
  await openTask(publishedRun);
  const publication = await inspectPublishedReport(publishedRun, publishedDoc);
  await save("browser-publication", { ...publication, rejected_runs_without_report_link: rejectedRuns, historical_report: historicalReport });
}

try {
  if (phase === "upload") {
    const pages = {};
    for (const path of ["/ask", "/tasks/new", "/acquisitions/import"]) {
      pages[path] = (await page.goto(base + path)).status();
      assert.equal(pages[path], 200, path);
    }
    await save("next-routes", pages);
    await signInProduct();
    const ingested = await uploadPdf(pdf, sha, "upload");
    await page.goto(`${base}/acquisitions/import?doc=${ingested.doc_id}`);
    const processing = (statuses) => pollProduct(`/documents/${ingested.doc_id}/processing`, (state) => statuses.includes(state.facts.status));
    let state = await processing(["awaiting_entity", "succeeded", "failed"]);
    if (state.facts.status === "awaiting_entity") {
      await save("upload-issuer-pending", state.facts);
      await page.getByLabel("证券市场").selectOption(market);
      await page.getByLabel("证券代码").fill(ticker);
      await page.getByLabel("发行人正式名称").fill(issuer);
      await page.getByLabel("原件核对依据").fill(`已核对同版 PDF 封面的公司代码、发行人全称及 ${fiscalYear} 年年度报告标题。`);
      const confirmed = page.waitForResponse((r) => httpOK(r, "POST", "/confirm-entity"));
      await page.getByRole("button", { name: "确认主体并继续" }).click();
      await save("upload-issuer-confirmed", await data(confirmed));
      state = await processing(["succeeded", "failed"]);
    }
    await save("upload-processing", state);
    assert.equal(state.facts.status, "succeeded");
    assert.ok(state.facts.result.commit.written > 0);
    await page.getByRole("link", { name: "核对尽调登记" }).waitFor();
    await page.screenshot({ path: join(out, "upload.png"), fullPage: true });
    if (unreviewedPdf) {
      await page.goto(`${base}/acquisitions/import`);
      const unreviewed = await uploadPdf(unreviewedPdf, digest(await readFile(unreviewedPdf)), "unreviewed");
      await save("unreviewed-source", unreviewed);
    }
    await page.context().storageState({ path: storageState });
  } else if (phase === "publication") {
    await inspectPublication();
  } else {
    await finishChain();
  }
} catch (error) {
  await save(`${phase}-failure`, { error: String(error), url: page.url(), contents: await page.locator("body").innerText().catch(() => "") });
  await page.screenshot({ path: join(out, `${phase}-failure.png`), fullPage: true }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
