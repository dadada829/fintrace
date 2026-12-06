/** Browser smoke with a real P7 stack and a separate, recorded reader fixture. */
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";

const require = createRequire(new URL("../frontend/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const [manifestPath, origin, out] = process.argv.slice(2);
assert(manifestPath && origin && out, "Usage: p7_v1_browser_check.mjs <manifest> <origin> <out>");
await mkdir(out, { recursive: true });
const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
const { token } = manifest.principals["fe-owner"];
const web = process.env.FINTRACE_RENDER_ORIGIN ?? origin;
const runId = manifest.runs["fe-owner"].find((id) => manifest.run_inputs[id] === "named");
assert(runId);
const savedFolder = new URL("../docs/implementation/2026-11-05-p7-frontend-f4-evidence-v7/browser/", import.meta.url);
const saved = async (name) => JSON.parse(await readFile(new URL(name, savedFolder), "utf8"));
const recordedReport = await saved("new-report.json");
const recordedSnapshot = await saved("final-snapshot.json");
const recordedEvents = await saved("events.json");
const checks = { real: [], historicalReceipt: [], fixture: [] };
const browser = await chromium.launch({
  executablePath: process.env.FINTRACE_BROWSER ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
});
const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
if (web !== origin) {
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = await request.allHeaders();
    const url = new URL(new URL(request.url()).pathname + new URL(request.url()).search, origin);
    const response = await route.fetch({ url: url.href, headers: { ...headers, host: new URL(web).host } });
    await route.fulfill({ response });
  });
}

async function asset(name) {
  await page.screenshot({ path: path.join(out, name), style: "nextjs-portal { display: none !important; }" });
}

async function signIn(credential = token) {
  await page.getByLabel("访问令牌", { exact: true }).fill(credential);
  await page.getByRole("button", { name: "进入工作台" }).click();
}

async function snapshot(run) {
  const response = await fetch(`${origin}/api/v1/p7/runs/${run}`, { headers: { Authorization: `Bearer ${token}` } });
  assert.equal(response.status, 200);
  return (await response.json()).data;
}

async function assertWidth() {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
}

const data = (value) => ({ json: { code: "OK", message: "ok", data: value } });

