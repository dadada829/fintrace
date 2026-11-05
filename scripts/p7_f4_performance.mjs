/** F4 浏览器基线；50 次/场景，保留超时和失败。只读，不创建任务或调用模型。 */
import { readFileSync } from "node:fs";
import os from "node:os";
import { chromium, chrome, base, setup, navTasks } from "./p7_f4_browser_support.mjs";

const [manifestPath, receiptPath, outDir] = process.argv.slice(2);
const { manifest, save, api, login } = setup(manifestPath, outDir);
const runId = JSON.parse(readFileSync(receiptPath, "utf8")).run_id;
const pdfRun = manifest.runs["fe-owner"].find(id => manifest.run_inputs[id] === "pdf");
const replayRun = manifest.fixture_runs.synthetic_replay.run_id;
const count = 50;
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const samples = [];
const errors = [];
const writes = [];
const before = await api(`/p7/runs/${runId}`);
const machine = { platform: os.platform(), release: os.release(), arch: os.arch(), cpu: os.cpus()[0].model, logical_cpus: os.cpus().length, memory_bytes: os.totalmem(), node: process.version };
const metadata = { browser: browser.version(), machine, base, schema: manifest.schema, viewport: { width: 1440, height: 900 }, network: "same-host loopback, no throttling", concurrent_load: "local dev backend/worker and existing preview remain running; no artificial CPU isolation", samples_per_scenario: count, cold: "new browser context: empty HTTP cache/cookies, shared OS/server caches; start before document navigation, finish authenticated task rows rendered", warm: "same context and cached assets; SPA task entry to rows rendered", replay: { run_id: replayRun, role: "isolated synthetic history", event_watermark: manifest.fixture_runs.synthetic_replay.event_watermark, page_size: 100 } };
const watch = page => {
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (request.url().includes("/api/v1/") && !["GET", "HEAD", "OPTIONS"].includes(request.method())) writes.push(request.method() + " " + new URL(request.url()).pathname);
  });
};
const settle = page => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
async function measure(scenario, index, operation) {
  const start = performance.now();
  try {
    await operation();
    samples.push({ scenario, index, ok: true, ms: performance.now() - start });
  } catch (error) {
    samples.push({ scenario, index, ok: false, ms: performance.now() - start, error: String(error) });
    throw error;
  } finally {
    save("raw.json", { metadata, samples, page_errors: errors, writes });
  }
}
function summarize() {
  return [...new Set(samples.map(sample => sample.scenario))].map(scenario => {
    const group = samples.filter(sample => sample.scenario === scenario);
    const values = group.filter(sample => sample.ok).map(sample => sample.ms).sort((a, b) => a - b);
    const percentile = p => values.length ? values[Math.ceil(p * values.length) - 1] : null;
    return { scenario, valid: values.length, failed: group.filter(sample => !sample.ok).length, failure_rate: group.filter(sample => !sample.ok).length / group.length, p50_ms: percentile(0.5), p95_ms: percentile(0.95), max_ms: values.at(-1) ?? null };
  });
}
try {
  for (let index = 0; index < count; index++) {
    const cold = await browser.newContext({ viewport: metadata.viewport });
    const page = await cold.newPage();
    watch(page);
    try {
      await measure("cold_document_to_authenticated_tasks", index, async () => {
        await login(page);
        await page.locator(".task-table tbody tr").first().waitFor();
        await settle(page);
      });
    } finally { await cold.close(); }
  }
  console.log("cold first screen: 50 samples complete");
  const context = await browser.newContext({ viewport: metadata.viewport });
  const page = await context.newPage();
  watch(page);
  await login(page);
  await page.locator(".task-table tbody tr").first().waitFor();
  for (let index = 0; index < count; index++) {
    await page.locator("#primary-nav").getByRole("link", { name: "审批与签核", exact: true }).click();
    await page.getByRole("heading", { name: "审批与签核", exact: true }).waitFor();
    await measure("warm_tasks_navigation", index, async () => { await navTasks(page); await settle(page); });
  }
  console.log("warm first screen: 50 samples complete");
  await page.locator(`a[href='/reports/${runId}']`).click();
  await page.locator("#report-title").waitFor();
  for (let index = 0; index < count; index++) {
    await measure("html_citation_click_to_target", index, async () => {
      await page.locator("a[href*='/source/']").first().click();
      await page.locator(".source-cell--target").waitFor();
      await settle(page);
    });
    await page.locator(".breadcrumb").getByRole("link", { name: "报告", exact: true }).click();
    await page.locator("#report-title").waitFor();
  }
  console.log("HTML source positioning: 50 samples complete");
  await navTasks(page);
  await page.locator(`a[href='/reports/${pdfRun}']`).click();
  await page.locator("a[href*='/source/']").first().waitFor();
  for (let index = 0; index < count; index++) {
    await measure("pdf_citation_click_to_canvas_target", index, async () => {
      await page.locator("a[href*='/source/']").first().click();
      await page.locator("[data-pdf-target]").waitFor();
      await page.waitForFunction(() => document.querySelector("[data-pdf-target]")?.getBoundingClientRect().width > 0);
      await settle(page);
    });
    await page.locator(".breadcrumb").getByRole("link", { name: "报告", exact: true }).click();
    await page.locator("a[href*='/source/']").first().waitFor();
  }
  console.log("PDF source positioning: 50 samples complete");
  await navTasks(page);
  await page.locator(`a[href='/tasks/${replayRun}']`).click();
  await page.locator(".task-head").waitFor();
  for (let index = 0; index < count; index++) {
    await measure("replay_click_to_frozen_first_page_2108_events", index, async () => {
      await page.locator(`a[href='/tasks/${replayRun}/replay']`).click();
      await page.locator(".event-list li").first().waitFor();
      await settle(page);
    });
    await page.locator(".page-header").getByRole("link", { name: "返回任务详情", exact: true }).click();
    await page.locator(".task-head").waitFor();
  }
  console.log("replay first page: 50 samples complete");
  await context.close();
} catch (error) {
  errors.push(String(error));
} finally {
  const after = await api(`/p7/runs/${runId}`);
  const unchanged = before.event_watermark === after.event_watermark && JSON.stringify(before.budget_snapshot) === JSON.stringify(after.budget_snapshot);
  save("summary.json", { metadata, summary: summarize(), unchanged_run: unchanged, page_errors: errors, writes, note: "First baseline: no prior candidate comparison or absolute latency SLA. Event timestamp-to-DOM samples are separately recorded by the live browser check; timestamps include transaction/commit delay." });
  await browser.close();
  console.log(JSON.stringify(summarize()));
}
if (errors.length || writes.length || summarize().length !== 5 || summarize().some(item => item.valid < count || item.failed)) process.exitCode = 1;
