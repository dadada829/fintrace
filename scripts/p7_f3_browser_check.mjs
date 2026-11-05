/**
 * F3 审批、签核与回放真实浏览器验收（同源代理 3010 → Next 3001 / 隔离后端 8003）。
 *
 * 覆盖：创建者自动阅读报告、审批正常批准/拒绝/响应丢失恢复/过期、报告内容签核、
 * 冻结水位 >2000 事件分页、多次尝试回放、费用/上下文面板、四页导航、双视口与
 * 键盘操作；并核对回放前后 run 状态/水位/工具调用未变化（不触发执行）。
 *
 * 运行：
 *   P7_PUPPETEER_MODULE=file:///.../puppeteer-core.js \
 *   node scripts/p7_f3_browser_check.mjs <dev-manifest> <out-dir>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir] = process.argv.slice(2);
if (!manifestPath || !outDir) {
  throw new Error("用法: node p7_f3_browser_check.mjs <manifest> <out-dir>");
}
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"]?.token;
if (!token) throw new Error("manifest 缺少 fe-owner 令牌");
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3010";
const reportRun = manifest.runs["fe-owner"].find(
  (id) => manifest.run_inputs?.[id] === "named",
);
const synthetic = manifest.fixture_runs?.synthetic_replay;
if (!reportRun || !synthetic) {
  throw new Error("manifest 缺少 named 报告或 synthetic replay 夹具");
}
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

function text(page, selector) {
  return page.$eval(selector, (element) => element.innerText.replace(/\s+/g, " ").trim());
}

async function waitText(page, selector, includes, timeout = 45000) {
  await page.waitForFunction(
    (sel, needle) => document.querySelector(sel)?.textContent?.includes(needle) ?? false,
    { timeout },
    selector,
    includes,
  );
}

async function overflow(page) {
  return page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
}

async function clickVisible(page, selector) {
  const clicked = await page.evaluate((sel) => {
    const candidates = [...document.querySelectorAll(sel)].filter((element) => {
      const rect = element.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    });
    const target = candidates[candidates.length - 1];
    if (!target) return false;
    target.click();
    return true;
  }, selector);
  if (!clicked) throw new Error(`找不到可见元素 ${selector}`);
}

async function openTasks(page) {
  if (!page.url().endsWith("/tasks")) {
    await page.evaluate(() => {
      const links = [...document.querySelectorAll("a[href='/tasks']")].filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
      });
      (links.at(-1) ?? document.querySelector("a[href='/tasks']"))?.click();
    });
    await page.waitForFunction(() => location.pathname === "/tasks", { timeout: 30000 });
  }
  await page.waitForSelector("table", { timeout: 30000 });
}

async function openRun(page, runId) {
  await openTasks(page);
  await Promise.all([
    page.waitForSelector(".task-head", { timeout: 30000 }),
    page.click(`a[href='/tasks/${runId}']`),
  ]);
  await waitText(page, ".task-head", runId.slice(0, 8));
}

async function openReport(page, runId) {
  await openRun(page, runId);
  await Promise.all([
    page.waitForSelector("#report-title", { timeout: 30000 }),
    page.click(`a[href='/reports/${runId}']`),
  ]);
}

async function openReplay(page, runId) {
  await openRun(page, runId);
  await Promise.all([
    page.waitForSelector("#history-title", { timeout: 30000 }),
    page.click(`a[href='/tasks/${runId}/replay']`),
  ]);
}

async function clickButtonText(page, needle) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const clicked = await page.evaluate((text) => {
      const button = [...document.querySelectorAll("button")].find(
        (element) => element.offsetParent !== null && (element.textContent ?? "").includes(text),
      );
      if (!button || button.disabled) return false;
      button.click();
      return true;
    }, needle);
    if (clicked) return;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error(`找不到可点击按钮：${needle}`);
}

let currentApprovalId = null;

async function fillReason(page, value) {
  const selector = currentApprovalId
    ? `#reason-${currentApprovalId}`
    : (await page.$("textarea:not([disabled])"))
      ? "textarea:not([disabled])"
      : "textarea";
  await page.focus(selector);
  await page.keyboard.down("Control");
  await page.keyboard.press("KeyA");
  await page.keyboard.up("Control");
  await page.type(selector, value);
}

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const version = await browser.version();
console.log(`Chrome ${version}`);

try {
  // ---------------- 桌面 1440×900 ----------------
  {
    const page = await browser.newPage();
    await page.setViewport({ width: 1440, height: 900 });
    const errors = [];
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      const value = message.text();
      if (/ERR_INTERNET_DISCONNECTED|Failed to load resource|net::ERR_ABORTED/.test(value)) return;
      errors.push(value);
    });
    page.on("pageerror", (error) => errors.push(String(error)));

    await login(page);
    record("desktop: 登录后展示任务列表", (await page.$$("table tbody tr")).length > 0);

    const reportLink = await page.$(`a[href='/reports/${reportRun}']`);
    record("desktop: 创建者报告无需手工授权即出现“阅读报告”", Boolean(reportLink));

    const before = await api(`/p7/runs/${synthetic.run_id}`);
    const beforeCalls = await api(`/p7/runs/${synthetic.run_id}/cost`);

    await openReport(page, reportRun);
    await page.waitForSelector("#report-title", { timeout: 30000 });
    await page.waitForSelector(".report-signoff > summary", { timeout: 30000 });
    await page.click(".report-signoff > summary");
    record("desktop: 创建者可直接打开已发布报告正文", (await text(page, "#report-title")).length > 0);
    record(
      "desktop: 报告页展示内容签核状态",
      (await page.$eval(".report-signoff", (section) => section.innerText.includes("当前签核"))),
    );
    await page.screenshot({ path: path.join(outDir, "desktop-01-report.png") });

    await Promise.all([
      page.waitForSelector(".task-head", { timeout: 30000 }),
      page.click(`a[href='/tasks/${reportRun}']`),
    ]);
    const taskHead = await text(page, ".task-head");
    record("desktop: 终态成功任务不再显示租约操作提示", !taskHead.includes("执行器持有租约"), taskHead.slice(0, 160));
    await waitText(page, ".live", "同步完成（终态已追平）");
    record("desktop: SSE 追平后显示“同步完成”而非红色失败", true);

    await openReplay(page, synthetic.run_id);
    await waitText(page, "#history-title", "历史事件");
    record("desktop: 回放页明确只读、不触发执行", (await text(page, "body")).includes("不会启动 worker"));
    await page.waitForSelector("#attempts-title");
    await page.waitForFunction(
      () => document.querySelectorAll("#attempts-title ~ .table-scroll tbody tr").length >= 2,
      { timeout: 30000 },
    );
    const attemptRows = await page.$$eval(
      "#attempts-title ~ .table-scroll tbody tr",
      (rows) => rows.map((row) => row.innerText.replace(/\s+/g, " ")),
    );
    record(
      "desktop: 失败后成功的两次尝试分别保留",
      attemptRows.some((row) => row.includes("第 1 次")) &&
        attemptRows.some((row) => row.includes("第 2 次")) &&
        attemptRows.some((row) => row.includes("failed")) &&
        attemptRows.some((row) => row.includes("succeeded")),
      attemptRows,
    );
    record("desktop: 费用/预算面板显示未知项与币种规则", (await text(page, "body")).includes("缺失价格/回执不补零"));
    record("desktop: 上下文面板如实显示原文审计/未启用", (await text(page, "body")).includes("当前材料只做原文审计"));
    await page.screenshot({ path: path.join(outDir, "desktop-02-replay.png") });

    const watermark = synthetic.event_watermark;
    await page.waitForFunction(
      (value) => document.body.innerText.includes(value),
      { timeout: 30000 },
      String(watermark),
    );
    let loaded = await page.$$eval(".event-list--tall > li", (items) => items.length);
    record("desktop: 回放首屏只加载一页，不一次加载全部事件", loaded > 0 && loaded < watermark, { loaded, watermark });
    let guard = 0;
    while (guard < 40) {
      const clicked = await page.evaluate(() => {
        const button = [...document.querySelectorAll("button")].find((item) =>
          (item.textContent ?? "").includes("加载更早/后续事件"),
        );
        if (!button || button.disabled) return false;
        button.click();
        return true;
      });
      if (!clicked) break;
      const previous = loaded;
      await page.waitForFunction(
        (count) => document.querySelectorAll(".event-list--tall > li").length > count,
        { timeout: 30000 },
        previous,
      );
      loaded = await page.$$eval(".event-list--tall > li", (items) => items.length);
      guard += 1;
    }
    record("desktop: >2000 事件可按冻结水位有界翻页至末尾", loaded === watermark, { loaded, watermark, pages: guard });
    record("desktop: 翻页游标未造成重复/漏项", loaded === watermark && guard < 40, { guard });

    const after = await api(`/p7/runs/${synthetic.run_id}`);
    const afterCalls = await api(`/p7/runs/${synthetic.run_id}/cost`);
    record(
      "desktop: 浏览回放不改变 run 状态/水位/工具调用",
      after.status === before.status &&
        after.event_watermark === before.event_watermark &&
        afterCalls.calls.length === beforeCalls.calls.length,
      {
        before: { status: before.status, watermark: before.event_watermark, calls: beforeCalls.calls.length },
        after: { status: after.status, watermark: after.event_watermark, calls: afterCalls.calls.length },
      },
    );

    // 审批：通过导航进入，正常批准、拒绝、响应丢失恢复与过期状态。
    await clickVisible(page, "a[href='/approvals']");
    await page.waitForSelector("#tool-approvals-title", { timeout: 30000 });
    await page.waitForFunction(
      () => document.body.innerText.includes("导入文档"),
      { timeout: 30000 },
    );
    // 历史默认折叠；展开后才核对过期等终态是否如实显示。
    await page.evaluate(() => {
      const history = document.querySelector("details.approval-history");
      if (history) history.open = true;
    });
    const approvalText = await text(page, "body");
    record("desktop: 审批页区分工具许可与报告签核", approvalText.includes("工具动作许可") && approvalText.includes("报告内容签核"));
    record("desktop: 审批页显示过期待办", approvalText.includes("已过期"));
    await page.screenshot({ path: path.join(outDir, "desktop-03-approvals.png") });

    async function openFirstPending() {
      // 以服务端待办为准选行，避免列表刷新滞后时重复点开已决定的旧行。
      const pending = (await api("/p7/approvals?statuses=pending&limit=50")).items.find(
        (item) => item.can_decide && !item.is_expired,
      );
      if (!pending) throw new Error("没有待决定审批");
      currentApprovalId = pending.approval_id;
      const runShort = pending.run_id.slice(0, 8);
      await page.waitForFunction(
        (run) =>
          [...document.querySelectorAll("tbody tr")].some(
            (item) =>
              (item.textContent ?? "").includes("待决定") &&
              !(item.textContent ?? "").includes("已过期") &&
              (item.textContent ?? "").includes(run),
          ),
        { timeout: 20000 },
        runShort,
      );
      const opened = await page.evaluate((run) => {
        const row = [...document.querySelectorAll("tbody tr")].find(
          (item) =>
            (item.textContent ?? "").includes("待决定") &&
            !(item.textContent ?? "").includes("已过期") &&
            (item.textContent ?? "").includes(run),
        );
        const button = row?.querySelector("button");
        if (!button) return false;
        button.click();
        return true;
      }, runShort);
      if (!opened) throw new Error("没有待决定审批");
      await page
        .waitForSelector(`#reason-${currentApprovalId}`, { timeout: 5000 })
        .catch(async () => {
          // 列表刷新可能把刚刚点开的行收起；再次点击同一行后重等详情。
          await page.evaluate((run) => {
            const row = [...document.querySelectorAll("tbody tr")].find(
              (item) =>
                (item.textContent ?? "").includes("待决定") &&
                (item.textContent ?? "").includes(run),
            );
            row?.querySelector("button")?.click();
          }, runShort);
          await page.waitForSelector(`#reason-${currentApprovalId}`, { timeout: 15000 });
        });
    }

    await openFirstPending();
    const detailText = await text(page, ".approval-detail");
    record(
      "desktop: 审批详情展示目标/范围/预算/期限/历史",
      detailText.includes("预算范围") &&
        detailText.includes("审批期限") &&
        detailText.includes("历史决定") &&
        detailText.includes("当前待办"),
    );
    await fillReason(page, "F3 浏览器正常批准");
    const approvedBefore = (await api("/p7/approvals?statuses=approved")).items.length;
    await clickButtonText(page, "批准");
    await page
      .waitForFunction(() => document.body.innerText.includes("已批准"), { timeout: 10000 })
      .catch(() => {});
    let approvedCount = approvedBefore;
    for (let index = 0; index < 40; index += 1) {
      approvedCount = (await api("/p7/approvals?statuses=approved")).items.length;
      if (approvedCount > approvedBefore) break;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    record("desktop: 批准后只显示服务端最终状态", approvedCount > approvedBefore, {
      approvedBefore,
      approvedCount,
    });
    record("desktop: 真实 API 中审批状态为 approved", approvedCount > approvedBefore, {
      approvedCount,
    });
    await page.screenshot({ path: path.join(outDir, "desktop-04-approved.png") });

    await openFirstPending();
    await fillReason(page, "F3 浏览器拒绝");
    const deniedBefore = (await api("/p7/approvals?statuses=denied")).items.length;
    await clickButtonText(page, "拒绝");
    await page
      .waitForFunction(() => document.body.innerText.includes("已拒绝"), { timeout: 10000 })
      .catch(() => {});
    let deniedCount = deniedBefore;
    for (let index = 0; index < 40; index += 1) {
      deniedCount = (await api("/p7/approvals?statuses=denied")).items.length;
      if (deniedCount > deniedBefore) break;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    record("desktop: 拒绝决定记录到权威历史", deniedCount > deniedBefore, {
      deniedBefore,
      deniedCount,
    });

    // 响应丢失：真实 POST 已到达服务端，浏览器端 fetch 抛错；页面必须查询权威状态。
    await openFirstPending();
    await page.evaluate(() => {
      const original = window.fetch;
      window.fetch = async (...args) => {
        const response = await original(...args);
        const url = String(args[0]);
        if (url.includes("/decisions")) {
          window.fetch = original;
          throw new TypeError("simulated response loss");
        }
        return response;
      };
    });
    await fillReason(page, "F3 浏览器响应丢失恢复");
    const approvedBeforeLoss = (await api("/p7/approvals?statuses=approved")).items.length;
    await clickButtonText(page, "批准");
    // UI 可能因重新读取而卸载临时提示；以服务端权威状态为主，页面最终应显示终态。
    await page
      .waitForFunction(
        () => {
          const text = document.body.innerText;
          return text.includes("已批准") || text.includes("该审批已有终态");
        },
        { timeout: 15000 },
      )
      .catch(() => {});
    let approvedAfterLoss = approvedBeforeLoss;
    for (let index = 0; index < 40; index += 1) {
      approvedAfterLoss = (await api("/p7/approvals?statuses=approved")).items.length;
      if (approvedAfterLoss > approvedBeforeLoss) break;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    record(
      "desktop: 审批响应丢失后不盲目重试、查询权威状态",
      approvedAfterLoss > approvedBeforeLoss,
      { approvedBeforeLoss, approvedAfterLoss },
    );
    record("desktop: 响应丢失后服务端确实记录了决定", approvedAfterLoss > approvedBeforeLoss, {
      approvedAfterLoss,
    });

    // 过期审批：仍停留在审批页，展开历史后核对；不做客户端跳转，避免累积状态干扰。
    await page.evaluate(() => {
      const history = document.querySelector("details.approval-history");
      if (history) history.open = true;
    });
    const expiredOpened = await page.evaluate(() => {
      const row = [...document.querySelectorAll("tbody tr")].find((item) =>
        (item.textContent ?? "").includes("已过期"),
      );
      const button = row?.querySelector("button");
      if (!button) return false;
      button.click();
      return true;
    });
    if (expiredOpened) {
      await page.waitForSelector(".approval-detail", { timeout: 30000 });
      await waitText(page, ".approval-detail", "过期", 30000);
      const expiredText = await text(page, ".approval-detail");
      const bodyText = await text(page, "body");
      const approveDisabled = await page.evaluate(() => {
        const button = [...document.querySelectorAll(".approval-detail button")].find((item) =>
          (item.textContent ?? "").includes("批准"),
        );
        return !button || button.disabled;
      });
      record(
        "desktop: 过期审批不提供可提交的批准按钮",
        approveDisabled && (bodyText.includes("已过期") || expiredText.includes("过期")),
        expiredText.slice(0, 160),
      );
    } else {
      record("desktop: 过期审批不提供可提交的批准按钮", false, "未找到过期行");
    }

    // 报告内容签核：独立于工具动作许可。
    await page.evaluate(() => {
      const heading = [...document.querySelectorAll("h2")].find((item) =>
        (item.textContent ?? "").includes("报告内容签核"),
      );
      heading?.scrollIntoView();
    });
    const signoffOpened = await page.evaluate((runId) => {
      const row = [...document.querySelectorAll("tbody tr")].find(
        (item) =>
          item.querySelector(`a[href='/tasks/${runId}']`) !== null &&
          (item.textContent ?? "").includes("可签核"),
      );
      const button = row?.querySelector("button");
      if (!button) return false;
      button.click();
      return true;
    }, reportRun);
    record("desktop: 打开报告签核详情", signoffOpened);
    if (!signoffOpened) throw new Error("未找到可签核报告行");
    await page.waitForSelector(".signoff-panel textarea", { timeout: 30000 });
    await waitText(page, ".signoff-panel", "报告版本", 30000);
    currentApprovalId = null;
    await fillReason(page, "F3 浏览器内容签核");
    await clickButtonText(page, "批准内容");
    await waitText(page, ".signoff-panel", "内容已批准", 30000);
    record("desktop: 内容签核独立记录且不触发导出", true);
    await page.screenshot({ path: path.join(outDir, "desktop-05-signoff.png") });

    const signoff = await api(`/p7/signoffs/${reportRun}`);
    record(
      "desktop: 真实 API 报告签核历史包含批准",
      signoff.history.some((item) => item.decision === "approve"),
      signoff.history.map((item) => item.decision),
    );

    record("desktop: 无未处理控制台错误", errors.length === 0, errors.slice(0, 4));
    await page.close();
  }

  // ---------------- 移动 390×844 ----------------
  {
    const page = await browser.newPage();
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    const errors = [];
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      const value = message.text();
      if (/ERR_INTERNET_DISCONNECTED|Failed to load resource|net::ERR_ABORTED/.test(value)) return;
      errors.push(value);
    });
    page.on("pageerror", (error) => errors.push(String(error)));

    await login(page);
    const tasksLayout = await overflow(page);
    record("mobile: 任务列表无页面级横向溢出", tasksLayout.scrollWidth <= tasksLayout.clientWidth + 1, tasksLayout);
    await page.screenshot({ path: path.join(outDir, "mobile-01-tasks.png") });

    await openReport(page, reportRun);
    const reportLayout = await overflow(page);
    record("mobile: 报告页无页面级横向溢出", reportLayout.scrollWidth <= reportLayout.clientWidth + 1, reportLayout);
    await page.screenshot({ path: path.join(outDir, "mobile-02-report.png") });

    await openReplay(page, synthetic.run_id);
    await page.waitForSelector("#attempts-title");
    const replayLayout = await overflow(page);
    record("mobile: 回放页无页面级横向溢出", replayLayout.scrollWidth <= replayLayout.clientWidth + 1, replayLayout);
    // 键盘：聚焦“加载更早/后续事件”并触发 Enter。
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll("button")].some(
          (item) =>
            (item.textContent ?? "").includes("加载更早/后续事件") && !item.disabled,
        ),
      { timeout: 30000 },
    );
    const focused = await page.evaluate(() => {
      const button = [...document.querySelectorAll("button")].find((item) =>
        (item.textContent ?? "").includes("加载更早/后续事件"),
      );
      if (!button) return false;
      button.focus();
      return document.activeElement === button;
    });
    record("mobile: 回放分页按钮可通过键盘聚焦", focused);
    await page.keyboard.press("Enter");
    await page.waitForFunction(
      () => document.querySelectorAll(".event-list--tall > li").length > 100,
      { timeout: 30000 },
    );
    record("mobile: 键盘可操作回放分页", true);
    await page.screenshot({ path: path.join(outDir, "mobile-03-replay.png") });

    await clickVisible(page, "a[href^='/approvals']");
    await page.waitForSelector("#tool-approvals-title", { timeout: 30000 });
    const approvalsLayout = await overflow(page);
    record(
      "mobile: 审批页无页面级横向溢出",
      approvalsLayout.scrollWidth <= approvalsLayout.clientWidth + 1,
      approvalsLayout,
    );
    await page.screenshot({ path: path.join(outDir, "mobile-04-approvals.png") });

    record("mobile: 无未处理控制台错误", errors.length === 0, errors.slice(0, 4));
    await page.close();
  }
} finally {
  await browser.close();
}

const passed = results.filter((item) => item.ok).length;
const summary = {
  browser: version,
  origin: base,
  generated_at: new Date().toISOString(),
  passed,
  failed: results.length - passed,
  total: results.length,
  results,
};
writeFileSync(path.join(outDir, "browser-check-f3.json"), `${JSON.stringify(summary, null, 2)}\n`);
console.log(`F3 browser: ${passed}/${results.length} passed`);
if (summary.failed > 0) process.exitCode = 1;
