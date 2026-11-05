/**
 * P7 报告正文真实链路浏览器验收。
 *
 * 验证：模型成文正文被完整渲染；API 段落与页面文本一致；章节/数字/规则/计算
 * 入口可追溯；双视口无横向溢出；历史报告仍显示“正文未生成”而不是两段模板。
 *
 * 运行：
 *   P7_PUPPETEER_MODULE=file:///.../puppeteer-core.js \
 *   node scripts/p7_report_quality_browser_check.mjs <manifest> <report-run-id> <out-dir>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, runId, outDir] = process.argv.slice(2);
if (!manifestPath || !runId || !outDir) {
  throw new Error(
    "用法: node p7_report_quality_browser_check.mjs <manifest> <report-run-id> <out-dir>",
  );
}
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"]?.token;
if (!token) throw new Error("manifest 缺少 fe-owner 令牌");
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3010";
const chrome =
  process.env.P7_CHROME_PATH ??
  path.join(
    process.env.USERPROFILE ?? "",
    ".cache/puppeteer/chrome/win64-154.0.8037.57/chrome-win64/chrome.exe",
  );
mkdirSync(outDir, { recursive: true });

const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
}

async function api(pathname) {
  const response = await fetch(`${base}/api/v1${pathname}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error(`${pathname} -> ${response.status}`);
  return (await response.json()).data;
}

async function login(page) {
  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  if (await page.$("input[name=operator-token]")) {
    await page.type("input[name=operator-token]", token);
    await Promise.all([
      page.waitForFunction(() => location.pathname === "/tasks", { timeout: 30000 }),
      page.click("button[type=submit]"),
    ]);
  }
  await page.waitForSelector("table", { timeout: 30000 });
}

async function openReport(page, id = runId, expectReader = true) {
  await page.waitForSelector(`a[href='/tasks/${id}']`, { timeout: 30000 });
  await Promise.all([
    page.waitForSelector(".task-head", { timeout: 30000 }),
    page.click(`a[href='/tasks/${id}']`),
  ]);
  await page.waitForSelector(`a[href='/reports/${id}']`, { timeout: 30000 });
  await Promise.all([
    page.waitForSelector("#report-body", { timeout: 60000 }),
    page.click(`a[href='/reports/${id}']`),
  ]);
  if (expectReader) {
    await page.waitForSelector("#report-body .report-body__section", { timeout: 60000 });
  }
}

function normalized(text) {
  return text.replace(/\s+/g, " ").trim();
}

async function bodyText(page) {
  return normalized(await page.$eval("#report-body", (element) => element.innerText));
}

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const report = await api(`/p7/runs/${runId}/report`);
  const payload = report.payload;
  const reader = payload.reader;
  record("API 返回已校验模型正文", reader?.generation?.mode === "model" && reader.generation.status === "validated");
  record(
    "真实模型标识与用量已登记",
    reader?.generation?.actual_model === "deepseek-flash" &&
      reader.generation.usage.total_tokens > 0,
    {
      configured: reader?.generation?.configured_model,
      actual: reader?.generation?.actual_model,
      total_tokens: reader?.generation?.usage?.total_tokens,
    },
  );
  record(
    "正文与结构化报告同一版本",
    reader?.report_sha256 === reader?.generation?.report_sha256 &&
      /^[0-9a-f]{64}$/.test(report.published_sha256 ?? ""),
  );
  record("正文包含六节且顺序固定", reader?.sections?.map((section) => section.key).join(",") ===
    "scope,executive_summary,financial_analysis,checks_and_findings,unresolved,methodology");
  record("派生指标由后端确定性计算", Array.isArray(reader?.metrics) && reader.metrics.length >= 10);

  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  await login(page);
  await openReport(page);

  const text = await bodyText(page);
  record("页面显示模型成文而非“正文未生成”", text.includes("正文已生成") && !text.includes("正文未生成"));
  const generationSummary = await page.$(".report-generation > summary");
  if (generationSummary) {
    await generationSummary.click();
    await page.waitForSelector(".report-generation[open]", { timeout: 10000 });
  }
  const generationText = await bodyText(page);
  record(
    "页面显示实际模型与用量",
    generationText.includes(reader.generation.actual_model) &&
      generationText.includes(String(reader.generation.usage.total_tokens)),
  );
  record(
    "正文覆盖范围、摘要、财务分析、检查、待补与方法",
    ["分析范围、期间与材料", "执行摘要与主要结论", "财务表现与变化分析", "已完成检查、发现与依据", "尚不能判断的事项与待补材料", "方法与限制"].every(
      (title) => text.includes(title),
    ),
  );
  record("正文没有以两节说明代替全文", text.includes("销售收入") && text.includes("毛利率") && text.includes("资产总计"));
  record("正文不暴露 UUID/摘要/内部键", !/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i.test(text) && !/[0-9a-f]{64}/i.test(text));

  const paragraphs = reader.sections.flatMap((section) => section.paragraphs.map((p) => p.text));
  record(
    "API 段落逐段出现在页面",
    paragraphs.every((paragraph) => text.includes(normalized(paragraph))),
    { paragraphs: paragraphs.length },
  );

  const sectionIds = await page.$$eval("#report-body .report-body__section", (nodes) =>
    nodes.map((node) => node.id),
  );
  record(
    "六节均有稳定页内锚点",
    reader.sections.every((section) => sectionIds.includes(`report-body-${section.key}`)),
  );

  const anchors = await page.$$eval("#report-body a[href^='#']", (nodes) =>
    nodes.map((node) => node.getAttribute("href")),
  );
  record("正文数值可回到数值声明", anchors.some((href) => href?.startsWith("#claim-")));
  record("正文计算可回到计算依据", anchors.some((href) => href === "#reader-metric-1"));
  record("正文规则可回到规则结果", anchors.includes("#report-rules"));

  const toc = await page.$$eval(".report-nav a", (nodes) =>
    nodes.map((node) => ({ label: node.textContent?.trim(), href: node.getAttribute("href") })),
  );
  record(
    "目录以正文为首并覆盖核查区",
    toc[0]?.href === "#report-body" &&
      ["#report-findings", "#report-rules", "#report-claims", "#report-citations", "#report-limits"].every(
        (href) => toc.some((item) => item.href === href),
      ),
  );

  await page.evaluate(() => {
    const link = document.querySelector("#report-body a[href^='#claim-']");
    const evidence = link?.closest("details");
    if (evidence) evidence.open = true;
  });
  const firstClaim = await page.$("#report-body a[href^='#claim-']");
  await firstClaim.click();
  await page.waitForFunction(() => location.hash.startsWith("#claim-"), { timeout: 10000 });
  const claimTarget = await page.evaluate(() => document.querySelector(location.hash)?.id ?? null);
  record("点击正文数值定位到对应声明", Boolean(claimTarget));
  await page.evaluate(() => history.back());
  await page.waitForSelector("#report-body", { timeout: 10000 });

  await page.click("#report-metrics > summary");
  await page.waitForSelector("#reader-metric-1", { visible: true, timeout: 10000 });
  const metricText = normalized(await page.$eval("#report-metrics", (element) => element.innerText));
  record(
    "计算依据可展开且包含公式与登记数值",
    metricText.includes("销售收入较上年同期变化率") &&
      metricText.includes("6.43%") &&
      metricText.includes("登记数值"),
  );

  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: path.join(outDir, "desktop-1440x900-01-report-top.png"),
    fullPage: false,
  });
  await page.evaluate(() => document.querySelector("#report-body")?.scrollIntoView());
  await page.screenshot({
    path: path.join(outDir, "desktop-1440x900-02-report-body.png"),
    fullPage: false,
  });
  await page.evaluate(() => document.querySelector("#report-metrics")?.scrollIntoView());
  await page.screenshot({
    path: path.join(outDir, "desktop-1440x900-03-report-metrics.png"),
    fullPage: false,
  });

  const desktopOverflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  record(
    "桌面视口无横向溢出",
    desktopOverflow.scrollWidth <= desktopOverflow.clientWidth,
    desktopOverflow,
  );

  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await login(page);
  await openReport(page);
  const mobileOverflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  record(
    "手机视口无横向溢出",
    mobileOverflow.scrollWidth <= mobileOverflow.clientWidth,
    mobileOverflow,
  );
  record("手机视口仍显示完整正文", (await bodyText(page)).includes("财务表现与变化分析"));
  await page.screenshot({
    path: path.join(outDir, "mobile-390x844-01-report-body.png"),
    fullPage: false,
  });

  // 历史报告：没有 reader 时必须明确提示，不能静默显示两段模板。
  const legacyRun = manifest.runs?.["fe-owner"]?.find(
    (candidate) => manifest.run_inputs?.[candidate] === "named" && candidate !== runId,
  );
  if (legacyRun) {
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
    await login(page);
    await openReport(page, legacyRun, false);
    const legacyText = await bodyText(page);
    record(
      "历史无正文报告明确提示且不冒充完整",
      legacyText.includes("正文未生成") && legacyText.includes("尚未生成连贯的报告正文"),
    );
    await page.screenshot({
      path: path.join(outDir, "desktop-1440x900-04-legacy-no-reader.png"),
      fullPage: false,
    });
  }
} finally {
  await browser.close();
}

writeFileSync(
  path.join(outDir, "browser-check.json"),
  JSON.stringify({ run_id: runId, results, passed: results.filter((item) => item.ok).length, total: results.length }, null, 2),
);
const failed = results.filter((item) => !item.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
if (failed.length > 0) process.exitCode = 1;
