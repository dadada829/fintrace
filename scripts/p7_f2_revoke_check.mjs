/**
 * F2 服务端撤权信号验收（真实权限变更 + 真实 SSE）。
 *
 * 与 `p7_f2_suspend_fixture.py revoke/restore` 通过文件握手：本脚本先在真实运行中的
 * 任务详情建立 SSE，随后写 ready 文件并等待 done 文件；外部完成撤权后，页面必须在
 * 下一次服务端重验时收到 `authorization_changed`、清除内容并停止订阅。
 *
 * 运行：
 *   node scripts/p7_f2_revoke_check.mjs <manifest> <out-dir> <ready-file> <done-file>
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, outDir, readyFile, doneFile] = process.argv.slice(2);
if (!manifestPath || !outDir || !readyFile || !doneFile) {
  throw new Error("用法: p7_f2_revoke_check.mjs <manifest> <out-dir> <ready> <done>");
}
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const token = manifest.principals["fe-owner"]?.token;
if (!token) throw new Error("manifest 缺少 fe-owner 令牌");
const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3000";
mkdirSync(outDir, { recursive: true });

const results = [];
function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${JSON.stringify(detail)}` : ""}`);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const version = await browser.version();
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await page.type("input[name=operator-token]", token);
  await Promise.all([
    page.waitForSelector("table", { timeout: 30000 }),
    page.click("button[type=submit]"),
  ]);
  await Promise.all([
    page.waitForSelector("form.create-form", { timeout: 30000 }),
    page.click("a[href='/tasks/new']"),
  ]);
  await page.click("input[name=report-mode][value=rules]");
  await page.focus("#budget-replans");
  await page.keyboard.down("Control");
  await page.keyboard.press("KeyA");
  await page.keyboard.up("Control");
  await page.type("#budget-replans", "2");
  await Promise.all([
    page.waitForFunction(
      () => location.pathname.startsWith("/tasks/") && location.pathname !== "/tasks/new",
      { timeout: 30000 },
    ),
    page.click("form.create-form button[type=submit]"),
  ]);
  await page.waitForSelector(".task-head", { timeout: 30000 });
  const runId = await page.evaluate(() => location.pathname.split("/").pop());

  await page.waitForFunction(
    () => (document.querySelector(".live")?.textContent ?? "").includes("实时已连接"),
    { timeout: 30000 },
  );
  const eventsBefore = await page.$$eval(".event-list li", (items) => items.length);
  record("实时连接建立后才执行撤权", eventsBefore > 0, { eventsBefore, runId });

  writeFileSync(
    readyFile,
    `${JSON.stringify({ run_id: runId, events: eventsBefore, ready_at: new Date().toISOString() })}\n`,
  );
  const deadline = Date.now() + 30000;
  while (!existsSync(doneFile) && Date.now() < deadline) await sleep(200);
  record("外部已完成真实权限撤销", existsSync(doneFile));

  await page.waitForFunction(
    () => (document.body.innerText ?? "").includes("已清除"),
    { timeout: 30000 },
  );
  const cleared = await page.evaluate(() => ({
    text: document.body.innerText.replace(/\s+/g, " ").slice(0, 260),
    events: document.querySelectorAll(".event-list li").length,
    heading: document.querySelector(".task-head") ? true : false,
  }));
  record("撤权后停止订阅并清除任务内容", cleared.events === 0 && !cleared.heading, cleared);
  record(
    "撤权后明确提示权限已撤销",
    cleared.text.includes("已撤销") && cleared.text.includes("已清除"),
    cleared.text,
  );
  await page.screenshot({ path: path.join(outDir, "desktop-01-revoked.png") });
  record("撤权过程中无未处理页面异常", errors.length === 0, errors.slice(0, 3));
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
writeFileSync(path.join(outDir, "browser-check-revoke.json"), `${JSON.stringify(summary, null, 2)}\n`);
console.log(`F2 revoke: ${passed}/${results.length} passed`);
if (summary.failed > 0) process.exitCode = 1;
