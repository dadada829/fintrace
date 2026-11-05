/** F4 隔离环境浏览器工具；凭据只留内存，不写证据。 */
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(path.join(root, "frontend/package.json"));
export const { chromium } = require("playwright-core");
export const base = process.env.P7_WEB_ORIGIN ?? "http://127.0.0.1:3011";
export const chrome = process.env.P7_CHROME_PATH ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";

export function setup(manifestPath, outDir) {
  if (!manifestPath || !outDir) throw new Error("需要 <dev-manifest> <out-dir>");
  const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
  if (!/^p7_fe_dev_[a-f0-9]{32}$/.test(manifest.schema)) throw new Error("仅允许隔离开发 schema");
  mkdirSync(outDir, { recursive: true });
  const token = manifest.principals["fe-owner"].token;
  return {
    manifest,
    save: (name, value) => writeFileSync(path.join(outDir, name), JSON.stringify(value, null, 2) + "\n"),
    async api(route) {
      const response = await fetch(base + "/api/v1" + route, { headers: { Authorization: `Bearer ${token}` } });
      if (!response.ok) throw new Error(`${route}: HTTP ${response.status}`);
      return (await response.json()).data;
    },
    async login(page, route = "/tasks") {
      await page.goto(base + route);
      await page.getByLabel("访问令牌", { exact: true }).fill(token);
      await page.getByRole("button", { name: "进入工作台", exact: true }).click();
      await page.locator("#primary-nav a").first().waitFor();
    },
  };
}

export async function navTasks(page) {
  await page.locator("#primary-nav").getByRole("link", { name: "任务", exact: true }).click();
  await page.locator(".task-table tbody tr").first().waitFor();
}

export async function checkLayout(page) {
  return page.evaluate(() => {
    const side = document.querySelector(".sidebar").getBoundingClientRect();
    const main = document.querySelector("main").getBoundingClientRect();
    return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth, sidebarWidth: side.width, mainX: main.x, sidebarX: side.x };
  });
}
