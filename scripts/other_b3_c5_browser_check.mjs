/** B3 费用说明的隔离浏览器夹具；不登记输入、不创建运行、不写发布产物。 */
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { chromium, chrome, setup } from "./p7_f4_browser_support.mjs";

const [manifestPath, fixturePath, outDir] = process.argv.slice(2);
if (!fixturePath || !outDir) throw new Error("需要 <owned-manifest> <isolated-fixture> <out-dir>");
if (existsSync(path.join(outDir, "browser.json"))) throw new Error("保留已有验收收据");
const { login, save } = setup(manifestPath, outDir);
const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
if (fixture.evidence_kind !== "isolated browser response fixture, never persisted or published") {
  throw new Error("只接受明确标注的隔离 UI 夹具");
}
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const checks = [];
const errors = [];
const writes = [];
let invalidSummary = false;
let triggeredVariant = false;
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
  if (!ok) throw new Error(name);
};
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (new URL(request.url()).pathname.startsWith("/api/v1/") &&
      !["GET", "HEAD", "OPTIONS"].includes(request.method())) {
    writes.push({ method: request.method(), path: new URL(request.url()).pathname });
  }
});
await page.route(`**/api/v1/p7/runs/${fixture.run_id}/**`, async route => {
  const pathname = new URL(route.request().url()).pathname;
  let data;
  if (pathname.endsWith("/report")) {
    data = structuredClone(fixture.report);
    if (triggeredVariant) {
      // 显式隔离状态变体，仅验证有触发项时默认展开，不写回或冒充实际规则结果。
      data.payload.report.rules[0].outcome = "triggered";
      data.payload.report.rules[0].reason = null;
      data.payload.report.rules[0].explanation = "隔离交互状态夹具：验证触发项默认展开";
    }
  }
  else if (pathname.includes("/claims/")) {
    data = structuredClone(fixture.claims[pathname.split("/").at(-1)]);
    if (invalidSummary && data?.claim.source) {
      data.claim.source.normalization_proof.version = "unknown-isolated-fixture-version";
    }
  }
  if (data) {
    await route.fulfill({ json: { code: "OK", message: "isolated UI fixture", data, trace_id: null } });
  } else await route.continue();
});

async function labelFixture() {
  await page.evaluate(() => {
    if (document.getElementById("isolated-ui-fixture-label")) return;
    const label = document.createElement("p");
    label.id = "isolated-ui-fixture-label";
    label.textContent = "隔离费用展示夹具：不是实际发布报告；未验证自然规则消费或原格跳转";
    label.style.cssText = "padding:12px;background:#fff1c2;color:#442900;font-weight:700";
    document.querySelector("main").prepend(label);
  });
}

try {
  await login(page, `/reports/${fixture.run_id}`);
  const expected = fixture.expected_source;
  for (const [viewport, width, height] of [["desktop", 1440, 900], ["tablet", 768, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.locator(".claim").first().waitFor();
    await labelFixture();
    const order = await page.locator(".report__content > section").evaluateAll(nodes => nodes.map(node => node.id));
    record(`${viewport}: 正文、结论、数值、证据、规则、限制的阅读顺序`,
      JSON.stringify(order) === JSON.stringify(["report-body", "report-findings", "report-claims", "report-citations", "report-rules", "report-limits"]), order);
    const toc = await page.locator(".report-nav").evaluate(node => ({ scroll: node.scrollWidth, width: node.clientWidth }));
    record(`${viewport}: 目录全部可见且无需横向滚动`, toc.scroll <= toc.width, toc);
    const details = page.locator(".report-rule-details");
    record(`${viewport}: 无触发项时规则明细默认收起`, !(await details.evaluate(node => node.open)));
    await details.locator("summary").focus();
    await page.keyboard.press("Enter");
    record(`${viewport}: 键盘可展开原生规则明细`, await details.evaluate(node => node.open));
    await page.keyboard.press("Space");
    record(`${viewport}: 键盘可收起原生规则明细`, !(await details.evaluate(node => node.open)));
    const claims = page.locator(".claim");
    record(`${viewport}: 隔离信封完整冻结证明可被报告读取`, await claims.count() === 2);
    for (const index of [0, 1]) {
      const claim = claims.nth(index);
      await claim.getByRole("button", { name: "展开计算依据", exact: true }).click();
      const note = claim.locator('[aria-label="费用归一来源说明"]');
      await note.waitFor();
      const text = await note.innerText();
      const values = await note.locator(".normalization-values > div").evaluateAll(nodes =>
        Object.fromEntries(nodes.map(node => [node.querySelector("dt").textContent, node.querySelector("dd").textContent])));
      record(`${viewport}: ${index === 0 ? "直接来源" : "计算输入"}保留原值与正费用`,
        values["原格数值"] === expected.normalization_proof.source_value &&
        values["合格费用"] === expected.normalization_proof.qualified_value &&
        text.includes("原格和原文保持不变"));
      record(`${viewport}: 原文与原格链接参数保留 ${index + 1}`,
        (await claim.locator("blockquote").innerText()) === expected.raw_text &&
        (await claim.getByRole("link", { name: "查看原文", exact: true }).getAttribute("href")) ===
        `/reports/${fixture.run_id}/source/1?citation=1&from=claim-${index + 1}`);
    }
    const layout = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
    record(`${viewport}: 页面无水平溢出`, layout.scroll <= layout.width, layout);
    await page.locator(".claim").first().scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(outDir, `${viewport}-isolated-fee.png`), fullPage: true });
    const expanded = page.getByRole("button", { name: "收起计算依据", exact: true });
    while (await expanded.count()) {
      await expanded.first().click();
    }
  }
  invalidSummary = true;
  await page.locator(".claim").first().waitFor();
  await labelFixture();
  const first = page.locator(".claim").first();
  await first.getByRole("button", { name: "展开计算依据", exact: true }).click();
  await first.locator(".status").waitFor();
  record("未知摘要版本显示契约错误且不显示费用说明",
    await first.locator('[aria-label="费用归一来源说明"]').count() === 0,
    await first.locator(".status").innerText());
  await page.screenshot({ path: path.join(outDir, "invalid-summary-isolated.png"), fullPage: true });
  invalidSummary = false;
  triggeredVariant = true;
  await login(page, `/reports/${fixture.run_id}`);
  await page.locator(".report-rule-details").waitFor();
  await labelFixture();
  record("隔离触发项变体的规则明细默认展开", await page.locator(".report-rule-details").evaluate(node => node.open));
  record("浏览器未向后端提交任何写请求", writes.length === 0, writes);
  record("没有页面 JavaScript 异常", errors.length === 0, errors);
} finally {
  save("browser.json", {
    evidence_kind: fixture.evidence_kind, source_input_sha256: fixture.source_input_sha256,
    checks, errors, writes, actual_report_publication: false,
    natural_rule_consumption: false, actual_source_navigation: false,
  });
  await browser.close();
}
