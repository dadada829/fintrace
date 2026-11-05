/** 完整 Oracle 输入的真实发布、费用消费和浏览器原格检查；不拦截或改写响应。 */
import { existsSync, readFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { base, chrome, chromium, setup, checkLayout } from "./p7_f4_browser_support.mjs";

const [manifestPath, inputPath, outDir] = process.argv.slice(2);
const { manifest, api, login, save } = setup(manifestPath, outDir);
if (existsSync(path.join(outDir, "browser.json"))) throw new Error("请保留已有浏览器结果，使用新目录");
const input = JSON.parse(readFileSync(inputPath, "utf8"));
const expected = input.target.snapshot.facts.filter(f => f.source.normalization_proof);
const checks = [];
const errors = [];
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
  if (!ok) throw new Error(name);
};
const requestPath = path.join(outDir, "create-request.json");
let request;
if (existsSync(requestPath)) request = JSON.parse(readFileSync(requestPath, "utf8"));
else {
  request = {
    kind: "due_diligence",
    diligence: { create_request_id: randomUUID(), input_sha256: manifest.b3_input_sha256 },
    budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
  };
  save("create-request.json", request);
}
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
page.on("pageerror", error => errors.push(error.message));
let failure = null;
let runId;
try {
  const receiptPath = path.join(outDir, "created-run.json");
  if (existsSync(receiptPath)) {
    runId = JSON.parse(readFileSync(receiptPath, "utf8")).run_id;
    record("复用已创建的真实任务，未再次发送创建请求", true, { run_id: runId });
  }
  else {
    const response = await fetch(base + "/api/v1/p7/runs", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${manifest.principals["fe-owner"].token}`,
        "Content-Type": "application/json", Origin: base,
      },
      body: JSON.stringify(request),
    });
    record("完整真实输入创建受理", response.ok, { status: response.status });
    runId = (await response.json()).data.run_id;
    save("created-run.json", { run_id: runId, input_sha256: request.diligence.input_sha256,
      schema: manifest.schema, evidence_kind: "real Oracle B3 rules-only publication" });
  }
  let snapshot;
  for (let attempt = 0; attempt < 120; attempt++) {
    snapshot = await api(`/p7/runs/${runId}`);
    if (["succeeded", "failed", "canceled"].includes(snapshot.status)) break;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  save("run.json", snapshot);
  record("实际工作流成功并发布报告", snapshot.status === "succeeded" && snapshot.report.readable);
  const cost = await api(`/p7/runs/${runId}/cost`);
  save("cost.json", cost);
  record("模型调用与用量为零", cost.zero_model_confirmed && cost.calls.length === 0 &&
    cost.budget.spent.tokens === "0" && cost.budget.spent.tool_calls === "0");
  const document = await api(`/p7/runs/${runId}/report`);
  const report = document.payload.report;
  record("发布报告绑定完整登记输入", report.input_sha256 === manifest.b3_input_sha256);
  record("三条真实归一费用全部产生报告声明", expected.length === 3 && expected.every(f =>
    report.claims.some(c => c.source_kind === "fact" && c.source_id === f.fact_id && c.value === f.value)));
  const reviews = report.rules.filter(r => r.code === "R13");
  record("相邻两个年度真实计算，最早年度保留缺口",
    reviews.filter(r => r.outcome === "clear").length === 2 &&
    reviews.some(r => r.period.end === "2022-05-31" && r.reason === "missing_input") &&
    reviews.find(r => r.period.end === "2024-05-31").measures.find(m => m.name === "change_amount").value === "9000000");
  await login(page, `/reports/${runId}`);
  await page.locator("#report-title").waitFor();
  const ratioIndex = report.claims.findIndex(c => c.unit === "ratio");
  const ratio = page.locator(".claim").nth(ratioIndex);
  record("比率不附加货币单位且保留原始小数", (await ratio.innerText()).includes("无量纲") &&
    !(await ratio.locator(".claim__value").innerText()).includes("USD") &&
    (await ratio.locator(".claim__value").innerText()).includes(report.claims[ratioIndex].value));
  for (const [name, width, height] of [["desktop", 1440, 900], ["tablet", 768, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    const size = await checkLayout(page);
    record(`${name} 真实费用报告无页面横向溢出`, size.scrollWidth <= size.width, size);
    await page.screenshot({ path: path.join(outDir, `${name}-report.png`), fullPage: true });
  }
  for (const fact of expected) {
    const index = report.claims.findIndex(c => c.source_kind === "fact" && c.source_id === fact.fact_id);
    const claim = report.claims[index];
    const detail = (await api(`/p7/runs/${runId}/claims/${claim.claim_id}`)).claim;
    record(`${fact.period.end} API 原值、费用及新证明摘要正确`,
      detail.source.raw_text === fact.source.raw_text &&
      detail.source.normalization_proof.version === "p5-b3-note-value-v2" &&
      detail.source.normalization_proof.source_value === fact.source.cell_value &&
      detail.source.normalization_proof.qualified_value === fact.value &&
      !Object.hasOwn(detail.source.normalization_proof, "payload_json"));
    const article = page.locator(".claim").nth(index);
    await article.getByRole("button", { name: "展开计算依据", exact: true }).click();
    await article.locator(".normalization-values").waitFor();
    const values = await article.locator(".normalization-values dd").allTextContents();
    record(`${fact.period.end} 浏览器保留原值与费用字符串`,
      values[0] === fact.source.cell_value && values[1] === fact.value, values);
    await article.getByRole("link", { name: "查看原文", exact: true }).first().click();
    await page.locator(".source-cell--target").waitFor();
    record(`${fact.period.end} 实际进入对应原格`,
      (await page.locator(".source-cell--target").allTextContents()).some(t => t.includes(fact.source.raw_text)));
    await page.screenshot({ path: path.join(outDir, `source-${fact.period.end}.png`), fullPage: true });
    await page.goBack();
    await page.locator("#report-title").waitFor();
  }
  const derivedIndex = report.claims.findIndex(c => c.formula_id === "p5-rule:R13:change_amount" && c.period.end === "2024-05-31");
  const derived = (await api(`/p7/runs/${runId}/claims/${report.claims[derivedIndex].claim_id}`)).claim;
  record("派生差额的两期输入均有精确引用", derived.inputs.length === 2 && derived.inputs.every(i =>
    i.citation_ids.length === 1 && i.source.normalization_proof && i.source.raw_text));
  const article = page.locator(".claim").nth(derivedIndex);
  await article.getByRole("button", { name: "展开计算依据", exact: true }).click();
  await article.locator(".normalization-values").first().waitFor();
  record("派生金额在浏览器展开两期真实费用来源", await article.locator(".normalization-values").count() === 2);
  await article.screenshot({ path: path.join(outDir, "calculation-inputs.png") });
  record("真实页面没有 JavaScript 异常", errors.length === 0, errors);
  save("publication.json", { run_id: runId, input_sha256: report.input_sha256,
    report_sha256: document.published_sha256, claims: report.claims.length,
    citations: report.citations.length, annual_reviews: reviews, source_facts: expected.map(f => f.fact_id) });
} catch (error) {
  failure = String(error);
  console.error(failure);
  process.exitCode = 1;
} finally {
  save("browser.json", { run_id: runId, base, checks, errors, failure,
    evidence_kind: "real Oracle B3 publication and original-cell navigation; no response interception" });
  await browser.close();
}
