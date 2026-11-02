// Backend stopped: the task page must show a service error, never "无可见记录".
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";

const [manifestPath, outDir, origin = "http://127.0.0.1:3000"] = process.argv.slice(2);
const token = JSON.parse(readFileSync(manifestPath, "utf-8")).principals["fe-owner"].token;
const browser = await puppeteer.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
await page.goto(`${origin}/tasks`, { waitUntil: "networkidle0" });
await page.type("input[name=operator-token]", token);
await page.click("button[type=submit]");
await page.waitForSelector("[data-state]:not([data-state=loading])", { timeout: 20000 });
const states = await page.$$eval("[data-state]", (els) => els.map((e) => e.getAttribute("data-state")));
const retry = await page.$$eval("button", (els) => els.some((e) => e.textContent === "重试"));
await page.screenshot({ path: path.join(outDir, "desktop-1440x900-06-backend-down.png") });
const ok = (states.includes("unavailable") || states.includes("disconnected")) && !states.includes("empty") && retry;
const result = { name: "backend stopped -> 服务不可用/连接中断 with retry, not empty", ok, states, retry };
writeFileSync(path.join(outDir, "browser-check-backend-down.json"), JSON.stringify({ browser: await browser.version(), result }, null, 2));
console.log(`${ok ? "PASS" : "FAIL"} ${result.name} states=${states.join(",")} retry=${retry}`);
await browser.close();
process.exit(ok ? 0 : 1);
