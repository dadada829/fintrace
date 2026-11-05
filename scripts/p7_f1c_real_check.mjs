/**
 * F1c 真实 PDF 浏览器验收（CRWD 公开原件 + 隔离构建报告）。
 *
 * 覆盖：真实页 85/136、直接值 3,953,624、派生输入 990,172、名称中性回退、
 * 引用卡页/区域定位、认证 Range、缩放、跨页滚动后一次返回目标、双视口。
 *
 * 运行：
 *   node scripts/p7_f1c_real_check.mjs <dev-manifest> <out-dir>
 */
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir] = process.argv.slice(2);
if (!manifestPath || !outDir) throw new Error("用法: node p7_f1c_real_check.mjs <manifest> <out-dir>");
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"].token;
const runId = manifest.pdf_run_id;
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3000";
mkdirSync(outDir, { recursive: true });

const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
}

async function login(page) {
  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await page.waitForSelector("input[name=operator-token]");
  await page.type("input[name=operator-token]", token);
  await page.click("button[type=submit]");
  await page.waitForSelector(`a[href='/reports/${runId}']`, { timeout: 30000 });
  await page.click(`a[href='/reports/${runId}']`);
  await page.waitForSelector("#report-title", { timeout: 30000 });
}

async function waitPdf(page, { requireTarget = true } = {}) {
  await page.waitForSelector(".pdf-stage canvas", { timeout: 30000 });
  await page.waitForFunction(
    () => (document.querySelector(".pdf-stage canvas")?.width ?? 0) > 30,
    { timeout: 30000 },
  );
  if (requireTarget) await page.waitForSelector("[data-pdf-target]", { timeout: 30000 });
  if (requireTarget) {
    // 目标高亮要等 PDF 页面完成缩放/定位后才有非零尺寸；否则会量到尚未布局的节点。
    await page.waitForFunction(
      () => {
        const node = document.querySelector("[data-pdf-target]");
        return node ? node.getBoundingClientRect().width > 0 : false;
      },
      { timeout: 30000 },
    );
  }
  await new Promise((resolve) => setTimeout(resolve, 350));
}

async function measure(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector(".pdf-stage canvas");
    const target = document.querySelector("[data-pdf-target]");
    const stage = document.querySelector(".pdf-stage");
    const summary = document.querySelector(".pdf-summary");
    const context = document.querySelector(".source-context");
    const rect = (element) => {
      const r = element.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
    };
    const cr = rect(canvas);
    const tr = target ? rect(target) : null;
    const sr = rect(stage);
    let dark = 0;
    if (target) {
      const ctx = canvas.getContext("2d");
      const dpr = canvas.width / cr.width;
      const x = Math.max(0, Math.round((tr.left - cr.left) * dpr));
      const y = Math.max(0, Math.round((tr.top - cr.top) * dpr));
      const w = Math.max(1, Math.round(tr.width * dpr));
      const h = Math.max(1, Math.round(tr.height * dpr));
      const data = ctx.getImageData(x, y, w, h).data;
      for (let i = 0; i < data.length; i += 4) if (data[i] < 128) dark += 1;
    }
    return {
      url: location.href,
      canvas: cr,
      stage: sr,
      target: tr,
      zoom: document.querySelector(".pdf-zoom")?.textContent,
      count: document.querySelector(".pdf-page-count")?.textContent,
      summary: summary?.innerText ?? "",
      context: context?.innerText?.replace(/\s+/g, " ").trim() ?? "",
      dark,
      hash: location.hash,
    };
  });
}

async function openSourceLink(page, hrefPart) {
  await page.evaluate((part) => {
    const link = [...document.querySelectorAll("a")].find((a) => a.getAttribute("href")?.includes(part));
    if (!link) throw new Error(`找不到来源链接 ${part}`);
    link.click();
  }, hrefPart);
  await waitPdf(page);
}

