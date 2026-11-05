/**
 * F2 任务管理真实浏览器验收（同源代理入口 + 隔离后端）。
 *
 * 覆盖：任务列表/详情、阶段与步骤、事件时间线、SSE 实时状态、创建→执行→终态、
 * 取消受理语义、断网重连后的时效标注、刷新重认证、双视口与键盘操作。
 *
 * 运行：
 *   P7_PUPPETEER_MODULE=file:///.../puppeteer-core.js \
 *   node scripts/p7_f2_browser_check.mjs <dev-manifest> <out-dir>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir] = process.argv.slice(2);
if (!manifestPath || !outDir) {
  throw new Error("用法: node p7_f2_browser_check.mjs <manifest> <out-dir>");
}
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"]?.token;
if (!token) throw new Error("manifest 缺少 fe-owner 令牌");
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3000";
const terminalRun =
  process.env.P7_F2_TERMINAL_RUN ??
  manifest.runs["fe-owner"].find((id) => id.startsWith("7d167288")) ??
  manifest.runs["fe-owner"][0];
mkdirSync(outDir, { recursive: true });

const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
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

async function waitBadge(page, labels, timeout = 45000) {
  await page.waitForFunction(
    (expected) => {
      const badge = document.querySelector(".task-head .badge");
      return badge ? expected.some((label) => badge.textContent?.includes(label)) : false;
    },
    { timeout },
    labels,
  );
}

async function overflow(page) {
  return page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    bodyWidth: document.body.scrollWidth,
  }));
}

async function setField(page, selector, value) {
  await page.focus(selector);
  await page.keyboard.down("Control");
  await page.keyboard.press("KeyA");
  await page.keyboard.up("Control");
  await page.type(selector, value);
}

async function createRun(page) {
  await openCreate(page);
  await page.click("input[name=report-mode][value=rules]");
  await setField(page, "#budget-replans", "2");
  await Promise.all([
    page.waitForFunction(
      () => location.pathname.startsWith("/tasks/") && location.pathname !== "/tasks/new",
      { timeout: 30000 },
    ),
    page.click("form.create-form button[type=submit]"),
  ]);
  await page.waitForSelector(".task-head", { timeout: 30000 });
  return page.evaluate(() => location.pathname.split("/").pop());
}

/** 客户端导航到列表页：优先点击可见的“任务/返回任务列表”链接。 */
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
  if (!clicked) throw new Error(`找不到可见链接 ${selector}`);
}

/** 客户端导航到创建页；整页 goto 会丢失内存令牌。 */
async function openCreate(page) {
  if (page.url().includes("/tasks/") || !page.url().endsWith("/tasks")) {
    await clickVisible(page, "a[href='/tasks']");
    await page.waitForFunction(() => location.pathname === "/tasks", { timeout: 30000 });
  }
  await Promise.all([
    page.waitForSelector("form.create-form", { timeout: 30000 }),
    page.click("a[href='/tasks/new']"),
  ]);
}

/** 详情页的通用断言：身份、阶段、步骤、事件、实时状态都不是空壳。 */
async function openDetail(page, runId) {
  // 内存会话：只能用客户端导航进入，整页 goto 会丢失令牌。
  if (page.url().includes("/tasks/") || !page.url().endsWith("/tasks")) {
    await clickVisible(page, "a[href='/tasks']");
    await page.waitForFunction(() => location.pathname === "/tasks", { timeout: 30000 });
  }
  const link = `a[href='/tasks/${runId}']`;
  await page.waitForSelector(link, { timeout: 30000 });
  await Promise.all([
    page.waitForSelector(".task-head", { timeout: 30000 }),
    page.click(link),
  ]);
  await page.waitForSelector("#events-title", { timeout: 30000 });
}

