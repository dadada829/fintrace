/** F4 真实前端创建→配置模型→发布→来源→回放。已有 created-run.json 时只恢复检查。 */
import { copyFileSync, existsSync, readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { chromium, chrome, base, setup, navTasks, checkLayout } from "./p7_f4_browser_support.mjs";

const [manifestPath, outDir] = process.argv.slice(2);
const { manifest, save, api, login } = setup(manifestPath, outDir);
if (existsSync(path.join(outDir, "browser-checks.json"))) {
  copyFileSync(path.join(outDir, "browser-checks.json"), path.join(outDir, `browser-checks-before-${Date.now()}.json`));
}
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const checks = [];
const errors = [];
const writes = [];
const snapshots = [];
let runId;
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
};
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (request.url().includes("/api/v1/") && !["GET", "HEAD", "OPTIONS"].includes(request.method())) writes.push({ method: request.method(), path: new URL(request.url()).pathname });
});
page.on("response", async response => {
  if (/\/api\/v1\/p7\/runs\/[a-f0-9-]{36}$/.test(new URL(response.url()).pathname)) {
    try { const data = (await response.json()).data; snapshots.push({ run_id: data.run_id, watermark: data.event_watermark, observed_at: Date.now() }); } catch { /* response aborted during navigation */ }
  }
});
const screenshot = name => page.screenshot({ path: path.join(outDir, name + ".png") });
async function layout(name) {
  const result = await checkLayout(page);
  record(name, result.sidebarX === 0 && result.mainX >= result.sidebarWidth && result.scrollWidth <= result.width, result);
}
try {
  await login(page);
  await page.locator(".task-table tbody tr").first().waitFor();
  await screenshot("desktop-tasks");
  await layout("桌面任务与左侧导航");
  const receiptPath = path.join(outDir, "created-run.json");
  if (existsSync(receiptPath)) {
    runId = JSON.parse(readFileSync(receiptPath, "utf8")).run_id;
    console.log(`RESUME existing run ${runId}; no additional model task`);
    await page.locator(`a[href='/tasks/${runId}']`).click();
  } else {
    const attempts = readdirSync(path.dirname(outDir), { withFileTypes: true })
      .filter(entry => entry.isDirectory())
      .map(entry => path.join(path.dirname(outDir), entry.name, "created-run.json"))
      .filter(file => existsSync(file));
    if (attempts.length >= 3) throw new Error("F4 模型验证已达到最多三次、每次 30000 tokens 的上限；禁止继续自动创建");
    await page.getByRole("link", { name: "创建任务", exact: true }).click();
    await page.locator(".input-option").filter({ hasText: "Apple Inc." }).getByRole("radio").check();
    await page.getByLabel("分析并生成报告正文", { exact: false }).check();
    await page.locator("#budget-tokens").fill("30000");
    await page.locator("#budget-tool_calls").fill("1");
    await page.locator("#budget-replans").fill("2");
    await screenshot("desktop-create");
    await page.evaluate(() => {
      window.__f4Events = {};
      new MutationObserver(() => {
        if (!/^\/tasks\/[a-f0-9-]{36}$/.test(location.pathname)) return;
        for (const event of document.querySelectorAll(".event")) {
          const id = Number(event.querySelector(".event__id")?.textContent.replace("#", ""));
          const created = event.querySelector("time")?.getAttribute("datetime");
          if (id && created && !window.__f4Events[id]) window.__f4Events[id] = { event_id: id, created_at: created, observed_at: Date.now() };
        }
      }).observe(document.body, { subtree: true, childList: true, characterData: true });
    });
    const accepted = page.waitForResponse(response => new URL(response.url()).pathname === "/api/v1/p7/runs" && response.request().method() === "POST");
    await page.locator("form button[type=submit]").click();
    const response = await accepted;
    const body = await response.json();
    if (response.status() !== 202) throw new Error(`create HTTP ${response.status()}`);
    runId = body.data.run_id;
    save("created-run.json", { run_id: runId, schema: manifest.schema, base, limits: { tokens: "30000", tool_calls: "1", replans: "2" }, created_at: new Date().toISOString() });
    record("前端受理真实模型任务并保留运行身份", !!runId, { run_id: runId });
    await page.locator(".task-head").waitFor();
    await context.setOffline(true);
    await new Promise(resolve => setTimeout(resolve, 2100));
    await context.setOffline(false);
  }
  const started = Date.now();
  let snapshot;
  do {
    snapshot = await api(`/p7/runs/${runId}`);
    if (["succeeded", "failed", "canceled", "suspended"].includes(snapshot.status) || snapshot.workflow?.block_reason === "unconfirmed_calls") break;
    await new Promise(resolve => setTimeout(resolve, 2000));
  } while (Date.now() - started < 360000);
  save("final-snapshot.json", snapshot);
  record("真实任务完成并使创建者可读报告", snapshot.status === "succeeded" && snapshot.report.readable, { run_id: runId, status: snapshot.status, watermark: snapshot.event_watermark });
  if (snapshot.status !== "succeeded") throw new Error("模型任务未成功；保留运行收据，不自动重复付费创建");
  await page.locator(".live--complete").waitFor({ timeout: 30000 });
  const events = await api(`/p7/runs/${runId}/events?after=0&limit=256`);
  const ids = await page.locator(".event__id").allTextContents();
  record("断线后 SSE 追平全部事件且无重复", ids.length === events.events.length && new Set(ids).size === ids.length && ids.at(-1) === `#${snapshot.event_watermark}`, { rendered: ids.length, watermark: snapshot.event_watermark });
  const observed = await page.evaluate(() => Object.values(window.__f4Events ?? {}));
  const first = snapshots.find(item => item.run_id === runId);
  save("event-latency.json", { boundary: "server event created_at (transaction timestamp, includes commit delay) -> DOM event insertion; not exact commit time", initial_snapshot: first ?? null, samples: observed.filter(item => item.event_id > (first?.watermark ?? snapshot.event_watermark)).map(item => ({ ...item, ms: item.observed_at - Date.parse(item.created_at) })) });
  save("events.json", events);
  await screenshot("desktop-task-complete");

  await page.getByRole("link", { name: "阅读已发布报告", exact: true }).click();
  await page.locator(".report-body").waitFor();
  const report = await api(`/p7/runs/${runId}/report`);
  const reader = report.payload.reader;
  const delta = reader.metrics.find(metric => metric.label === "毛利率变化");
  record("修正版正文含六节并使用百分点差额", reader.generation.prompt_version === "p7-report-writer-prompt-v3" && reader.sections.length === 6 && delta.unit === "percentage_point" && delta.display === "0.70 个百分点", { sections: reader.sections.length, paragraphs: reader.sections.reduce((n, section) => n + section.paragraphs.length, 0), delta });
  const narrative = reader.sections.flatMap(section => section.paragraphs.map(paragraph => paragraph.text)).join("\n");
  record("正文未将毛利率差额写成百分比", !/0[.]70\s*[%％]/.test(narrative), null);
  const metricInputs = await page.evaluate(() =>
    [...document.querySelectorAll(".report-metrics__list li")].map(li => ({
      label: li.querySelector("strong")?.textContent ?? "",
      links: li.querySelectorAll("a[href^='#claim-']").length,
      formula: li.querySelector(".report-note")?.textContent ?? "",
    })),
  );
  record(
    "每个派生指标都展开全部登记输入和公式",
    metricInputs.length === reader.metrics.length &&
      metricInputs.every(item => item.links >= 1 && /公式/.test(item.formula)),
    { metrics: metricInputs.length, sample: metricInputs.slice(0, 2) },
  );
  record("实际模型用量与预算账本一致", reader.generation.usage.total_tokens === Number(snapshot.budget_snapshot.tokens.spent) && Number(snapshot.budget_snapshot.tokens.spent) <= 30000 && Number(snapshot.budget_snapshot.tool_calls.spent) === 1, reader.generation);
  save("new-report.json", report);
  await screenshot("desktop-report");
  await layout("桌面报告布局");
  const htmlLink = page.locator("a[href*='/source/']").first();
  await htmlLink.click();
  await page.locator(".source-cell--target").waitFor();
  const sourceValue = (await page.locator(".source-cell--target").innerText()).trim();
  record("报告可进入真实 HTML 表格目标", /\d/.test(sourceValue), { value: sourceValue });
  await screenshot("desktop-html-source");
  await page.locator(".breadcrumb").getByRole("link", { name: "报告", exact: true }).click();
  await page.locator(".report-body").waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await layout("手机报告布局");
  await screenshot("mobile-report");
  await navTasks(page);
  await layout("手机任务布局");
  await screenshot("mobile-tasks");
  await page.locator(`a[href='/tasks/${runId}']`).click();
  await page.locator(`a[href='/tasks/${runId}/replay']`).click();
  await page.locator(".event-list li").first().waitFor();
  await page.getByRole("heading", { name: "费用与预算", exact: true }).waitFor();
  await layout("手机真实回放布局");
  await screenshot("mobile-replay");
  const beforeRead = await api(`/p7/runs/${runId}`);
  await page.setViewportSize({ width: 1440, height: 900 });
  await layout("桌面真实回放布局");
  await screenshot("desktop-replay");
  await page.locator("#primary-nav").getByRole("link", { name: "审批与签核", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: "审批与签核", exact: true }).waitFor();
  await layout("键盘可进入桌面审批");
  await screenshot("desktop-approvals");
  await page.setViewportSize({ width: 390, height: 844 });
  await layout("手机审批布局");
  await screenshot("mobile-approvals");
  const afterRead = await api(`/p7/runs/${runId}`);
  record("报告、回放和审批浏览不新增任务消费", JSON.stringify(beforeRead.budget_snapshot) === JSON.stringify(afterRead.budget_snapshot) && beforeRead.event_watermark === afterRead.event_watermark, null);

  await navTasks(page);
  const pdfRun = manifest.runs["fe-owner"].find(id => manifest.run_inputs[id] === "pdf");
  await page.locator(`a[href='/reports/${pdfRun}']`).click();
  await page.locator("a[href*='/source/']").first().click();
  await page.locator("[data-pdf-target]").waitFor();
  await page.waitForFunction(() => document.querySelector("[data-pdf-target]")?.getBoundingClientRect().width > 0);
  record("真实 PDF 手机目标仍可定位", (await page.locator(".pdf-summary").innerText()).includes("3,953,624"), { expected_page: 85, expected_value: "3,953,624" });
  await layout("手机 PDF 阅读布局");
  await screenshot("mobile-pdf-source");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForFunction(() => document.querySelector("[data-pdf-target]")?.getBoundingClientRect().width > 0);
  await screenshot("desktop-pdf-source");
  await layout("桌面 PDF 阅读布局");

  const historicalRun = manifest.runs["fe-owner"].find(id => manifest.run_inputs[id] === "historical");
  await navTasks(page);
  await page.locator(`a[href='/reports/${historicalRun}']`).click();
  await page.getByText("正文未生成", { exact: false }).first().waitFor();
  const historicalText = await page.locator("body").innerText();
  record(
    "历史无正文报告明确提示缺口",
    historicalText.includes("正文未生成") &&
      historicalText.includes("尚未生成连贯的报告正文") &&
      !historicalText.includes("正文已生成"),
    { run_id: historicalRun },
  );
  await page.setViewportSize({ width: 390, height: 844 });
  await layout("手机历史报告布局");
  await screenshot("mobile-historical-report");
  await page.setViewportSize({ width: 1440, height: 900 });

  record("所有页面无未处理异常", errors.length === 0, errors);
  record("浏览器只提交一次模型任务", writes.length <= 1 && writes.every(item => item.path === "/api/v1/p7/runs"), writes);
} catch (error) {
  record("检查执行完成", false, String(error));
} finally {
  save("browser-checks.json", { browser: browser.version(), base, schema: manifest.schema, run_id: runId, checks });
  await browser.close();
}
console.log(JSON.stringify({ passed: checks.filter(item => item.ok).length, failed: checks.filter(item => !item.ok).length, run_id: runId }));
if (checks.some(item => !item.ok)) process.exitCode = 1;
