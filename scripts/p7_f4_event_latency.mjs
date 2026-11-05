/** F4 事件更新基线：零模型规则任务，测量服务端事件时间到 DOM 插入（含提交延迟）。 */
import os from "node:os";
import { chromium, chrome, base, setup } from "./p7_f4_browser_support.mjs";

const [manifestPath, outDir] = process.argv.slice(2);
const { manifest, save, api, login } = setup(manifestPath, outDir);
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const errors = [];
const writes = [];
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (request.url().includes("/api/v1/") && !["GET", "HEAD", "OPTIONS"].includes(request.method())) {
    writes.push(request.method() + " " + new URL(request.url()).pathname);
  }
});
const metadata = {
  browser: browser.version(),
  machine: { platform: os.platform(), release: os.release(), arch: os.arch(), cpu: os.cpus()[0].model, logical_cpus: os.cpus().length, memory_bytes: os.totalmem(), node: process.version },
  base,
  schema: manifest.schema,
  viewport: { width: 1440, height: 900 },
  network: "same-host loopback, no throttling",
  mode: "rules (zero model calls)",
  boundary: "browser receives/applies event (received_at) -> DOM visibility; SSE protocol has no server created_at, so server-to-client time is not claimed",
};
try {
  await page.addInitScript(() => {
    window.__eventSamples = window.__eventSamples || [];
    const scan = () => {
      for (const element of document.querySelectorAll(".event")) {
        const eventId = Number(element.querySelector(".event__id")?.textContent.replace("#", ""));
        const receivedAt = element.querySelector("[data-received-at]")?.getAttribute("data-received-at");
        if (eventId && receivedAt && !window.__eventSamples.some(sample => sample.event_id === eventId)) {
          window.__eventSamples.push({ event_id: eventId, received_at: receivedAt, observed_at: Date.now() });
        }
      }
    };
    new MutationObserver(scan).observe(document, { subtree: true, childList: true, characterData: true });
    setInterval(scan, 50);
  });
  await login(page);
  await page.getByRole("link", { name: "创建任务", exact: true }).click();
  await page.locator(".input-option").filter({ hasText: "Apple Inc." }).getByRole("radio").check();
  await page.locator("input[name=report-mode][value=rules]").check();
  await page.locator("#budget-replans").fill("2");
  const accepted = page.waitForResponse(response => new URL(response.url()).pathname === "/api/v1/p7/runs" && response.request().method() === "POST");
  await page.locator("form button[type=submit]").click();
  const response = await accepted;
  if (response.status() !== 202) throw new Error(`create HTTP ${response.status()}`);
  const runId = (await response.json()).data.run_id;
  let snapshot;
  for (let index = 0; index < 180; index += 1) {
    snapshot = await api(`/p7/runs/${runId}`);
    if (["succeeded", "failed", "canceled"].includes(snapshot.status)) break;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  await page.waitForFunction(
    (watermark) => document.querySelectorAll(".event").length >= watermark,
    snapshot.event_watermark,
    { timeout: 30000 },
  ).catch(() => {});
  const samples = (await page.evaluate(() => window.__eventSamples)).map(sample => ({
    ...sample,
    ms: sample.observed_at - Date.parse(sample.received_at),
  }));
  const values = samples.map(sample => sample.ms).filter(value => Number.isFinite(value)).sort((a, b) => a - b);
  const percentile = p => (values.length ? values[Math.ceil(p * values.length) - 1] : null);
  save("raw.json", { metadata, run_id: runId, status: snapshot.status, watermark: snapshot.event_watermark, samples, page_errors: errors, writes });
  save("summary.json", {
    metadata,
    run_id: runId,
    status: snapshot.status,
    valid: values.length,
    failed: samples.length - values.length,
    p50_ms: percentile(0.5),
    p95_ms: percentile(0.95),
    max_ms: values.at(-1) ?? null,
    page_errors: errors,
    writes,
  });
  console.log(JSON.stringify({ run_id: runId, status: snapshot.status, valid: values.length, p50_ms: percentile(0.5), p95_ms: percentile(0.95), writes }, null, 1));
} catch (error) {
  save("summary.json", { metadata, error: String(error), page_errors: errors, writes });
  throw error;
} finally {
  await browser.close();
}
