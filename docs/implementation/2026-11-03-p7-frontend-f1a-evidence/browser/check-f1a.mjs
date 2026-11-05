// F1a 真实浏览器检查：登录、任务入口、报告阅读、计算依赖、状态与双视口。
// 用法：node check-f1a.mjs <manifest> <outDir> [origin]
// 需要 puppeteer-core（F0 沿用仓库外临时目录安装，不进入前端依赖）。
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

import puppeteer from "puppeteer-core";

const [manifestPath, outDir, origin = "http://127.0.0.1:3000"] = process.argv.slice(2);
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = (name) => manifest.principals[name].token;
const ownerRun = manifest.report_grants["fe-owner"][0];
const unpublished = manifest.runs["fe-owner"].find(
  (runId) => !manifest.report_grants["fe-owner"].includes(runId),
);
mkdirSync(outDir, { recursive: true });

const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: ["--no-first-run"],
});
const results = [];
const record = (name, ok, detail = "") => {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
};

async function signIn(page, value) {
  await page.waitForSelector("input[name=operator-token]");
  await page.type("input[name=operator-token]", value);
  await page.click("button[type=submit]");
}

async function states(page) {
  return page.$$eval("[data-state]", (els) => els.map((el) => el.getAttribute("data-state")));
}

async function waitForSettledState(page) {
  await page.waitForFunction(
    () => {
      const values = [...document.querySelectorAll("[data-state]")].map(
        (el) => el.getAttribute("data-state"),
      );
      return values.length > 0 && !values.includes("loading");
    },
    { timeout: 20000 },
  );
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(outDir, `${name}.png`) });
}

async function scrollTo(page, selector) {
  await page.$eval(selector, (el) => el.scrollIntoView({ block: "start" }));
  await new Promise((resolve) => setTimeout(resolve, 150));
}

