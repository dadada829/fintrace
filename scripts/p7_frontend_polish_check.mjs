/** 真实 P7 页面回归：仅规则、零模型额度；不代表 B3 费用报告发布验收。 */
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { base, chrome, chromium, setup, checkLayout } from "./p7_f4_browser_support.mjs";

const [manifestPath, outDir, mode = "verify"] = process.argv.slice(2);
if (!["create", "verify"].includes(mode)) throw new Error("mode 必须为 create 或 verify");
const { manifest, api, login, save } = setup(manifestPath, outDir);
const receiptPath = path.join(outDir, "created-run.json");
const requestPath = path.join(outDir, "create-request.json");
if (mode === "verify" && existsSync(path.join(outDir, "browser.json"))) {
  throw new Error("保留已有浏览器收据，请使用新目录并复制创建收据，避免重复创建");
}
const checks = [];
const errors = [];
let failure = null;
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
  if (!ok) throw new Error(name);
};
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
const page = await context.newPage();
page.on("pageerror", error => errors.push(error.message));

async function layout(name) {
  const size = await checkLayout(page);
  record(`${name}: 左栏保留且页面无横向溢出`,
    size.scrollWidth <= size.width && size.sidebarX === 0 && size.mainX >= size.sidebarWidth, size);
}

try {
  if (mode === "create" && !existsSync(receiptPath)) {
    if (existsSync(requestPath)) throw new Error("创建请求已发送；先用已保存幂等键核对结果，禁止重复创建");
    await login(page, "/tasks/new");
    const material = page.locator(`input[name=input][value="${manifest.named_input_sha256}"]`);
    await material.check();
    await page.locator('input[name=report-mode][value=rules]').check();
    await page.locator("#budget-replans").fill("2");
    record("规则任务的模型用量与调用额度均为零",
      await page.locator("#budget-tokens").inputValue() === "0" &&
      await page.locator("#budget-tool_calls").inputValue() === "0");
    await layout("创建页");
    await page.screenshot({ path: path.join(outDir, "desktop-create.png"), fullPage: true });
    page.on("request", request => {
      if (request.method() === "POST" && new URL(request.url()).pathname === "/api/v1/p7/runs") {
        save("create-request.json", request.postDataJSON());
      }
    });
    const responsePromise = page.waitForResponse(response =>
      response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/p7/runs");
    await page.locator('form button[type=submit]').click();
    const response = await responsePromise;
    const envelope = await response.json();
    record("创建请求由真实服务端受理", response.ok(), { status: response.status() });
    const runId = envelope.data.run_id;
    save("created-run.json", { run_id: runId, input_sha256: manifest.named_input_sha256,
      evidence_kind: "real P7 rules-only UI regression, not B3 publication", schema: manifest.schema });
    await page.waitForURL(`${base}/tasks/${runId}`);
  }
  if (!existsSync(receiptPath)) throw new Error("缺少真实创建收据，先运行 create");
  const receipt = JSON.parse(readFileSync(receiptPath, "utf8"));
  if (receipt.schema !== manifest.schema || receipt.input_sha256 !== manifest.named_input_sha256) {
    throw new Error("创建收据不属于当前隔离环境与输入");
  }
  const runId = receipt.run_id;
  let snapshot;
  for (let attempt = 0; attempt < 60; attempt++) {
    snapshot = await api(`/p7/runs/${runId}`);
    if (["succeeded", "failed", "canceled"].includes(snapshot.status)) break;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  record("真实规则任务成功且报告可读", snapshot.status === "succeeded" && snapshot.report.readable);
  const cost = await api(`/p7/runs/${runId}/cost`);
  record("用量接口确认没有模型调用与模型消耗",
    cost.zero_model_confirmed && cost.calls.length === 0 &&
    cost.budget.spent.tokens === "0" && cost.budget.spent.tool_calls === "0", {
      zero_model_confirmed: cost.zero_model_confirmed, calls: cost.calls.length,
      limits: cost.budget.limits, spent: cost.budget.spent,
    });
  if (mode === "create") {
    save("creation-checks.json", { run_id: runId, checks });
  } else {
    await login(page, "/tasks");
    await page.locator(`a[href="/tasks/${runId}"]`).waitFor();
    record("筛选与创建入口分组清晰", await page.getByRole("group", { name: "筛选任务" }).count() === 1);
    await page.getByLabel("执行状态", { exact: true }).focus();
    await page.keyboard.press("Tab");
    const focus = await page.getByLabel("任务类型", { exact: true }).evaluate(node => ({
      focused: document.activeElement === node,
      outline: getComputedStyle(node).outlineStyle,
      width: getComputedStyle(node).outlineWidth,
    }));
    record("键盘顺序与可见焦点保留", focus.focused && focus.outline === "solid" && parseFloat(focus.width) >= 2, focus);
    const contrasts = await page.evaluate(() => {
      const styles = getComputedStyle(document.documentElement);
      const token = name => styles.getPropertyValue(name).trim();
      const luminance = hex => {
        const digits = hex.replace("#", "");
        const full = digits.length === 3 ? [...digits].map(digit => digit + digit).join("") : digits;
        const channels = full.match(/.{2}/g).map(part => parseInt(part, 16) / 255)
          .map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
        return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
      };
      return [["正文", token("--text"), token("--surface")],
        ["辅助文字", token("--muted"), token("--bg")],
        ["主按钮", "#ffffff", token("--accent")],
        ["警告", token("--warn-fg"), token("--warn-bg")],
        ["成功", token("--ok-fg"), token("--ok-bg")],
        ["错误", token("--danger-fg"), token("--danger-bg")]]
        .map(([name, fg, bg]) => {
          const values = [luminance(fg), luminance(bg)].sort((a, b) => b - a);
          return { name, ratio: Math.round((values[0] + 0.05) / (values[1] + 0.05) * 100) / 100 };
        });
    });
    record("主要文字与状态配色对比度达到 4.5:1", contrasts.every(item => item.ratio >= 4.5), contrasts);
    for (const [name, width, height] of [["desktop", 1440, 900], ["laptop", 1024, 768], ["tablet", 768, 1024], ["mobile", 390, 844]]) {
      await page.setViewportSize({ width, height });
      await layout(`${name} 任务列表`);
      await page.screenshot({ path: path.join(outDir, `${name}-tasks.png`) });
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByLabel("执行状态", { exact: true }).selectOption("failed");
    await page.locator('[data-state="empty"]').waitFor();
    record("筛选无结果显示空状态", await page.locator(".task-table").count() === 0);
    await page.getByLabel("执行状态", { exact: true }).selectOption("");
    await page.locator(`a[href="/tasks/${runId}"]`).click();
    await page.locator(".task-head").waitFor();
    await layout("任务详情");
    await page.screenshot({ path: path.join(outDir, "desktop-task.png") });
    await page.getByRole("link", { name: "阅读已发布报告", exact: true }).first().click();
    await page.locator("#report-title").waitFor();
    for (const [name, width, height] of [["desktop", 1440, 900], ["laptop", 1024, 768], ["tablet", 768, 1024], ["mobile", 390, 844], ["small-phone", 320, 740]]) {
      await page.setViewportSize({ width, height });
      await page.evaluate(() => scrollTo(0, 0));
      await layout(`${name} 报告`);
      const toc = await page.locator(".report-nav").evaluate(node => ({ width: node.clientWidth, scroll: node.scrollWidth }));
      record(`${name}: 报告目录无需横向滚动`, toc.scroll <= toc.width, toc);
      await page.screenshot({ path: path.join(outDir, `${name}-report.png`) });
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    const firstClaim = page.locator(".claim").first();
    await firstClaim.getByRole("button", { name: "展开计算依据", exact: true }).click();
    const sourceLink = firstClaim.getByRole("link", { name: "查看原文", exact: true }).first();
    await sourceLink.click();
    await page.locator(".source-cell--target").waitFor();
    record("报告数值可进入真实来源并定位原格", await page.locator(".source-cell--target").count() > 0);
    await layout("桌面原文");
    await page.screenshot({ path: path.join(outDir, "desktop-source.png") });
    await page.setViewportSize({ width: 390, height: 844 });
    await layout("手机原文");
    await page.screenshot({ path: path.join(outDir, "mobile-source.png") });
    record("完整页面路径没有 JavaScript 异常", errors.length === 0, errors);
  }
} catch (error) {
  failure = error.message;
  throw error;
} finally {
  if (mode === "verify") save("browser.json", { evidence_kind: "real P7 rules-only UI regression, not B3 publication", checks, errors, failure });
  await browser.close();
}