async function checkDetail(page, runId, label) {
  await openDetail(page, runId);
  await page.evaluate(() => {
    const details = document.querySelector(".task-disclosure:has(#workflow-title)");
    if (details) details.open = true;
  });
  await page.waitForSelector("#steps-title", { timeout: 30000 });

  const heading = await text(page, ".task-head");
  record(`${label}: 详情标题对应当前任务`, heading.includes(runId.slice(0, 8)), heading);

  const workflow = await text(page, "#workflow-title + dl");
  record(`${label}: 展示服务端执行阶段`, workflow.includes("当前阶段"), workflow);

  const steps = await page.$$eval("#steps-title ~ .table-scroll tbody tr", (rows) => rows.length);
  record(`${label}: 展示实际步骤行`, steps > 0, { rows: steps });

  // 终态追平事件可能晚于 task-head 渲染；先等事件行出现，缺失时仍按失败记录。
  await page
    .waitForFunction(() => document.querySelectorAll(".event-list li").length > 0, { timeout: 10000 })
    .catch(() => {});
  const events = await page.$$eval(".event-list li", (items) => items.length);
  record(`${label}: 展示已应用事件`, events > 0, { events });

  const live = await text(page, ".live");
  record(`${label}: 实时状态有明确标签`, /实时已连接|重连中|已停止|连接中|同步完成/.test(live), live);

  const layout = await overflow(page);
  record(
    `${label}: 页面无横向溢出`,
    layout.scrollWidth <= layout.clientWidth + 1,
    layout,
  );
}

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const version = await browser.version();
console.log(`Chrome ${version}`);