async function backToReport(page) {
  await page.click(".source-heading a[href*='#citation-'], .source-heading a[href*='#claim-']");
  await page.waitForSelector("#report-title", { timeout: 20000 });
}

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
try {
  for (const viewport of [
    { label: "desktop-1440x900", width: 1440, height: 900 },
    { label: "mobile-390x844", width: 390, height: 844 },
    { label: "narrow-900x800", width: 900, height: 800 },
  ]) {
    const page = await browser.newPage();
    await page.setViewport({ width: viewport.width, height: viewport.height });
    const errors = [];
    const rangeRequests = [];
    const rangeStatuses = [];
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(message.text());
    });
    page.on("pageerror", (error) => errors.push(String(error)));
    page.on("request", (request) => {
      if (request.url().includes("/sources/") && request.url().endsWith("/file")) {
        rangeRequests.push(request.headers()["range"] ?? null);
      }
    });
    page.on("response", (response) => {
      if (response.url().includes("/sources/") && response.url().endsWith("/file")) {
        rangeStatuses.push(response.status());
      }
    });
    await login(page);
    const reportText = await page.evaluate(() => document.body.innerText.replace(/\s+/g, " "));
    const citationCard = await page.evaluate(
      () => document.querySelector("#citation-1")?.innerText?.replace(/\s+/g, " ") ?? "",
    );
    record(
      `${viewport.label}: 名称缺失时中性提示且保留文件名`,
      reportText.includes("本报告未记录企业名称") && reportText.includes("crwd-annual-sec.pdf"),
      reportText.slice(0, 180),
    );
    record(
      `${viewport.label}: PDF 引用卡显示页/区域定位且不出现表 0`,
      citationCard.includes("PDF 第 85 页 · 区域定位") && !citationCard.includes("表 0"),
      citationCard.slice(0, 160),
    );

    await openSourceLink(page, "source/1?citation=1");
    const first = await measure(page);
    record(
      `${viewport.label}: 真实 PDF 第 85/136 页与目标上下文`,
      first.count.includes("85 / 136") &&
        first.context.includes("3,953,624") &&
        first.context.includes("2024-02-01") &&
        first.context.includes("原文单位：千"),
      { count: first.count, context: first.context.slice(0, 220) },
    );
    record(
      `${viewport.label}: 目标区域实际覆盖 3,953,624 文字且外描边有留白`,
      first.target !== null &&
        first.dark >= 30 &&
        first.target.left >= first.stage.left + 8 &&
        first.target.right <= first.stage.right - 8 &&
        first.target.top >= first.stage.top + 8 &&
        first.target.bottom <= first.stage.bottom - 8,
      { target: first.target, stage: first.stage, dark: first.dark },
    );
    await page.screenshot({ path: `${outDir}/${viewport.label}-01-real-target.png` });

    const beforeZoom = await page.evaluate(() => document.querySelector(".pdf-stage canvas").width);
    await page.evaluate(() =>
      [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "放大")?.click(),
    );
    await page.waitForFunction(
      (width) => (document.querySelector(".pdf-stage canvas")?.width ?? 0) > width,
      { timeout: 15000 },
      beforeZoom,
    );
    await new Promise((resolve) => setTimeout(resolve, 300));
    const zoomed = await measure(page);
    record(
      `${viewport.label}: 放大后目标随页面缩放且仍覆盖文字`,
      zoomed.target !== null && zoomed.target.width > first.target.width * 0.9 && zoomed.dark >= 30,
      { before: first.target.width, after: zoomed.target.width, zoom: zoomed.zoom, dark: zoomed.dark },
    );
    await page.screenshot({ path: `${outDir}/${viewport.label}-02-zoom.png` });

    // 复现：下一页 → 内部滚动到底部 → 一次点击“回到第 85 页”。
    await page.evaluate(() =>
      [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "下一页")?.click(),
    );
    await page.waitForFunction(
      () => document.querySelector(".pdf-page-count")?.textContent?.includes("86 / 136"),
      { timeout: 20000 },
    );
    const scrolled = await page.evaluate(() => {
      const stage = document.querySelector(".pdf-stage");
      stage.scrollTop = stage.scrollHeight;
      return { top: stage.scrollTop, max: stage.scrollHeight - stage.clientHeight };
    });
    await page.evaluate(() =>
      [...document.querySelectorAll("button")]
        .find((b) => b.textContent?.trim() === "回到第 85 页")
        ?.click(),
    );
    await page.waitForFunction(
      () => document.querySelector(".pdf-page-count")?.textContent?.includes("85 / 136"),
      { timeout: 20000 },
    );
    await page.waitForSelector("[data-pdf-target]", { timeout: 20000 });
    await new Promise((resolve) => setTimeout(resolve, 350));
    const returned = await measure(page);
    record(
      `${viewport.label}: 滚到底部后一次返回第 85 页且目标不被裁切`,
      scrolled.top > 0 &&
        returned.target !== null &&
        returned.target.left >= returned.stage.left + 8 &&
        returned.target.right <= returned.stage.right - 8 &&
        returned.target.top >= returned.stage.top + 8 &&
        returned.target.bottom <= returned.stage.bottom - 8,
      { scrolled, target: returned.target, stage: returned.stage },
    );
    await page.screenshot({ path: `${outDir}/${viewport.label}-03-return-target.png` });

    record(
      `${viewport.label}: 真实原件经认证 Range 读取（请求头 Range，响应 206）`,
      rangeRequests.length > 0 &&
        rangeRequests.every((value) => typeof value === "string" && value.startsWith("bytes=")) &&
        rangeStatuses.length > 0 &&
        rangeStatuses.every((status) => status === 206),
      { requests: rangeRequests, statuses: rangeStatuses },
    );

    if (viewport.label !== "narrow-900x800") {
      await backToReport(page);
      await page.evaluate(() => document.querySelector("#claim-4")?.querySelector("button")?.click());
      await page.waitForFunction(
        () => [...document.querySelectorAll("a")].some((a) => a.getAttribute("href")?.includes("from=claim-4")),
        { timeout: 10000 },
      );
      await openSourceLink(page, "source/1?citation=1&from=claim-4");
      const direct = await measure(page);
      record(
        `${viewport.label}: 直接值入口回到 3,953,624 / 第 85 页`,
        direct.url.includes("from=claim-4") && direct.context.includes("3,953,624"),
        { url: direct.url, context: direct.context.slice(0, 160) },
      );
      await page.screenshot({ path: `${outDir}/${viewport.label}-04-direct-source.png` });
      await page.click(".source-heading a[href*='#claim-4']");
      await page.waitForSelector("#report-title", { timeout: 20000 });
      record(
        `${viewport.label}: 直接值返回原数值锚点`,
        (await page.evaluate(() => location.hash)) === "#claim-4",
      );

      await page.evaluate(() => document.querySelector("#claim-11")?.querySelector("button")?.click());
      await page.waitForFunction(
        () => [...document.querySelectorAll("a")].some((a) => a.getAttribute("href")?.includes("from=claim-11")),
        { timeout: 10000 },
      );
      await openSourceLink(page, "source/1?citation=2&from=claim-11");
      const derived = await measure(page);
      record(
        `${viewport.label}: 派生值具体输入回到 990,172 / 第 85 页`,
        derived.url.includes("citation=2") &&
          derived.url.includes("from=claim-11") &&
          derived.context.includes("990,172"),
        { url: derived.url, context: derived.context.slice(0, 160) },
      );
      await page.screenshot({ path: `${outDir}/${viewport.label}-05-derived-input.png` });
      await page.click(".source-heading a[href*='#claim-11']");
      await page.waitForSelector("#report-title", { timeout: 20000 });
      record(
        `${viewport.label}: 派生输入返回原数值锚点`,
        (await page.evaluate(() => location.hash)) === "#claim-11",
      );
    }

    record(`${viewport.label}: 无未捕获页面/控制台错误`, errors.length === 0, errors.join(" | "));
    await page.close();
  }
} finally {
  await browser.close();
}

const passed = results.filter((result) => result.ok).length;
console.log(`RESULT ${passed}/${results.length}`);
writeFileSync(
  path.join(outDir, "browser-check-real.json"),
  JSON.stringify(
    {
      passed,
      total: results.length,
      browser: "Chrome 156.0.8078.74",
      sample: "crwd-annual-sec.pdf page 85 (isolated P5 report)",
      results,
    },
    null,
    2,
  ),
);
process.exitCode = passed === results.length ? 0 : 1;