for (const vp of [
  { label: "desktop-1440x900", width: 1440, height: 900 },
  { label: "mobile-390x844", width: 390, height: 844 },
]) {
  const page = await browser.newPage();
  await page.setViewport({ width: vp.width, height: vp.height });
  const consoleErrors = [];
  const reportCalls = [];
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => consoleErrors.push(String(error)));
  page.on("response", (response) => {
    const url = response.url();
    if (url.includes("/api/v1/p7/runs/")) reportCalls.push(url);
  });

  await page.goto(`${origin}/`, { waitUntil: "networkidle0" });
  record(`${vp.label}: / 重定向到 /tasks`, new URL(page.url()).pathname === "/tasks");
  const navDisplay = await page.$eval("#primary-nav", (el) => getComputedStyle(el).display);
  record(
    `${vp.label}: 未登录时只显示登录表单，主导航不可见`,
    !!(await page.$("input[name=operator-token]")) && navDisplay === "none",
    navDisplay,
  );

  await signIn(page, token("fe-owner"));
  await page.waitForSelector("table", { timeout: 20000 });
  const reportLink = await page.$(`a[href="/reports/${ownerRun}"]`);
  record(`${vp.label}: 任务列表出现“阅读报告”入口`, !!reportLink);
  const linkText = reportLink ? await reportLink.evaluate((el) => el.textContent.trim()) : "";
  record(`${vp.label}: 入口文案为“阅读报告”`, linkText === "阅读报告", linkText);
  const kindText = await page.$eval("tbody tr td:nth-child(2)", (el) => el.textContent.trim());
  record(`${vp.label}: 任务类型显示中文业务标签`, kindText === "财务尽调", kindText);
  await shot(page, `${vp.label}-01-tasks`);

  await reportLink.click();
  await page.waitForSelector("#report-title", { timeout: 20000 });
  record(`${vp.label}: 从任务进入已发布报告`, new URL(page.url()).pathname === `/reports/${ownerRun}`);

  const heading = await page.$eval("h1", (el) => el.textContent.trim());
  record(`${vp.label}: 报告标题为业务标题`, heading === "财务尽调报告", heading);
  const headerText = await page.$eval(".report-heading", (el) => el.innerText);
  const summaryText = await page.$eval(".report-summary", (el) => el.innerText);
  record(
    `${vp.label}: 首屏先给分析对象与报告期间`,
    headerText.includes("分析对象") &&
      headerText.includes("企业名称未在报告中登记") &&
      headerText.includes("报告期间"),
    headerText.replace(/\n/g, " | ").slice(0, 120),
  );
  record(
    `${vp.label}: 报告状态与覆盖概况用明确口径`,
    headerText.includes("报告降级") &&
      summaryText.includes("报告概览") &&
      /已评估 \d+ 项/.test(summaryText) &&
      /未评估 \d+ 项/.test(summaryText) &&
      /已完成 \d+ 节/.test(summaryText) &&
      /未评估 \d+ 节/.test(summaryText),
  );

  const pageText = await page.evaluate(() => document.body.innerText);
  const uuid = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
  const sha = /[0-9a-f]{64}/i;
  const techMarkers = [
    "p5-diligence-report",
    "p7-report-read",
    "p5-analysis-scope",
    "artifact",
    "SnapshotFact",
    "table_cell",
    "published_sha",
    "policy_sha",
    "input_sha",
    "p5-rule:",
    "million",
    "冻结政策",
    "Decimal",
    "服务端渲染文本",
    "内部标识已隐藏",
  ];
  record(
    `${vp.label}: 普通页面不出现 UUID/哈希/契约/内部实现说明`,
    !uuid.test(pageText) && !sha.test(pageText) && techMarkers.every((marker) => !pageText.includes(marker)),
    (pageText.match(uuid) ?? pageText.match(sha) ?? [""])[0],
  );

  const findings = await page.$eval("#report-findings", (el) => el.textContent);
  record(
    `${vp.label}: 无已核实发现时说明检查范围与无法判断项`,
    findings.includes("未形成已核实发现") &&
      findings.includes("已评估规则") &&
      findings.includes("无法判断") &&
      findings.includes("不等于没有风险"),
  );

  const counts = await page.evaluate(() => ({
    rules: document.querySelectorAll("#report-rules tbody tr").length,
    claims: document.querySelectorAll("#report-claims .claim").length,
    citations: document.querySelectorAll("#report-citations .citation").length,
    sections: document.querySelectorAll("#report-limits tbody tr").length,
    markdownHeadings: document.querySelectorAll("#report-body h2").length,
  }));
  record(
    `${vp.label}: 规则/数值/引用/章节/正文均有真实内容`,
    counts.rules > 0 && counts.claims > 0 && counts.citations > 0 && counts.sections > 0 && counts.markdownHeadings > 0,
    JSON.stringify(counts),
  );
  await shot(page, `${vp.label}-02-report-top`);

  const layout = await page.$eval(".report__layout", (el) => getComputedStyle(el).gridTemplateColumns);
  if (vp.width >= 1200) {
    record(`${vp.label}: 宽屏使用“目录 + 正文”两栏`, layout.trim().split(/\s+/).length === 2, layout);
  } else {
    record(`${vp.label}: 窄屏使用单栏阅读`, layout.trim().split(/\s+/).length === 1, layout);
  }

  await scrollTo(page, "#report-claims");
  const firstButton = await page.$("#report-claims .claim button");
  await page.focus("#report-claims .claim button");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#report-claims .claim__panel", { timeout: 20000 });
  const expanded = await firstButton.evaluate((el) => el.getAttribute("aria-expanded"));
  record(`${vp.label}: 键盘 Enter 可展开计算依赖`, expanded === "true");
  let claimResponse = null;
  if (!reportCalls.some((url) => url.includes("/claims/"))) {
    claimResponse = await page
      .waitForResponse((response) => response.url().includes("/claims/"), { timeout: 20000 })
      .catch(() => null);
  }
  await page
    .waitForFunction(
      () => {
        const panel = document.querySelector("#report-claims .claim__panel");
        return !!panel && /计算输入（|直接来源|读取失败|不存在或无权访问/.test(panel.textContent ?? "");
      },
      { timeout: 20000 },
    )
    .catch(() => null);
  const detailText = await page.$eval("#report-claims .claim__panel", (el) => el.textContent);
  record(
    `${vp.label}: 计算依据显示指标名称、来源位置与说明`,
    detailText.includes("销售收入") &&
      detailText.includes("申报文件 1") &&
      detailText.includes("页面不做单位换算或重新计算"),
    detailText.slice(0, 90),
  );
  record(
    `${vp.label}: 计算依据不出现文档 UUID/摘要或事实类型`,
    !/[0-9a-f]{8}-[0-9a-f]{4}-/i.test(detailText) &&
      !/[0-9a-f]{64}/i.test(detailText) &&
      !detailText.includes("SnapshotFact") &&
      !detailText.includes("table_cell"),
  );
  const claimCall = claimResponse?.url() ?? reportCalls.find((url) => url.includes("/claims/"));
  const claimPattern = new RegExp(
    `^${origin.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}/api/v1/p7/runs/${ownerRun}/claims/[0-9a-f-]{36}$`,
  );
  record(`${vp.label}: claim 请求为 /runs/{runId}/claims/{claimId}`, !!claimCall && claimPattern.test(claimCall), claimCall ?? "无请求");
  const tap = await firstButton.evaluate((el) => {
    const rect = el.getBoundingClientRect();
    return { width: Math.round(rect.width), height: Math.round(rect.height) };
  });
  const minTap = vp.width < 768 ? 44 : 32;
  record(`${vp.label}: 展开按钮高度 ≥ ${minTap}px`, tap.height >= minTap, JSON.stringify(tap));
  await shot(page, `${vp.label}-03-report-claims`);

  await scrollTo(page, "#report-citations");
  const citationText = await page.$eval("#report-citations", (el) => el.innerText);
  record(
    `${vp.label}: 引用使用文档名、表格位置与原文`,
    citationText.includes("申报文件 1") &&
      (citationText.includes("aapl-10k.htm") || citationText.includes("文件名未登记")) &&
      /表 \d+/.test(citationText) &&
      citationText.includes("引用 1") &&
      citationText.includes("销售收入"),
  );
  record(
    `${vp.label}: 引用不出现 UUID/摘要`,
    !/[0-9a-f]{8}-[0-9a-f]{4}-/i.test(citationText) && !/[0-9a-f]{64}/i.test(citationText),
  );
  await shot(page, `${vp.label}-07-report-citations`);

  await scrollTo(page, "#report-body");
  const bodyText = await page.$eval("#report-body", (el) => el.innerText);
  record(
    `${vp.label}: 正文不含主体/摘要/声明/命题标识`,
    !bodyText.includes("主体：") &&
      !bodyText.includes("冻结输入：") &&
      !bodyText.includes("；声明") &&
      !/[0-9a-f]{8}-[0-9a-f]{4}-/i.test(bodyText) &&
      !/[0-9a-f]{64}/i.test(bodyText),
  );
  record(
    `${vp.label}: 正文转换为业务说明`,
    bodyText.includes("输入质量") &&
      bodyText.includes("方法与限制") &&
      bodyText.includes("已登记输入") &&
      bodyText.includes("精确十进制") &&
      !bodyText.includes("冻结政策") &&
      !bodyText.includes("Decimal") &&
      !bodyText.includes("服务端"),
  );
  await shot(page, `${vp.label}-08-report-body`);

  await scrollTo(page, "#report-limits");
  const limits = await page.$eval("#report-limits", (el) => el.textContent);
  record(
    `${vp.label}: 未评估章节按原因组织并可读`,
    limits.includes("未评估原因与影响") &&
      limits.includes("未评估") &&
      limits.includes("输入缺失"),
  );
  await shot(page, `${vp.label}-04-report-limits`);

  const overflow = await page.evaluate(() => ({
    page: document.documentElement.scrollWidth > window.innerWidth,
    table: (() => {
      const el = document.querySelector("#report-rules .table-scroll");
      return el ? el.scrollWidth > el.clientWidth : false;
    })(),
  }));
  record(`${vp.label}: 页面本身不横向溢出（宽表在区域内滚动）`, !overflow.page, JSON.stringify(overflow));

  const h1Count = await page.$$eval("h1", (els) => els.length);
  record(`${vp.label}: 每页只有一个 h1`, h1Count === 1, String(h1Count));

  // 整页跳转会清空内存会话，因此每次 goto 受保护路由后重新认证。
  await page.goto(`${origin}/reports/${unpublished}`, { waitUntil: "networkidle0" });
  await signIn(page, token("fe-owner"));
  await waitForSettledState(page);
  const unpublishedStates = await states(page);
  const unpublishedText = await page.evaluate(() => document.body.innerText);
  record(
    `${vp.label}: 未发布 run 显示“尚未发布”而不是空列表`,
    unpublishedStates.includes("not_published") && unpublishedText.includes("尚未发布"),
    unpublishedStates.join(","),
  );
  record(
    `${vp.label}: 未发布状态提供返回任务入口`,
    !!(await page.$(`a[href="/tasks"]`)),
  );
  await shot(page, `${vp.label}-05-not-published`);

  await page.click(".topbar .button:last-child");
  await page.goto(`${origin}/reports/${ownerRun}`, { waitUntil: "networkidle0" });
  await signIn(page, token("fe-reader"));
  await waitForSettledState(page);
  const forbiddenStates = await states(page);
  const forbiddenText = await page.$eval("[data-state]", (el) => el.textContent);
  record(
    `${vp.label}: 有报告全局能力但无授权 → 权限不足（不是空报告）`,
    forbiddenStates.includes("forbidden") && /授权|权限不足/.test(forbiddenText),
    forbiddenStates.join(","),
  );
  await shot(page, `${vp.label}-06-forbidden`);

  await page.click(".topbar .button:last-child");
  await signIn(page, "y".repeat(64));
  await page.waitForFunction(() => document.body.innerText.includes("会话失效"), {
    timeout: 20000,
  });
  record(
    `${vp.label}: 未知令牌 → 会话失效并回到登录`,
    !!(await page.$("input[name=operator-token]")),
  );

  // 身份切换后旧报告内容必须清空：走客户端导航，避免整页刷新丢会话。
  await page.goto(`${origin}/tasks`, { waitUntil: "networkidle0" });
  await signIn(page, token("fe-owner"));
  await page.waitForSelector(`a[href="/reports/${ownerRun}"]`, { timeout: 20000 });
  await page.click(`a[href="/reports/${ownerRun}"]`);
  await page.waitForSelector("#report-title", { timeout: 20000 });
  await page.click(".topbar .button:last-child");
  await page.waitForSelector("input[name=operator-token]", { timeout: 20000 });
  record(`${vp.label}: 退出后报告内容清空`, !(await page.$("#report-title")));

  const relevant = consoleErrors.filter((text) => !/status of 40[134]/.test(text));
  record(`${vp.label}: 无未捕获页面/控制台错误`, relevant.length === 0, relevant.join(" | "));
  await page.close();
}

const version = await browser.version();
await browser.close();
writeFileSync(
  path.join(outDir, "browser-check.json"),
  JSON.stringify({ browser: version, origin, results }, null, 2),
);
const failed = results.filter((result) => !result.ok).length;
console.log(`\nbrowser=${version} total=${results.length} failed=${failed}`);
process.exit(failed ? 1 : 0);
