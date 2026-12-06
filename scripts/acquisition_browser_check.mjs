/** Isolated synthetic UI checks. No request reaches a business API or official source. */
import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { parseArgs } from "node:util";

const require = createRequire(new URL("../frontend/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const { values } = parseArgs({ options: {
  base: { type: "string", default: "http://127.0.0.1:3101" },
  out: { type: "string" },
  browser: { type: "string", default: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" },
} });
assert(values.out, "--out is required");
await mkdir(values.out, { recursive: true });
const ID = "a91c0b3d-3065-4e6e-90b5-8c852a1a57c3";
const NOW = "2026-11-09T00:00:00Z";
const candidate = (n) => ({ candidate_id: String(n), source_record_sha256: String(n).repeat(64),
  title: `示例公司（合成测试）2024 年年度报告${n ? "（修订版）" : ""}`,
  fiscal_year: 2024, disclosed_at: "2025-04-30T00:00:00Z", revision_kind: n ? "revised" : "original",
  source_id: "cninfo", attachment_id: `finalpage/2025-04-30/fixture-${n}.PDF` });
const original = () => ({ acquisition_id: ID, request_id: ID, run_id: ID, issuer_name: "示例公司（合成测试）",
  intent: { issuer: { namespace: "cn-sse", value: "600000" }, fiscal_year: 2024, as_of: NOW },
  stage: "awaiting_confirmation", reason: null, version: 3, run_status: "running", cancel_requested: false,
  created_at: NOW, processing_policy: "parse_only", access_granted: false, consumption_allowed: false,
  consumption_reason: null, confirmation: null, doc_id: null, ingest_job_id: null, binding_status: null, verification: null });
