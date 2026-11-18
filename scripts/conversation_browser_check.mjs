import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { join } from "node:path";
import { parseArgs } from "node:util";

const { values } = parseArgs({ options: {
  output: { type: "string" },
  browser: { type: "string", default: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" },
} });
assert(values.output, "Pass --output with an evidence directory.");
await mkdir(values.output, { recursive: true });
const require = createRequire(new URL("../frontend/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const asset = path => readFile(new URL("../backend/app/api/static/" + path, import.meta.url), "utf8");
const html = (await asset("upload.html"))
  .replace("__API_PREFIX__", '"/api/v1"')
  .replace("__CONVERSATIONS_ENABLED__", "true")
  .replace("__CONVERSATION_SCRIPT__", await asset("conversations.js"));
const nextId = () => `00000000-0000-4000-8000-${String(++counter).padStart(12, "0")}`;
let counter = 0;
const doc1 = { doc_id: nextId(), filename: "京东方 · 2024 年年报.pdf" };
const doc2 = { doc_id: nextId(), filename: "第二份财报.pdf" };
let visible = [doc1, doc2];
const sessions = new Map();
const keys = [];
let rejectNext = false;
let lostReply = false;
let user = "first";
const origin = "https://conversations.test";
const checks = [];

function sessionView(s) {
  return {
    ...s,
    selected_doc_ids: s.selected_doc_ids.filter(id => visible.some(doc => doc.doc_id === id)),
    scope_valid: s.selected_doc_ids.every(id => visible.some(doc => doc.doc_id === id)),
  };
}

const browser = await chromium.launch({ executablePath: values.browser, headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 920 }, locale: "zh-CN" });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route(origin + "/**", async route => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    const body = request.postDataJSON();
    if (pathname === "/upload") return route.fulfill({ contentType: "text/html", body: html });
    const respond = (data, status = 200) => route.fulfill({ status, json: { data, message: status >= 400 ? "请求冲突" : "ok" } });
    if (pathname.endsWith("/product-documents")) return respond({ documents: visible });
    if (pathname.endsWith("/product-session")) {
      user = body.token;
      return respond({ principal: user });
    }
    if (pathname.endsWith("/conversations")) {
      if (method === "GET") return respond({
        items: [...sessions.values()].filter(s => s.owner === user).map(sessionView), next_cursor: null,
      });
      const s = {
        owner: user, session_id: nextId(), ...body,
        context_version: 0, scope_revision: 0, last_turn_seq: 0, active_turn_id: null, turns: [],
      };
      sessions.set(s.session_id, s);
      return respond(sessionView(s), 201);
    }
    const [, id, sub] = pathname.match(/conversations\/([^/]+)(?:\/(turns))?$/) || [];
    const session = sessions.get(id);
    if (!session || session.owner !== user) return respond(null, 404);
    if (!sub && method === "GET") return respond(sessionView(session));
    if (!sub && method === "DELETE") {
      sessions.delete(id);
      return route.fulfill({ status: 204 });
    }
    if (!sub && method === "PATCH") {
      if (session.context_version !== body.expected_context_version) return respond(null, 409);
      session.title = body.title;
      if (String(session.selected_doc_ids) !== String(body.selected_doc_ids)) {
        session.selected_doc_ids = body.selected_doc_ids;
        session.context_version++;
        session.scope_revision++;
      }
      return respond(sessionView(session));
    }
    if (method === "GET") return respond({
      items: session.turns.map(turn => ({
        ...turn, context_version: session.context_version, clarification_turn_id:
          turn.clarification && turn.seq === session.last_turn_seq ? turn.turn_id : null,
        ...(sessionView(session).scope_valid ? {} : { answer: null, clarification: null, content_hidden: true }),
      })),
      next_cursor: null, context_version: session.context_version,
      active_turn_id: session.active_turn_id, scope_valid: sessionView(session).scope_valid,
    });
    keys.push(body.client_request_id);
    const saved = session.turns.find(turn => turn.requestId === body.client_request_id);
    if (saved) return respond(saved);
    if (rejectNext) {
      rejectNext = false;
      return respond(null, 409);
    }
    assert.equal(body.expected_context_version, session.context_version);
    const turn = {
      turn_id: nextId(), requestId: body.client_request_id, question: body.question,
      seq: session.turns.length + 1, execution_status: "completed", resolution_status: "resolved",
    };
    if (body.question === "2023 年呢？") {
      turn.clarification = { field: "comparison", answer_options: ["单期", "同比"] };
      turn.resolution_status = "ambiguous";
    } else if (body.question === "中断演练") {
      turn.execution_status = "unknown";
    } else {
      if (body.question === "单期") {
        assert.equal(body.clarification.clarification_of_turn_id, session.turns.at(-1).turn_id);
      }
      turn.answer = { answer: "合并营业收入：100 亿元", citations: [{ ...doc1, quote: "营业收入原格 100", locators: [{ page_no: 108 }] }], gaps: [] };
    }
    session.turns.push(turn);
    session.last_turn_seq = turn.seq;
    session.context_version++;
    if (lostReply) {
      lostReply = false;
      return route.abort("connectionreset");
    }
    return respond(turn);
  });

  await page.goto(origin + "/upload");
  await page.getByRole("button", { name: "新会话" }).click();
  await page.getByLabel("会话标题").fill("第一轮财报复核");
  await page.getByLabel(doc1.filename).check();
  await page.getByRole("button", { name: "保存", exact: true }).click();
  await page.getByRole("heading", { name: "第一轮财报复核" }).waitFor();
  const history = page.getByLabel("问答记录");
  const ask = async question => {
    await page.locator("#conversationQuestion").fill(question);
    await page.getByRole("button", { name: "发送问题" }).click();
  };
  lostReply = true;
  await ask("2024 年合并营业收入是多少？");
  await page.getByRole("button", { name: "核对提交状态" }).click();
  await page.getByRole("button", { name: "核对提交状态" }).waitFor({ state: "hidden" });
  assert.equal(keys[0], keys[1]);
  assert.equal(await history.getByText("合并营业收入：100 亿元").count(), 1);
  checks.push("create-and-replay-same-key");
  await ask("2023 年呢？");
  await page.getByRole("button", { name: "单期", exact: true }).click();
  await history.getByText("单期", { exact: true }).waitFor();
  checks.push("clarification-reference");
  rejectNext = true;
  await ask("版本冲突演练");
  await page.getByText("请求冲突").waitFor();
  await ask("中断演练");
  await history.getByText(/本轮结果未知/).waitFor();
  checks.push("conflict-and-unknown");
  await page.reload();
  await history.getByText("中断演练", { exact: true }).waitFor();
  const stored = await page.evaluate(() => Object.fromEntries(Object.entries(sessionStorage)));
  assert.deepEqual(Object.keys(stored), ["fintrace-active-conversation"]);
  const desktop = join(values.output, "desktop.png");
  await page.locator("#conversationWorkspace").screenshot({ path: desktop });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("#conversationWorkspace").screenshot({ path: join(values.output, "mobile.png") });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  checks.push("reload-no-history-storage-and-mobile-layout");

  visible = [doc2];
  await page.getByRole("button", { name: "刷新状态", exact: true }).last().click();
  await history.getByText(/历史答案已隐藏/).first().waitFor();
  assert.equal(await history.getByText("合并营业收入：100 亿元").count(), 0);
  await page.getByRole("button", { name: "标题与文档" }).click();
  await page.getByLabel(doc2.filename).check();
  await page.getByRole("button", { name: "保存", exact: true }).click();
  await page.getByRole("button", { name: "发送问题" }).waitFor();
  checks.push("revocation-and-scope-change");

  await page.getByRole("button", { name: "新会话" }).click();
  await page.getByLabel("会话标题").fill("第二个会话");
  await page.getByLabel(doc2.filename).check();
  await page.getByRole("button", { name: "保存", exact: true }).click();
  await page.getByRole("heading", { name: "第二个会话" }).waitFor();
  assert.equal(await history.locator("article").count(), 0);
  await page.getByLabel("我的会话").selectOption({ label: "第一轮财报复核" });
  await history.getByText("中断演练", { exact: true }).waitFor();
  await page.getByLabel("我的会话").selectOption({ label: "第二个会话" });
  await page.getByRole("heading", { name: "第二个会话" }).waitFor();
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "删除会话" }).click();
  await page.getByRole("heading", { name: "选择会话", exact: true }).waitFor();
  checks.push("switch-and-delete-session");

  await page.getByRole("button", { name: "切换身份" }).click();
  await page.getByLabel("访问令牌").fill("second");
  await page.getByRole("button", { name: "进入", exact: true }).click();
  await page.getByRole("heading", { name: "选择会话", exact: true }).waitFor();
  assert.equal(await history.locator("article").count(), 0);
  assert.equal(await page.getByRole("option", { name: "第一轮财报复核" }).count(), 0);
  checks.push("identity-change-clears-history");
  assert.deepEqual(errors, []);
  await writeFile(join(values.output, "browser.json"), JSON.stringify({ checks, errors, fixture: true }, null, 2));
  process.stdout.write(`${checks.length} browser checks passed\n`);
} finally {
  await browser.close();
}
