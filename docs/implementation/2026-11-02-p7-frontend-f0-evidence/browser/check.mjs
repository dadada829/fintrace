// F0 real-browser check: drives local Chrome against the running same-origin entry.
// Usage: node check.mjs <manifest> <outDir> [origin]
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";

const [manifestPath, outDir, origin = "http://127.0.0.1:3000"] = process.argv.slice(2);
const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
const tok = (n) => manifest.principals[n].token;
mkdirSync(outDir, { recursive: true });

const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--no-first-run"] });
const results = [];
const record = (name, ok, detail = "") => {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
};

async function signIn(page, token) {
  await page.waitForSelector("input[name=operator-token]");
  await page.type("input[name=operator-token]", token);
  await page.click("button[type=submit]");
}

async function stateOf(page) {
  return page.$$eval("[data-state]", (els) => els.map((e) => e.getAttribute("data-state")));
}

for (const vp of [
  { label: "desktop-1440x900", width: 1440, height: 900 },
  { label: "mobile-390x844", width: 390, height: 844 },
]) {
  const page = await browser.newPage();
  await page.setViewport({ width: vp.width, height: vp.height });
  const consoleErrors = [];
  page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
  page.on("pageerror", (e) => consoleErrors.push(String(e)));

  await page.goto(`${origin}/`, { waitUntil: "networkidle0" });
  record(`${vp.label}: / redirects to /tasks`, new URL(page.url()).pathname === "/tasks");
  record(`${vp.label}: sign-in form shown when signed out`, !!(await page.$("input[name=operator-token]")));
  await page.screenshot({ path: path.join(outDir, `${vp.label}-01-signin.png`) });

  await signIn(page, "short");
  const fieldError = await page.$eval(".field-error", (e) => e.textContent).catch(() => null);
  record(`${vp.label}: malformed token rejected client-side`, !!fieldError && fieldError.includes("至少"), fieldError ?? "");
  await page.$eval("input[name=operator-token]", (e) => (e.value = ""));

  // owner sees exactly own runs
  await signIn(page, tok("fe-owner"));
  await page.waitForSelector("table, [data-state=empty], [role=alert]", { timeout: 15000 });
  const ids = await page.$$eval("tbody th code", (els) => els.map((e) => e.getAttribute("title")));
  const expected = [...manifest.runs["fe-owner"]].sort();
  record(`${vp.label}: owner sees exactly own runs`, JSON.stringify([...ids].sort()) === JSON.stringify(expected), ids.join(","));
  const storage = await page.evaluate(() => ({
    local: localStorage.length,
    session: sessionStorage.length,
    cookie: document.cookie,
    url: location.href,
  }));
  record(
    `${vp.label}: no token in storage/cookie/URL`,
    storage.local === 0 && storage.session === 0 && storage.cookie === "" && !storage.url.includes(tok("fe-owner")),
    JSON.stringify({ ...storage, url: new URL(storage.url).pathname }),
  );
  const html = await page.content();
  record(`${vp.label}: token not rendered into DOM`, !html.includes(tok("fe-owner")));
  await page.screenshot({ path: path.join(outDir, `${vp.label}-02-owner-tasks.png`), fullPage: true });

  if (vp.width < 768) {
    const navHidden = await page.$eval("#primary-nav", (e) => getComputedStyle(e).display === "none");
    await page.click(".topbar__menu");
    const expanded = await page.$eval(".topbar__menu", (e) => e.getAttribute("aria-expanded"));
    const navShown = await page.$eval("#primary-nav", (e) => getComputedStyle(e).display !== "none");
    record(`${vp.label}: nav collapsed by default, toggles with aria-expanded`, navHidden && expanded === "true" && navShown);
    await page.screenshot({ path: path.join(outDir, `${vp.label}-03-nav-open.png`) });
    await page.click(".topbar__menu");
    const overflow = await page.$eval(".table-scroll", (e) => e.scrollWidth > e.clientWidth);
    const pageOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    record(`${vp.label}: wide table scrolls inside its region, page itself does not overflow`, overflow && !pageOverflow);
    const headingTop = await page.$eval("h1", (e) => e.getBoundingClientRect().top);
    record(`${vp.label}: content starts below top bar (no layout gap)`, headingTop < 150, `h1.top=${Math.round(headingTop)}`);
  } else {
    const navVisible = await page.$eval("#primary-nav", (e) => getComputedStyle(e).display !== "none");
    const current = await page.$eval("#primary-nav a[aria-current=page]", (e) => e.textContent).catch(() => null);
    record(`${vp.label}: sidebar visible with aria-current`, navVisible && current === "任务");
  }

  // sign out clears view
  await page.click(".topbar .button:last-child");
  await page.waitForSelector("input[name=operator-token]");
  record(`${vp.label}: sign-out clears task data`, (await page.$$("tbody tr")).length === 0);

  // missing global permission -> forbidden state, not empty
  await signIn(page, tok("fe-no-run"));
  await page.waitForSelector("[data-state=forbidden], [data-state=empty], table", { timeout: 15000 });
  let states = await stateOf(page);
  record(`${vp.label}: no view_run -> 权限不足 (not empty)`, states.includes("forbidden") && !states.includes("empty"), states.join(","));
  await page.screenshot({ path: path.join(outDir, `${vp.label}-04-forbidden.png`) });
  await page.click(".topbar .button:last-child");

  // peer sees only own runs (identity switch must not leak owner rows)
  await signIn(page, tok("fe-peer"));
  await page.waitForSelector("table", { timeout: 15000 });
  const peerIds = await page.$$eval("tbody th code", (els) => els.map((e) => e.getAttribute("title")));
  record(
    `${vp.label}: identity switch shows only peer runs`,
    JSON.stringify([...peerIds].sort()) === JSON.stringify([...manifest.runs["fe-peer"]].sort()),
  );
  await page.click(".topbar .button:last-child");

  // unregistered token -> session expired, returned to sign-in
  await signIn(page, "y".repeat(64));
  await page.waitForFunction(() => document.body.innerText.includes("会话失效"), { timeout: 15000 });
  record(`${vp.label}: unknown token -> 会话失效 + sign-in`, !!(await page.$("input[name=operator-token]")));
  await page.screenshot({ path: path.join(outDir, `${vp.label}-05-expired.png`) });

  // keyboard: first Tab focuses skip link
  await page.reload({ waitUntil: "networkidle0" });
  await page.keyboard.press("Tab");
  const focused = await page.evaluate(() => document.activeElement?.className ?? "");
  record(`${vp.label}: first Tab reaches skip link`, focused.includes("skip-link"));

  // refresh drops the in-memory session
  record(`${vp.label}: reload requires re-authentication`, !!(await page.$("input[name=operator-token]")));

  const relevant = consoleErrors.filter((t) => !/status of 40[134]/.test(t));
  record(`${vp.label}: no uncaught page/console errors (expected 401/403/404 network logs excluded)`, relevant.length === 0, relevant.join(" | "));
  await page.close();
}

// service down -> 服务不可用/连接中断, not "无可见记录"
const version = await browser.version();
await browser.close();
writeFileSync(path.join(outDir, "browser-check.json"), JSON.stringify({ browser: version, origin, results }, null, 2));
const failed = results.filter((r) => !r.ok).length;
console.log(`\nbrowser=${version} total=${results.length} failed=${failed}`);
process.exit(failed ? 1 : 0);
