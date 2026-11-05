/**
 * F2 恢复交互验收：真实挂起 run（旧引擎进程推进产生）+ 真实 resume 命令。
 *
 * 前置：后端以常规模式运行；run 处于 suspended/engine_version_unavailable，
 * 快照 allowed_operations 含 resume（见 scripts/p7_f2_suspend_fixture.py）。
 *
 * 运行：P7_PUPPETEER_MODULE=... node scripts/p7_f2_resume_check.mjs <manifest> <run-id> <out-dir>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const puppeteer = (
  await import(process.env.P7_PUPPETEER_MODULE ?? "puppeteer-core")
).default;

const [manifestPath, runId, outDir] = process.argv.slice(2);
if (!manifestPath || !runId || !outDir) {
  throw new Error("用法: node p7_f2_resume_check.mjs <manifest> <run-id> <out-dir>");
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

const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const version = await browser.version();
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  const errors = [];
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const text = message.text();
    if (/Failed to load resource|net::ERR_ABORTED/.test(text)) return;
    errors.push(text);
  });
  page.on("pageerror", (error) => errors.push(String(error)));

  await page.goto(`${base}/tasks`, { waitUntil: "networkidle0" });
  await page.type("input[name=operator-token]", token);
  await Promise.all([
    page.waitForSelector("table", { timeout: 30000 }),
    page.click("button[type=submit]"),
  ]);
  const link = `a[href='/tasks/${runId}']`;
  await page.waitForSelector(link, { timeout: 30000 });
  await Promise.all([
    page.waitForSelector(".task-head", { timeout: 30000 }),
    page.click(link),
  ]);
  await page.waitForSelector("#workflow-title", { timeout: 30000 });

  const headText = await page.$eval(".task-head", (element) =>
    element.innerText.replace(/\s+/g, " ").trim(),
  );
  record("挂起 run 显示服务端阶段", headText.includes("已挂起"), headText);
  await page.evaluate(() => {
    for (const details of document.querySelectorAll("details.task-disclosure")) {
      if ((details.querySelector("summary")?.textContent ?? "").includes("执行详情")) {
        details.open = true;
      }
    }
  });
  await page.waitForFunction(
    () => (document.querySelector(".detail-grid")?.textContent ?? "").includes("当前阻塞原因"),
    { timeout: 15000 },
  );
  const notice = await page.$eval(".detail-grid", (element) =>
    element.innerText.replace(/\s+/g, " ").trim(),
  );
  record("挂起原因来自服务端", notice.includes("引擎版本不可用"), notice.slice(0, 160));

  const buttons = await page.$$eval(".panel button", (items) =>
    items.map((item) => ({ text: item.textContent?.trim(), disabled: item.disabled })),
  );
  record(
    "服务端许可出现恢复按钮",
    buttons.some((item) => item.text === "恢复任务" && !item.disabled),
    buttons,
  );
  await page.screenshot({ path: path.join(outDir, "desktop-01-suspended.png") });

  await Promise.all([
    page.waitForFunction(
      () =>
        [...document.querySelectorAll(".notice")].some((element) =>
          (element.textContent ?? "").includes("恢复请求已受理"),
        ),
      { timeout: 30000 },
    ),
    page.evaluate(() => {
      const button = [...document.querySelectorAll("button")].find(
        (element) => element.textContent?.trim() === "恢复任务",
      );
      button?.click();
    }),
  ]);
  const accepted = await page.evaluate(() => {
    const node = [...document.querySelectorAll(".notice")].find((element) =>
      (element.textContent ?? "").includes("恢复请求已受理"),
    );
    return node?.textContent?.replace(/\s+/g, " ").trim() ?? "";
  });
  record(
    "恢复只显示已受理，不宣称成功",
    accepted.includes("已受理") && accepted.includes("不表示恢复成功"),
    accepted.slice(0, 160),
  );
  record("受理信息包含服务端版本推进", accepted.includes("v1") && accepted.includes("v2"), accepted);
  await page.screenshot({ path: path.join(outDir, "desktop-02-resume-accepted.png") });

  await page.waitForFunction(
    () => {
      const badge = document.querySelector(".task-head .badge");
      return badge ? /已成功|已失败|已取消/.test(badge.textContent ?? "") : false;
    },
    { timeout: 90000 },
  );
  const finalBadge = await page.$eval(".task-head .badge", (element) =>
    element.textContent?.trim(),
  );
  record("恢复后由权威状态收敛到终态", finalBadge === "已成功", finalBadge);
  await page.waitForFunction(
    () => (document.querySelector(".live")?.textContent ?? "").includes("终态已追平"),
    { timeout: 30000 },
  );
  record("恢复后实时订阅追平终态", true);

  const timeline = await page.$$eval(".event-list li", (items) =>
    items.map((item) => item.textContent?.replace(/\s+/g, " ").trim() ?? ""),
  );
  record("事件包含恢复受理", timeline.some((line) => line.includes("已受理恢复")), {
    count: timeline.length,
  });
  record("事件包含任务成功", timeline.some((line) => line.includes("任务成功")), {
    count: timeline.length,
  });
  await page.screenshot({ path: path.join(outDir, "desktop-03-resumed-terminal.png") });

  record("无未处理控制台错误", errors.length === 0, errors.slice(0, 4));
} finally {
  await browser.close();
}

const passed = results.filter((item) => item.ok).length;
const summary = {
  browser: version,
  origin: base,
  run_id: runId,
  generated_at: new Date().toISOString(),
  passed,
  failed: results.length - passed,
  total: results.length,
  results,
};
writeFileSync(path.join(outDir, "browser-check-resume.json"), `${JSON.stringify(summary, null, 2)}\n`);
console.log(`F2 resume: ${passed}/${results.length} passed`);
if (summary.failed > 0) process.exitCode = 1;
