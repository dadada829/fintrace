/**
 * F1c 合成几何夹具浏览器验收（不是真实 CRWD 覆盖）。
 *
 * 覆盖：不对称 CropBox、/Rotate 0/90/180/270、不同缩放、1440×900 与 390×844、
 * 页级回退（只有页码/无 bbox）、跨页滚动后一次返回目标、认证 Range。
 *
 * 运行（puppeteer-core 在仓库外临时目录）：
 *   node scripts/p7_f1c_geometry_check.mjs <dev-manifest> <geometry-manifest> <out-dir>
 */
import { readFileSync, mkdirSync } from "node:fs";
import path from "node:path";
const puppeteer = (
  await import(
    process.env.P7_PUPPETEER_MODULE ??
      "puppeteer-core"
  )
).default;

const [devManifestPath, geometryManifestPath, outDir] = process.argv.slice(2);
if (!devManifestPath || !geometryManifestPath || !outDir) {
  throw new Error("用法: node p7_f1c_geometry_check.mjs <dev-manifest> <geometry-manifest> <out-dir>");
}
const dev = JSON.parse(readFileSync(devManifestPath, "utf-8"));
const geometry = JSON.parse(readFileSync(geometryManifestPath, "utf-8"));
const runId = geometry.run_id;
const token = dev.principals["fe-owner"].token;
const base = "http://127.0.0.1:3000";
const root = process.env.P7_WORKTREE ?? process.cwd();
mkdirSync(outDir, { recursive: true });

const pdfjs = await import(
  `file:///${path.resolve(root, "frontend/node_modules/pdfjs-dist/legacy/build/pdf.mjs").replace(/\\/g, "/")}`
);
const pdfData = new Uint8Array(
  readFileSync(path.resolve(root, geometry.file_path.replaceAll("/", path.sep))),
);
const pdf = await pdfjs.getDocument({ data: pdfData }).promise;

const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
}
function close(actual, expected, tolerance) {
  return Math.abs(actual - expected) <= tolerance;
}
function expectedRect(pageNo, bbox) {
  const [x0, y0, x1, y1] = bbox;
  return pdf.getPage(pageNo).then((page) => {
    const view = page.view;
    const viewport = page.getViewport({ scale: 1 });
    const t = viewport.transform;
    const px0 = view[0] + x0;
    const px1 = view[0] + x1;
    const pyTop = view[3] - y0;
    const pyBottom = view[3] - y1;
    const points = [
      [px0, pyTop],
      [px1, pyTop],
      [px0, pyBottom],
      [px1, pyBottom],
    ].map(([x, y]) => [t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]]);
    const xs = points.map(([x]) => x);
    const ys = points.map(([, y]) => y);
    return {
      left: Math.min(...xs) / viewport.width,
      top: Math.min(...ys) / viewport.height,
      width: (Math.max(...xs) - Math.min(...xs)) / viewport.width,
      height: (Math.max(...ys) - Math.min(...ys)) / viewport.height,
    };
  });
}

const valueCitations = {};
for (const [key, index] of Object.entries(geometry.citations.table)) {
  const [, pageNo, text] = key.split(":");
  if (text === "3,953,624") valueCitations[Number(pageNo)] = index;
}
const fallbackCitation = geometry.citations.page_fallback;

async function login(page) {
  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await page.waitForSelector("input[name=operator-token]");
  await page.type("input[name=operator-token]", token);
  await page.click("button[type=submit]");
  await page.waitForSelector(`a[href='/reports/${runId}']`, { timeout: 30000 });
  await page.click(`a[href='/reports/${runId}']`);
  await page.waitForSelector("#report-title", { timeout: 30000 });
}

async function openCitation(page, citation, hasTarget = true) {
  if (!(await page.$("#report-title"))) {
    await page.waitForSelector(".source-heading a[href*='#citation-']", { timeout: 20000 });
    await page.click(".source-heading a[href*='#citation-']");
    await page.waitForSelector("#report-title", { timeout: 20000 });
  }
  await page.evaluate((index) => {
    const link = [...document.querySelectorAll("a")].find((a) =>
      a.getAttribute("href")?.includes(`/source/1?citation=${index}`),
    );
    if (!link) throw new Error(`找不到 citation=${index}`);
    link.click();
  }, citation);
  await page.waitForFunction(
    (index) => location.href.includes(`citation=${index}`),
    { timeout: 20000 },
    citation,
  );
  await page.waitForSelector(".pdf-stage canvas", { timeout: 30000 });
  await page.waitForFunction(
    () => (document.querySelector(".pdf-stage canvas")?.width ?? 0) > 50,
    { timeout: 30000 },
  );
  if (hasTarget) await page.waitForSelector("[data-pdf-target]", { timeout: 30000 });
  await new Promise((resolve) => setTimeout(resolve, 350));
}

