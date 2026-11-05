/**
 * 来源一致性浏览器检查：拦截定位元数据并把发布身份改成不一致，
 * 页面必须停止渲染并提示重新加载；HTML/PDF 共用同一身份核对路径。
 */
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir] = process.argv.slice(2);
if (!manifestPath || !outDir) throw new Error("用法: node p7_source_consistency_check.mjs <manifest> <out-dir>");
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"].token;
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3000";
const labels = manifest.run_inputs;
const htmlRun = manifest.runs["fe-owner"].find((id) => labels[id] === "named");
const pdfRun = manifest.pdf_run_id;
const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
}

async function caseRun(page, runId, endpoint, sourcePath) {
  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await page.waitForSelector("input[name=operator-token]");
  await page.type("input[name=operator-token]", token);
  await page.click("button[type=submit]");
  await page.waitForSelector(`a[href='/reports/${runId}']`, { timeout: 30000 });
  await page.click(`a[href='/reports/${runId}']`);
  await page.waitForSelector("#report-title", { timeout: 30000 });

  let intercepted = 0;
  await page.setRequestInterception(true);
  page.on("request", async (request) => {
    if (request.url().includes(endpoint)) {
      intercepted += 1;
      const headers = { ...request.headers() };
      const response = await fetch(request.url(), { headers });
      const body = await response.json();
      body.data.report_published_sha256 = "0".repeat(64);
      await request.respond({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
      return;
    }
    await request.continue();
  });
  await page.evaluate((marker) => {
    const link = [...document.querySelectorAll("a")].find((a) => a.getAttribute("href")?.includes(marker));
    if (!link) throw new Error(`找不到来源链接 ${marker}`);
    link.click();
  }, `source/1?citation=1`);
  await new Promise((resolve) => setTimeout(resolve, 4000));
  const state = await page.evaluate(() => ({
    text: document.body.innerText.replace(/\s+/g, " "),
    canvas: Boolean(document.querySelector(".pdf-stage canvas")),
  }));
  record(
    `${sourcePath}: 身份不一致时提示重新加载并停止渲染`,
    intercepted === 1 &&
      state.text.includes("不是同一发布版本") &&
      state.text.includes("重新加载") &&
      !state.canvas,
    { intercepted, text: state.text.slice(0, 260), canvas: state.canvas },
  );
  await page.setRequestInterception(false);
  await page.screenshot({ path: path.join(outDir, `${sourcePath}-identity-mismatch.png`) });
}

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
try {
  const pdfPage = await browser.newPage();
  await pdfPage.setViewport({ width: 1440, height: 900 });
  await caseRun(pdfPage, pdfRun, "/pdf?", "pdf");
  await pdfPage.close();
  const htmlPage = await browser.newPage();
  await htmlPage.setViewport({ width: 1440, height: 900 });
  await caseRun(htmlPage, htmlRun, "/html?", "html");
  await htmlPage.close();
} finally {
  await browser.close();
}
const passed = results.filter((result) => result.ok).length;
console.log(`RESULT ${passed}/${results.length}`);
writeFileSync(
  path.join(outDir, "browser-check-source-identity.json"),
  JSON.stringify({ passed, total: results.length, results }, null, 2),
);
process.exitCode = passed === results.length ? 0 : 1;