const browser = await chromium.launch({ executablePath: values.browser, headless: true });
const checks = [];
const errors = [];
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: "zh-CN" });
const page = await context.newPage();
page.on("pageerror", (e) => errors.push(e.message));
let job = original();
let posts = [];
let creates = [];
let cursorRequests = [];
let createMode = "drop";
let controlMode = "drop";
let listError = false;
let coverage = true;
let listStatus = 503;
const ok = (data) => ({ status: 200, contentType: "application/json", body: JSON.stringify({ code: "OK", message: "success", data, trace_id: "synthetic-ui" }) });
await page.route("**/api/v1/**", async (route) => {
  const request = route.request();
  const url = new URL(request.url());
  const pathname = url.pathname;
  if (pathname.endsWith("/product-documents")) return route.fulfill({ status: 401, json: { code: "SYS_1004", message: "合成未登录", data: null } });
  if (request.method() === "POST" && pathname.endsWith("/report-acquisitions")) {
    creates.push(request.postDataJSON());
    if (createMode === "drop") return route.abort("failed");
    return route.fulfill(ok(job));
  }
  if (request.method() === "POST" && /\/(confirm|resume)$/.test(pathname)) {
    posts.push({ path: pathname, body: request.postDataJSON() });
    if (controlMode === "drop") return route.abort("failed");
    if (controlMode === "conflict") {
      job = { ...job, stage: "completed", run_status: "succeeded", version: 4 };
      return route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ code: "SYS_1001", message: "合成状态冲突", data: null, trace_id: "synthetic-conflict" }) });
    }
    const body = request.postDataJSON();
    job = { ...job, stage: "ingest_wait", version: job.version + 1 };
    return route.fulfill(ok({ request_id: body.request_id, acquisition_id: ID, operation: pathname.split("/").at(-1),
      expected_version: body.expected_version, accepted_version: job.version, stage: job.stage, ingest_job_id: null }));
  }
  if (pathname.endsWith("/cancel")) {
    posts.push({ path: pathname });
    job = { ...job, cancel_requested: true };
    return route.fulfill(ok(job));
  }
  if (pathname.endsWith("/candidates")) return route.fulfill(ok({ acquisition_id: ID, version: job.version,
    discovery: { coverage_complete: coverage, candidates: job.stage === "not_found" ? [] : [candidate(0), candidate(1)] },
    eligible: job.stage === "not_found" ? [] : [candidate(0), candidate(1)],
    selection: { status: job.stage === "not_found" ? "not_found" : "awaiting_confirmation", reason: "合成发现记录" } }));
  if (pathname.endsWith("/events")) {
    const after = Number(url.searchParams.get("after"));
    cursorRequests.push(after);
    return route.fulfill(ok({ events: after === 0 ? [{ event_id: 7, event_type: "acquisition_paused", data: { synthetic: true }, created_at: NOW }] : [], next_cursor: 7 }));
  }
  if (pathname.endsWith("/report-acquisitions")) {
    if (listError) return route.fulfill({ status: listStatus, contentType: "application/json", body: JSON.stringify({ code: "INF_1001", message: "合成服务暂不可用", data: null }) });
    return route.fulfill(ok({ acquisitions: [], limit: 50 }));
  }
  if (pathname.endsWith(`/${ID}`)) return route.fulfill(ok(job));
  throw new Error(`Unexpected synthetic request: ${request.method()} ${pathname}`);
});
async function visible(text) { await page.getByText(text, { exact: true }).waitFor(); }
async function loadDetail() {
  await page.goto(`${values.base}/acquisitions/${ID}`);
  await page.getByLabel("访问令牌", { exact: true }).fill("isolated-synthetic-ui-token-0123456789");
  await page.getByRole("button", { name: "进入工作台", exact: true }).click();
  await page.getByRole("heading", { name: /示例公司.*年度报告/ }).waitFor();
}
async function noOverflow() {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, "viewport overflow");
}
try {
  await page.goto(`${values.base}/acquisitions`);
  await page.getByRole("button", { name: "获取官方年报", exact: true }).click();
  await page.getByLabel("访问令牌", { exact: true }).fill("isolated-synthetic-ui-token-0123456789");
  await page.getByRole("button", { name: "进入工作台", exact: true }).click();
  await visible("还没有获取记录");
  await page.getByLabel("股票代码", { exact: true }).fill("600000");
  await page.getByLabel("报告财年", { exact: true }).fill("2024");
  await page.getByLabel("股票代码", { exact: true }).focus();
  await page.keyboard.press("Tab");
  assert.equal(await page.getByLabel("报告财年", { exact: true }).evaluate((el) => el === document.activeElement), true);
  await page.screenshot({ path: path.join(values.out, "synthetic-create-desktop.png"), fullPage: true });
  await page.getByRole("button", { name: "获取年报", exact: true }).click();
  await visible("提交结果尚未确认。重试会沿用同一请求，不会另建获取任务。");
  assert.equal(await page.getByLabel("股票代码", { exact: true }).isDisabled(), true);
  createMode = "accept";
  await page.getByRole("button", { name: "重试同一请求", exact: true }).click();
  await page.getByRole("heading", { name: "核对年报版本", exact: true }).waitFor();
  assert.equal(await page.getByRole("link", { name: "打开候选原件" }).count(), 2);
  assert.match(await page.getByRole("link", { name: "打开候选原件" }).first().getAttribute("href"), /^https:\/\/static\.cninfo\.com\.cn\//);
  assert.equal(creates.length, 2);
  assert.deepEqual(creates[0], creates[1]);
  checks.push("creation-disconnect-retries-identical-frozen-request; keyboard-field-order");

  await page.getByRole("radio").nth(1).check();
  await page.getByLabel("选择依据", { exact: true }).fill("采用披露日期内的修订全文（合成验收）");
  await page.getByRole("button", { name: "确认版本并继续", exact: true }).click();
  await visible("操作结果尚未确认。重试会沿用原决定和原请求。");
  controlMode = "accept";
  await page.getByRole("button", { name: "重试同一操作", exact: true }).click();
  await visible("操作已受理，正在查询任务进度。");
  assert.deepEqual(posts[0], posts[1]);
  assert.equal(posts[0].body.candidate_id, "1");
  assert.equal(posts[0].body.expected_version, 3);
  checks.push("confirmation-disconnect-retries-identical-decision-and-version");

  job = original(); controlMode = "conflict"; posts = [];
  await loadDetail();
  await page.getByRole("radio").first().check();
  await page.getByLabel("选择依据", { exact: true }).fill("合成冲突验收");
  await page.getByRole("button", { name: "确认版本并继续", exact: true }).click();
  await visible("任务状态已变化");
  await page.waitForFunction(() => !document.querySelector("input[type=radio]"));
  assert.equal(await page.getByRole("button", { name: "重试同一操作" }).count(), 0);
  checks.push("confirmation-conflict-refreshes-authoritative-terminal-state");

  job = { ...original(), stage: "paused", reason: "ingest_failed", ingest_job_id: ID, binding_status: "bytes_verified" };
  posts = []; controlMode = "drop";
  await loadDetail();
  await page.getByRole("button", { name: "重新解析原件", exact: true }).click();
  await visible("操作结果尚未确认。重试会沿用原决定和原请求。");
  controlMode = "accept";
  await page.getByRole("button", { name: "重试同一操作", exact: true }).click();
  await visible("操作已受理，正在查询任务进度。");
  assert.deepEqual(posts[0], posts[1]);
  assert.equal(posts[0].body.retry_ingest, true);
  checks.push("parse-retry-is-explicit-and-preserves-request-on-disconnect");

  for (const run_status of ["succeeded", "failed", "canceled"]) {
    job = { ...original(), stage: "paused", run_status };
    await loadDetail();
    assert.equal(await page.getByRole("button", { name: "继续获取", exact: true }).count(), 0);
    assert.equal(await page.getByText("取消获取", { exact: true }).count(), 0);
  }
  checks.push("all-three-terminal-states-offer-no-resume-or-cancel");

  job = original(); coverage = false;
  await loadDetail();
  await visible("当前证据还不足以继续，不能直接确认放行。");
  assert.equal(await page.getByRole("radio").count(), 0);
  coverage = true;
  checks.push("incomplete-coverage-remains-unconfirmable");

  job = { ...original(), stage: "not_found", run_status: "failed", reason: "no_qualified_annual_report" };
  await loadDetail();
  await page.getByRole("heading", { name: "未找到合格年报" }).waitFor();
  assert.equal(await page.getByRole("radio").count(), 0);
  checks.push("no-qualified-candidate-shows-specific-state");

  job = original(); posts = [];
  await loadDetail();
  assert.equal(posts.length, 0);
  await page.getByText("取消获取", { exact: true }).click();
  assert.equal(posts.length, 0);
  await page.getByRole("button", { name: "确认取消获取", exact: true }).click();
  await visible("正在取消");
  assert.equal(posts.length, 1);
  checks.push("cancel-requires-explicit-second-action");

  job = { ...original(), stage: "completed", run_status: "succeeded", access_granted: true,
    consumption_allowed: false, doc_id: ID, binding_status: "content_verified" };
  await loadDetail();
  await visible("原件已保留，来源暂不可用");
  await page.getByText("处理记录", { exact: true }).click();
  await page.getByRole("button", { name: "读取处理记录", exact: true }).click();
  await page.getByRole("button", { name: "读取后续记录", exact: true }).click();
  await page.waitForTimeout(100);
  assert.deepEqual(cursorRequests, [0, 7]);
  assert.equal(await page.locator(".acquisition-event-list > li").count(), 1);
  checks.push("source-disabled-history-and-cursor-based-event-reading");
  for (const width of [1440, 768, 390, 360]) {
    await page.setViewportSize({ width, height: 1000 });
    await noOverflow();
    await page.screenshot({ path: path.join(values.out, `synthetic-completed-${width}.png`), fullPage: true });
  }
  job = original(); await loadDetail();
  await noOverflow();
  await page.screenshot({ path: path.join(values.out, "synthetic-confirm-mobile.png"), fullPage: true });
  checks.push("four-viewports-and-mobile-confirmation-have-no-horizontal-overflow");

  listError = true;
  await page.getByRole("link", { name: "返回财报与获取", exact: true }).click();
  await visible("合成服务暂不可用");
  assert.equal(await page.getByText("还没有获取记录", { exact: true }).count(), 0);
  await noOverflow();
  await page.screenshot({ path: path.join(values.out, "synthetic-list-error-mobile.png"), fullPage: true });
  checks.push("list-failure-is-visible-and-never-rendered-as-empty");
  listStatus = 403;
  await page.getByRole("button", { name: "刷新列表" }).click();
  await visible("当前身份未开通此操作");
  listStatus = 401;
  await page.getByRole("button", { name: "刷新列表" }).click();
  await page.getByText(/会话失效/).waitFor();
  checks.push("forbidden-and-expired-identity-are-distinct");
  assert.deepEqual(errors, []);
  await writeFile(path.join(values.out, "synthetic-result.json"), JSON.stringify({ passed: true,
    scope: "isolated synthetic browser scenarios; no official requests; not independent G1/G2",
    checks, page_errors: errors }, null, 2) + "\n");
  console.log(JSON.stringify({ passed: true, scenarios: checks.length, page_errors: errors.length }));
} finally {
  await context.close();
  await browser.close();
}