async function measure(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector(".pdf-stage canvas");
    const target = document.querySelector("[data-pdf-target]");
    const stage = document.querySelector(".pdf-stage");
    const pageEl = document.querySelector(".pdf-page");
    const summary = document.querySelector(".pdf-summary");
    const rect = (element) => {
      const r = element.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
    };
    const cr = rect(canvas);
    const tr = target ? rect(target) : null;
    const sr = rect(stage);
    const pr = rect(pageEl);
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
      page: pr,
      target: tr,
      scrollLeft: stage.scrollLeft,
      scrollTop: stage.scrollTop,
      zoom: document.querySelector(".pdf-zoom")?.textContent,
      count: document.querySelector(".pdf-page-count")?.textContent,
      summary: summary?.innerText ?? "",
      dark,
    };
  });
}

function normalized(measurement) {
  return {
    left: (measurement.target.left - measurement.canvas.left) / measurement.canvas.width,
    top: (measurement.target.top - measurement.canvas.top) / measurement.canvas.height,
    width: measurement.target.width / measurement.canvas.width,
    height: measurement.target.height / measurement.canvas.height,
  };
}

async function zoomIn(page) {
  const before = await page.evaluate(() => document.querySelector(".pdf-stage canvas").width);
  await page.evaluate(() =>
    [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "放大")?.click(),
  );
  await page.waitForFunction(
    (width) => (document.querySelector(".pdf-stage canvas")?.width ?? 0) !== width,
    { timeout: 15000 },
    before,
  );
  await new Promise((resolve) => setTimeout(resolve, 300));
}

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const viewports = [
  { label: "desktop-1440x900", width: 1440, height: 900 },
  { label: "mobile-390x844", width: 390, height: 844 },
  { label: "narrow-900x800", width: 900, height: 800 },
];
try {
  for (const viewport of viewports) {
    const page = await browser.newPage();
    await page.setViewport({ width: viewport.width, height: viewport.height });
    const errors = [];
    const rangeRequests = [];
    const rangeResponses = [];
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
        rangeResponses.push(response.status());
      }
    });
    await login(page);
    for (const pageNo of [1, 2, 3, 4]) {
      const pageInfo = geometry.pages[pageNo - 1];
      const bbox = pageInfo.boxes["3,953,624"];
      const expected = await expectedRect(pageNo, bbox);
      await openCitation(page, valueCitations[pageNo]);
      const first = await measure(page);
      const firstNorm = normalized(first);
      record(
        `${viewport.label}: 第 ${pageNo} 页 /Rotate ${pageInfo.rotation} 目标框与 PDF.js 转换一致`,
        close(firstNorm.left, expected.left, 0.012) &&
          close(firstNorm.top, expected.top, 0.012) &&
          close(firstNorm.width, expected.width, 0.012) &&
          close(firstNorm.height, expected.height, 0.012),
        { expected, actual: firstNorm },
      );
      record(
        `${viewport.label}: 第 ${pageNo} 页目标在内部容器内且外描边留白`,
        first.target.left >= first.stage.left + 8 &&
          first.target.right <= first.stage.right - 8 &&
          first.target.top >= first.stage.top + 8 &&
          first.target.bottom <= first.stage.bottom - 8,
        { target: first.target, stage: first.stage },
      );
      record(
        `${viewport.label}: 第 ${pageNo} 页目标区域实际覆盖文字像素`,
        first.dark >= 20,
        { dark: first.dark },
      );
      const orientationOk =
        pageInfo.rotation === 90 || pageInfo.rotation === 270
          ? first.target.height > first.target.width
          : first.target.width > first.target.height;
      record(
        `${viewport.label}: 第 ${pageNo} 页旋转方向与目标方向一致`,
        orientationOk,
        { width: first.target.width, height: first.target.height },
      );
      await page.screenshot({ path: `${outDir}/${viewport.label}-rot${pageInfo.rotation}.png` });

      await zoomIn(page);
      const zoomed = await measure(page);
      const zoomedNorm = normalized(zoomed);
      record(
        `${viewport.label}: 第 ${pageNo} 页放大后仍覆盖同一区域`,
        close(zoomedNorm.left, expected.left, 0.02) &&
          close(zoomedNorm.top, expected.top, 0.02) &&
          close(zoomedNorm.width, expected.width, 0.02) &&
          close(zoomedNorm.height, expected.height, 0.02) &&
          zoomed.dark >= 20,
        { expected, actual: zoomedNorm, dark: zoomed.dark },
      );
    }

    // 只有页码、没有 bbox 的 narrative 引用：不得画伪区域。
    await openCitation(page, fallbackCitation, false);
    const fallback = await measure(page);
    record(
      `${viewport.label}: 页级回退不画伪区域且明确显示定位精度`,
      fallback.target === null &&
        fallback.summary.includes("页级定位") &&
        !fallback.summary.includes("区域定位") &&
        fallback.count.includes("第 5 / 5 页"),
      { summary: fallback.summary, target: fallback.target },
    );
    await page.screenshot({ path: `${outDir}/${viewport.label}-page-fallback.png` });

    // 跨页 + 内部滚动到底部后，一次点击返回目标。
    await openCitation(page, valueCitations[1]);
    for (let index = 0; index < 5; index += 1) await zoomIn(page);
    const firstPageHeight = await page.evaluate(
      () => document.querySelector(".pdf-stage canvas")?.getBoundingClientRect().height ?? 0,
    );
    await page.evaluate(() =>
      [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "下一页")?.click(),
    );
    await page.waitForFunction(
      () => document.querySelector(".pdf-page-count")?.textContent?.includes("第 2 / 5 页"),
      { timeout: 20000 },
    );
    // 旋转 90° 的页 2 高度 = 页 1 宽度×缩放；等 canvas 实际换页后再量。
    // 合成页在 1440×900 下即使 240% 也不足撑出内部滚动，因此“有滚动则置底”；
    // 真实 CRWD 第 85/86 页的桌面内部滚动由 p7_f1c_real_check.mjs 单独断言。
    await page.waitForFunction(
      (height) =>
        (document.querySelector(".pdf-stage canvas")?.getBoundingClientRect().height ?? 0) >
        height + 20,
      { timeout: 20000 },
      firstPageHeight,
    );
    await new Promise((resolve) => setTimeout(resolve, 250));
    const scrolled = await page.evaluate(() => {
      const stage = document.querySelector(".pdf-stage");
      if (stage.scrollHeight > stage.clientHeight) stage.scrollTop = stage.scrollHeight;
      const canvas = stage.querySelector("canvas");
      return {
        top: stage.scrollTop,
        max: stage.scrollHeight - stage.clientHeight,
        canvasHeight: canvas?.getBoundingClientRect().height ?? 0,
        stageHeight: stage.clientHeight,
      };
    });
    await page.evaluate(() =>
      [...document.querySelectorAll("button")]
        .find((b) => b.textContent?.trim()?.startsWith("回到第 1 页"))
        ?.click(),
    );
    await page.waitForFunction(
      () => document.querySelector(".pdf-page-count")?.textContent?.includes("第 1 / 5 页"),
      { timeout: 20000 },
    );
    await page.waitForSelector("[data-pdf-target]", { timeout: 20000 });
    await new Promise((resolve) => setTimeout(resolve, 350));
    const returned = await measure(page);
    record(
      `${viewport.label}: 跨页后一次返回目标且不被裁切（可滚动时先置底）`,
      (scrolled.max === 0 || scrolled.top > 0) &&
        returned.target !== null &&
        returned.target.left >= returned.stage.left + 8 &&
        returned.target.right <= returned.stage.right - 8 &&
        returned.target.top >= returned.stage.top + 8 &&
        returned.target.bottom <= returned.stage.bottom - 8,
      { scrolled, target: returned.target, stage: returned.stage },
    );
    await page.screenshot({ path: `${outDir}/${viewport.label}-return-target.png` });

    record(
      `${viewport.label}: 原件经认证 Range 分段读取（206）`,
      rangeRequests.length > 0 &&
        rangeRequests.every((value) => typeof value === "string" && value.startsWith("bytes=")) &&
        rangeResponses.length > 0 &&
        rangeResponses.every((status) => status === 206),
      { requests: rangeRequests, responses: rangeResponses },
    );
    record(`${viewport.label}: 无未捕获页面/控制台错误`, errors.length === 0, errors.join(" | "));
    await page.close();
  }
} finally {
  await browser.close();
}
const passed = results.filter((result) => result.ok).length;
console.log(`RESULT ${passed}/${results.length}`);
const payload = {
  passed,
  total: results.length,
  browser: "Chrome 156.0.8078.74",
  fixture: "synthetic p7-f1c-geometry (not real CRWD chain)",
  results,
};
const fs = await import("node:fs");
fs.writeFileSync(`${outDir}/browser-check-geometry.json`, JSON.stringify(payload, null, 2));
process.exitCode = passed === results.length ? 0 : 1;