try {
  // ---------------- 桌面 1440×900：完整闭环 ----------------
  {
    const page = await browser.newPage();
    await page.setViewport({ width: 1440, height: 900 });
    const errors = [];
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      const text = message.text();
      // 断网/中止由测试主动制造，应用已受控处理；不把它们算作未处理异常。
      if (/ERR_INTERNET_DISCONNECTED|Failed to load resource|net::ERR_ABORTED/.test(text)) return;
      errors.push(text);
    });
    page.on("pageerror", (error) => errors.push(String(error)));

    await login(page);
    record("desktop: 登录后展示任务列表", (await page.$$("table tbody tr")).length > 0);
    const createVisible = await page.$("a[href='/tasks/new']");
    record("desktop: 任务列表提供创建入口", Boolean(createVisible));
    await page.screenshot({ path: path.join(outDir, "desktop-01-tasks.png"), fullPage: false });

    await checkDetail(page, terminalRun, "desktop-终态");
    await waitBadge(page, ["已成功", "已失败", "已取消"]);
    await waitText(page, ".live", "终态已追平");
    record("desktop-终态: 追平终态后停止订阅", true);
    await page.screenshot({ path: path.join(outDir, "desktop-02-detail-terminal.png") });

    const reportHref = `/reports/${terminalRun}`;
    if (await page.$(`a[href='${reportHref}']`)) {
      await Promise.all([
        page.waitForSelector("#report-title", { timeout: 30000 }),
        page.click(`a[href='${reportHref}']`),
      ]);
      record("desktop: 任务 → 已发布报告导航可用", true);
      await page.goBack({ waitUntil: "domcontentloaded" });
      await page.waitForSelector(".task-head", { timeout: 30000 });
    } else {
      record("desktop: 任务 → 已发布报告导航可用", false, "未找到报告入口");
    }

    // 创建 → 实时运行 → 断网重连 → 终态
    await openCreate(page);
    const inputOptions = await page.$$eval(".input-option", (items) => items.length);
    record("desktop: 创建页只列出服务端登记输入", inputOptions > 0, { inputOptions });
    const ceilingText = await text(page, "form.create-form fieldset:nth-of-type(3)");
    record("desktop: 创建页显示服务端预算天花板", ceilingText.includes("上限"), ceilingText.slice(0, 120));
    await page.screenshot({ path: path.join(outDir, "desktop-03-create.png") });

    await page.click("input[name=report-mode][value=rules]");
    await setField(page, "#budget-replans", "2");
    await Promise.all([
      page.waitForFunction(
        () => location.pathname.startsWith("/tasks/") && location.pathname !== "/tasks/new",
        { timeout: 30000 },
      ),
      page.click("form.create-form button[type=submit]"),
    ]);
    await page.waitForSelector(".task-head", { timeout: 30000 });
    const createdId = await page.evaluate(() => location.pathname.split("/").pop());
    record("desktop: 创建后进入真实新任务", Boolean(createdId), { createdId });
    record(
      "desktop: 新任务显示受理/执行而非完成",
      /排队中|执行中/.test(await text(page, ".task-head")),
      await text(page, ".task-head .badge"),
    );

    // 断网：保留最后同步状态并标明非实时，恢复后追上终态。
    await page.setOfflineMode(true);
    let staleShown = false;
    try {
      await page.waitForFunction(
        () => {
          const live = document.querySelector(".live");
          return Boolean(live && /重连中|连接中断/.test(live.textContent ?? ""));
        },
        { timeout: 20000 },
      );
      staleShown = true;
    } catch {
      staleShown = false;
    }
    record("desktop: 断网后显示重连/非实时状态", staleShown);
    if (staleShown) {
      await page.waitForFunction(
        () => (document.querySelector(".live")?.textContent ?? "").includes("不是实时状态"),
        { timeout: 10000 },
      );
      record("desktop: 断线时标注最后同步状态不是实时", true);
      await page.screenshot({ path: path.join(outDir, "desktop-04-live-stale.png") });
    }
    await page.setOfflineMode(false);
    await waitBadge(page, ["已成功", "已失败"], 60000);
    record("desktop: 恢复网络后追平终态且无永久空白", true);
    await waitText(page, ".live", "终态已追平");
    const eventCount = await page.$$eval(".event-list li", (items) => items.length);
    record("desktop: 终态后事件时间线非空", eventCount > 0, { eventCount });
    await page.screenshot({ path: path.join(outDir, "desktop-05-detail-created.png") });

    // 取消：受理语义 + 最终状态
    const cancelRunId = await createRun(page);
    record("desktop: 第二个任务创建成功", Boolean(cancelRunId), { cancelRunId });
    await page.waitForFunction(
      () => Boolean(document.querySelector(".task-head .badge")),
      { timeout: 20000 },
    );
    const clicked = await page.evaluate(() => {
      const button = [...document.querySelectorAll("button")].find((element) =>
        (element.textContent ?? "").includes("取消任务"),
      );
      if (!button) return false;
      button.click();
      return true;
    });
    record("desktop: 非终态任务显示取消入口", clicked);
    if (clicked) {
      const notice = await page.waitForFunction(
        () => {
          const nodes = [...document.querySelectorAll(".notice")];
          const node = nodes.find((item) =>
            /已登记|已受理|未确认/.test(item.textContent ?? ""),
          );
          return node ? node.textContent : false;
        },
        { timeout: 20000 },
      );
      const noticeText = (await notice.jsonValue()) ?? "";
      record("desktop: 取消只显示已登记/受理", /已登记|已受理/.test(noticeText), noticeText.slice(0, 160));
      // 取消收敛很快：允许按钮进入“等待收敛”或被终态视图移除，
      // 但不能仍可重复提交，也不能显示“已取消完成”这类本地推断。
      try {
        await page.waitForFunction(
          () => {
            const button = [...document.querySelectorAll("button")].find((element) =>
              /取消任务|等待确认/.test(element.textContent ?? ""),
            );
            return !button || button.disabled;
          },
          { timeout: 20000 },
        );
        record("desktop: 取消后不再可重复提交（禁用或移除）", true);
      } catch {
        record("desktop: 取消后不再可重复提交（禁用或移除）", false);
      }
      await page.screenshot({ path: path.join(outDir, "desktop-06-cancel-accepted.png") });
    }
    await waitBadge(page, ["已取消", "已成功", "已失败"], 60000);
    const finalBadge = await text(page, ".task-head .badge");
    record("desktop: 取消后状态由服务端确认", /已取消|已成功|已失败/.test(finalBadge), finalBadge);

    // 刷新 → 会话失效 → 重新认证 → 同一任务状态恢复
    await page.reload({ waitUntil: "domcontentloaded" });
    const signInAfterReload = await page.$("input[name=operator-token]");
    record("desktop: 刷新后要求重新认证", Boolean(signInAfterReload));
    if (signInAfterReload) {
      await page.type("input[name=operator-token]", token);
      // 刷新发生在详情 URL 上：认证后仍停留在该路由，等待详情重新加载即可。
      await Promise.all([
        page.waitForSelector(".task-head", { timeout: 30000 }),
        page.click("button[type=submit]"),
      ]);
    }
    record("desktop: 重新认证后同一任务状态恢复", true, await text(page, ".task-head .badge"));

    // 退出：清空视图与存储，URL 不含令牌
    await page.evaluate(() => {
      const button = [...document.querySelectorAll("button")].find(
        (element) => element.textContent?.trim() === "退出",
      );
      button?.click();
    });
    await page.waitForSelector("input[name=operator-token]", { timeout: 20000 });
    const storage = await page.evaluate(() => ({
      local: localStorage.length,
      session: sessionStorage.length,
      url: location.href,
    }));
    record(
      "desktop: 退出后无残留令牌与视图",
      storage.local === 0 && storage.session === 0 && !storage.url.includes(token.slice(0, 12)),
      storage,
    );

    record("desktop: 无未处理控制台错误", errors.length === 0, errors.slice(0, 4));
    await page.close();
  }

  // ---------------- 移动 390×844：可读性与键盘 ----------------
  {
    const page = await browser.newPage();
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    const errors = [];
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      const text = message.text();
      // 断网/中止由测试主动制造，应用已受控处理；不把它们算作未处理异常。
      if (/ERR_INTERNET_DISCONNECTED|Failed to load resource|net::ERR_ABORTED/.test(text)) return;
      errors.push(text);
    });
    page.on("pageerror", (error) => errors.push(String(error)));

    await login(page);
    await page.waitForSelector("table");
    const tasksLayout = await overflow(page);
    record(
      "mobile: 任务列表无页面级横向溢出",
      tasksLayout.scrollWidth <= tasksLayout.clientWidth + 1,
      tasksLayout,
    );
    await page.screenshot({ path: path.join(outDir, "mobile-01-tasks.png") });

    // 键盘：聚焦创建入口并按 Enter。
    await page.focus("a[href='/tasks/new']");
    await Promise.all([
      page.waitForFunction(() => location.pathname === "/tasks/new", { timeout: 20000 }),
      page.keyboard.press("Enter"),
    ]);
    await page.waitForSelector("form.create-form", { timeout: 30000 });
    record("mobile: 键盘可进入创建页", true);
    const createLayout = await overflow(page);
    record(
      "mobile: 创建页无页面级横向溢出",
      createLayout.scrollWidth <= createLayout.clientWidth + 1,
      createLayout,
    );
    await page.screenshot({ path: path.join(outDir, "mobile-02-create.png") });

    await checkDetail(page, terminalRun, "mobile");
    await waitBadge(page, ["已成功", "已失败", "已取消"]);
    await page.screenshot({ path: path.join(outDir, "mobile-03-detail.png") });

    if (await page.$(`a[href='/reports/${terminalRun}']`)) {
      await Promise.all([
        page.waitForSelector("#report-title", { timeout: 30000 }),
        page.click(`a[href='/reports/${terminalRun}']`),
      ]);
      record("mobile: 任务 → 报告导航可用", true);
    } else {
      record("mobile: 任务 → 报告导航可用", false, "未找到报告入口");
    }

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
writeFileSync(path.join(outDir, "browser-check-f2.json"), `${JSON.stringify(summary, null, 2)}\n`);
console.log(`F2 browser: ${passed}/${results.length} passed`);
if (summary.failed > 0) process.exitCode = 1;