try {
  await page.goto(web);
  await page.getByRole("heading", { name: /让财报结论/ }).waitFor();
  await page.getByRole("link", { name: "任务与报告", exact: true }).click();
  await signIn();
  const task = page.getByRole("button", { name: new RegExp(runId.slice(0, 8)) });
  await task.click();
  await page.getByRole("heading", { name: /Apple Inc/ }).waitFor();
  const worksheet = page.getByRole("link", { name: "查看规则底稿" });
  await worksheet.waitFor();
  assert.equal(await page.getByRole("link", { name: "打开报告" }).count(), 0);
  await assertWidth();
  await asset("desktop-task-delivery.png");
  await page.getByRole("button", { name: "执行明细", exact: true }).click();
  const stages = page.getByRole("region", { name: "P5 阶段" });
  assert.equal(await stages.locator('li[data-status="succeeded"]').count(), 8);
  const applied = await page.locator(".event__id").allTextContents();
  assert.deepEqual(applied.map((value) => Number(value.slice(1))), applied.map((_, index) => index + 1));
  checks.real.push("P7 task list, eight successful stages, contiguous events, authorized legacy worksheet");
  await page.setViewportSize({ width: 390, height: 844 });
  await assertWidth();
  await asset("mobile-task-execution.png");
  await page.getByRole("button", { name: "交付概览", exact: true }).click();
  const prior = await snapshot(runId);
  const writes = [];
  const recordWrite = (request) => {
    if (request.url().includes("/api/v1/") && !["GET", "HEAD"].includes(request.method())) writes.push(request.method());
  };
  page.on("request", recordWrite);
  await page.getByRole("link", { name: "历史只读回放" }).click();
  await page.getByText(new RegExp(`冻结水位 ${prior.event_watermark}`)).first().waitFor();
  assert.equal((await snapshot(runId)).event_watermark, prior.event_watermark);
  assert.deepEqual(writes, []);
  page.off("request", recordWrite);
  await assertWidth();
  checks.real.push("replay frozen at unchanged watermark with no write requests");

  const stream = (after, signal) => fetch(`${origin}/api/v1/p7/runs/${runId}/stream?after=${after}`, {
    headers: { Authorization: `Bearer ${token}`, Accept: "text/event-stream" }, signal,
  });
  const cut = new AbortController();
  const response = await stream(0, cut.signal);
  assert.equal(response.status, 200);
  const reader = response.body.getReader();
  const decode = new TextDecoder();
  let dataRead = "";
  while (!dataRead.includes("id: ")) {
    const chunk = await reader.read();
    assert(!chunk.done);
    dataRead += decode.decode(chunk.value, { stream: true });
  }
  cut.abort();
  const cursor = Number(/^id: (\d+)/m.exec(dataRead)?.[1]);
  assert.equal(cursor, 1);
  const resumed = await stream(cursor, AbortSignal.timeout(12000));
  assert.equal(resumed.status, 200);
  const content = await resumed.text();
  const ids = [cursor, ...[...content.matchAll(/^id: (\d+)/gm)].map((match) => Number(match[1]))];
  assert.deepEqual(ids, Array.from({ length: prior.event_watermark }, (_, index) => index + 1));
  checks.real.push(`same-run SSE reconnected at ${cursor}; ${ids.length} consecutive events`);

  await page.getByRole("link", { name: "任务与报告", exact: true }).first().click();
  await page.getByRole("link", { name: /创建尽调/ }).click();
  await page.getByRole("heading", { name: "从已登记材料创建" }).waitFor();
  await page.getByText(/缺少模型或调用额度/).waitFor();
  assert.equal(await page.getByRole("button", { name: "开始分析并生成报告" }).isDisabled(), true);
  await page.getByRole("link", { name: "审批与签核", exact: true }).first().click();
  await page.getByRole("heading", { name: "工具动作许可" }).waitFor();
  await page.getByRole("heading", { name: "报告内容签核" }).waitFor();
  await assertWidth();
  checks.real.push("model budget gate and separate approvals/signoff sections");

  await page.setViewportSize({ width: 1440, height: 960 });
  let reportMode = "reader";
  const recordedId = recordedReport.source_run_id;
  const recordedPath = `**/api/v1/p7/runs/${recordedId}`;
  await page.route(recordedPath, (route) => route.fulfill(data(recordedSnapshot)));
  await page.route(`${recordedPath}/events?*`, (route) => route.fulfill(data(recordedEvents)));
  await page.route(`${recordedPath}/report`, (route) => {
    if (reportMode === "invalid") {
      const invalid = { ...recordedReport, payload: { ...recordedReport.payload, reader: { status: "invalid" } } };
      return route.fulfill(data(invalid));
    }
    return route.fulfill(data(recordedReport));
  });
  await page.goto(`${web}/tasks/${recordedId}`);
  await signIn();
  const open = page.getByRole("link", { name: "打开报告", exact: true });
  await open.click();
  await page.getByRole("heading", { name: "财务尽调报告" }).waitFor();
  assert.equal(await page.locator(".report-body__section").count(), 6);
  await page.getByText("覆盖统计与说明", { exact: true }).waitFor();
  await page.evaluate(() => scrollTo(0, 0));
  await asset("historical-model-reader-desktop.png");
  await page.setViewportSize({ width: 390, height: 844 });
  await assertWidth();
  await asset("historical-model-reader-mobile.png");
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.locator(".report-body__evidence > summary").first().click();
  const firstEvidence = page.locator(".report-body__evidence[open] a").first();
  const anchor = await firstEvidence.getAttribute("href");
  await firstEvidence.click();
  assert(anchor?.startsWith("#"));
  await page.locator(anchor).waitFor();
  await page.getByRole("navigation", { name: "报告目录" }).getByRole("link", { name: "范围与限制" }).click();
  await page.getByRole("heading", { name: "未评估事项与限制" }).waitFor();
  await assertWidth();
  checks.historicalReceipt.push("existing validated model receipt: six sections, evidence anchor, scope and unassessed items");

  reportMode = "invalid";
  await page.goto(`${web}/tasks/${recordedId}`);
  await signIn();
  await page.getByRole("heading", { name: "发布产物暂不可读" }).waitFor();
  assert.equal(await open.count(), 0);
  assert.equal(await worksheet.count(), 0);
  checks.fixture.push("invalid reader payload gives no report or worksheet entry");

  await page.goto(`${web}/tasks`);
  await signIn(manifest.principals["fe-no-run"].token);
  await page.locator('[data-state="forbidden"]').waitFor();
  checks.real.push("restricted principal receives permission feedback");
  assert.deepEqual(errors, []);
  await writeFile(path.join(out, "checks.json"), JSON.stringify(checks, null, 2) + "\n");
  console.log(JSON.stringify(checks));
} finally {
  await asset("last.png");
  await browser.close();
}
