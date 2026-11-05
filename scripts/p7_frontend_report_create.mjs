/**
 * 从 P7 前端创建页发起真实尽调任务，并等待报告发布。
 *
 * 输入选择 Apple Inc. 的已登记输入；预算明确填 30000 tokens / 1 工具调用 /
 * 2 重规划，触发后端真实模型成文路径。输出 run id 供报告阅读验收使用。
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir] = process.argv.slice(2);
if (!manifestPath || !outDir) {
  throw new Error("用法: node p7_frontend_report_create.mjs <manifest> <out-dir>");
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

async function clearAndType(page, selector, value) {
  await page.click(selector);
  await page.keyboard.down("Control");
  await page.keyboard.press("KeyA");
  await page.keyboard.up("Control");
  await page.type(selector, value);
}

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  await login(page);
  await Promise.all([
    page.waitForFunction(() => location.pathname === "/tasks/new", { timeout: 30000 }),
    page.click("a[href='/tasks/new']"),
  ]);
  await page.waitForSelector(".input-option", { timeout: 30000 });
  // 显式选择模型成文，避免创建页默认模式变化后静默退回规则检查。
  await page.click("input[name=report-mode][value=model]");

  const selected = await page.evaluate(() => {
    const labels = [...document.querySelectorAll(".input-option")];
    const target = labels.find((label) => label.innerText.includes("Apple Inc."));
    if (!target) return null;
    const radio = target.querySelector("input[type=radio]");
    if (!radio) return null;
    radio.click();
    return target.innerText.replace(/\s+/g, " ").trim();
  });
  record("前端创建页可选择真实 Apple Inc. 登记输入", Boolean(selected), selected);

  await clearAndType(page, "#budget-tokens", "30000");
  await clearAndType(page, "#budget-tool_calls", "1");
  await clearAndType(page, "#budget-replans", "2");
  await page.screenshot({
    path: path.join(outDir, "desktop-1440x900-00-create-filled.png"),
    fullPage: false,
  });

  await Promise.all([
    page.waitForFunction(() => /^\/tasks\/[0-9a-f-]{36}$/.test(location.pathname), {
      timeout: 60000,
    }),
    page.click("button[type=submit]"),
  ]);
  const runId = await page.evaluate(() => location.pathname.split("/").pop());
  if (!runId) throw new Error("创建后 URL 缺少 run id");
  record("前端提交后由服务端受理并进入任务详情", true, { runId });

  let status = "pending";
  for (let index = 0; index < 80; index += 1) {
    const response = await fetch(`${base}/api/v1/runs/${runId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error(`读取 run 失败: ${response.status}`);
    const snapshot = (await response.json()).data;
    status = snapshot.status;
    if (["succeeded", "failed", "canceled"].includes(status)) break;
    await new Promise((resolve) => setTimeout(resolve, 3000));
  }
  record("任务经真实分析与成文后发布报告", status === "succeeded", { runId, status });
  await page.evaluate(() => {
    const links = [...document.querySelectorAll("a[href='/tasks']")].filter((element) => {
      const rect = element.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    });
    (links.at(-1) ?? document.querySelector("a[href='/tasks']"))?.click();
  });
  await page.waitForFunction(() => location.pathname === "/tasks", { timeout: 30000 });
  await page.waitForSelector(`a[href='/tasks/${runId}']`, { timeout: 30000 });
  await Promise.all([
    page.waitForSelector(".task-head", { timeout: 30000 }),
    page.click(`a[href='/tasks/${runId}']`),
  ]);
  await page.screenshot({
    path: path.join(outDir, "desktop-1440x900-00-created-task.png"),
    fullPage: false,
  });
  writeFileSync(path.join(outDir, "created-run.json"), JSON.stringify({ run_id: runId, status }, null, 2));
  if (status !== "succeeded") process.exitCode = 1;
} finally {
  await browser.close();
}

const failed = results.filter((item) => !item.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
if (failed.length > 0) process.exitCode = 1;
