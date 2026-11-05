/** B3 已发布页面的阅读、键盘、触控与来源往返验收；只读，不创建或签核任务。 */
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { base, chrome, chromium, setup, checkLayout } from "./p7_f4_browser_support.mjs";

const [manifestPath, inputPath, publicationPath, outDir] = process.argv.slice(2);
const { api, login, save } = setup(manifestPath, outDir);
if (existsSync(path.join(outDir, "browser.json"))) throw new Error("请使用新验收目录，保留既有结果");
const publication = JSON.parse(readFileSync(publicationPath, "utf8"));
const input = JSON.parse(readFileSync(inputPath, "utf8"));
const expected = input.target.snapshot.facts.filter(fact => fact.source.normalization_proof);
const runId = publication.run_id;
const checks = [];
const errors = [];
const apiWrites = [];
const httpErrors = [];
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
  if (!ok) throw new Error(name);
};
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const attach = page => {
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (new URL(request.url()).pathname.startsWith("/api/") && !["GET", "HEAD", "OPTIONS"].includes(request.method())) {
      apiWrites.push({ method: request.method(), path: new URL(request.url()).pathname });
    }
  });
  page.on("response", response => {
    if (new URL(response.url()).pathname.startsWith("/api/") && response.status() >= 400) {
      httpErrors.push({ status: response.status(), path: new URL(response.url()).pathname });
    }
  });
};
let failure = null;
try {
  const document = await api(`/p7/runs/${runId}/report`);
  const report = document.payload.report;
  record("复用原发布报告，输入与发布摘要保持一致",
    report.input_sha256 === publication.input_sha256 && document.published_sha256 === publication.report_sha256);
  const identityPath = path.resolve(path.dirname(publicationPath), "../archive-v1/final-ui-validation.json");
  const identity = JSON.parse(readFileSync(identityPath, "utf8"));
  const changed = Object.entries(identity.files).filter(([file, digest]) =>
    createHash("sha256").update(readFileSync(file)).digest("hex") !== digest).map(([file]) => file);
  record("前端与已通过 172 项检查的候选逐文件一致", changed.length === 0, { changed });

  const page = await context.newPage();
  attach(page);
  await login(page, `/reports/${runId}`);
  await page.locator("#report-title").waitFor();
  await page.locator(".report-subject__name").waitFor();
  record("首屏明确分析对象、期间和部分分析未完成状态",
    (await page.locator(".report-heading").innerText()).includes("Oracle Corporation") &&
    (await page.locator(".report-heading").innerText()).includes("2024-05-31") &&
    (await page.locator(".report-badges").innerText()).includes("部分分析未完成"));
  record("规则报告未生成正文的状态与下一步清楚可见",
    await page.getByText("正文未生成", { exact: true }).isVisible() &&
    (await page.locator("#report-body").innerText()).includes("分析并生成报告正文"));
  await page.screenshot({ path: path.join(outDir, "desktop-overview.png") });

  const toc = page.getByRole("navigation", { name: "报告目录", exact: true });
  await toc.getByRole("link", { name: "规则结果", exact: true }).click();
  const ruleSummary = page.locator(".report-rule-details > summary");
  await ruleSummary.focus();
  await ruleSummary.press("Enter");
  const annual = page.locator("#report-rules tbody").filter({ has: page.getByText("R13", { exact: true }) });
  await annual.waitFor({ state: "visible" });
  const rows = await annual.locator("tr").allTextContents();
  record("键盘可展开规则明细，最早年度清楚显示未评估原因",
    rows.some(text => text.includes("2022-05-31") && text.includes("未评估") && text.includes("缺少上一完整年度利息费用")));
  record("两年度变化额及原始比率在规则明细中准确展示",
    rows.some(text => text.includes("2024-05-31") && text.includes("9,000,000 USD") && text.includes("0.00256776034236804564907275321")) &&
    rows.some(text => text.includes("2023-05-31") && text.includes("750,000,000 USD") && text.includes("0.2722323049001814882032667877")));
  await annual.screenshot({ path: path.join(outDir, "annual-rules.png") });

  const current = expected.find(fact => fact.period.end === "2024-05-31");
  const currentIndex = report.claims.findIndex(claim => claim.source_id === current.fact_id);
  let article = page.locator(".claim").nth(currentIndex);
  let toggle = article.getByRole("button", { name: "展开计算依据", exact: true });
  await toggle.focus();
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Tab");
  const focus = await toggle.evaluate(element => {
    const rect = element.getBoundingClientRect();
    const x = Math.max(0, Math.min(innerWidth - 1, rect.x + rect.width / 2));
    const y = Math.max(0, Math.min(innerHeight - 1, rect.y + rect.height / 2));
    const top = document.elementFromPoint(x, y);
    const style = getComputedStyle(element);
    return { active: document.activeElement === element, visible: element.matches(":focus-visible"),
      outline: style.outlineWidth, unobscured: top === element || element.contains(top) };
  });
  record("Tab 焦点清晰可见且未被固定导航遮挡",
    focus.active && focus.visible && parseFloat(focus.outline) >= 2 && focus.unobscured, focus);
  await page.keyboard.press("Enter");
  await article.locator(".normalization-values").waitFor();
  record("Enter 展开依据并正确更新无障碍展开状态",
    await article.getByRole("button", { name: "收起计算依据", exact: true }).getAttribute("aria-expanded") === "true");
  await page.keyboard.press("Space");
  record("Space 收起依据并保留键盘焦点",
    await article.getByRole("button", { name: "展开计算依据", exact: true }).getAttribute("aria-expanded") === "false" &&
    await article.getByRole("button").evaluate(element => document.activeElement === element));

  for (const fact of expected) {
    const index = report.claims.findIndex(claim => claim.source_id === fact.fact_id);
    article = page.locator(".claim").nth(index);
    await article.getByRole("button", { name: "展开计算依据", exact: true }).click();
    await article.locator(".normalization-values").waitFor();
    const values = await article.locator(".normalization-values dd").allTextContents();
    record(`${fact.period.end} 原格、合格费用与括号扣减说明一致`,
      values[0] === fact.source.cell_value && values[1] === fact.value &&
      (await article.locator(".normalization-note").innerText()).includes("原表以括号表示费用扣减"), values);
    await article.getByRole("link", { name: "查看原文", exact: true }).click();
    await page.locator(".source-cell--target").waitFor();
    record(`${fact.period.end} 来源目标格与冻结原文一致`,
      (await page.locator(".source-cell--target").allTextContents()).some(text => text.includes(fact.source.raw_text)));
    await page.getByRole("link", { name: `返回数值 ${index + 1}`, exact: true }).click();
    await page.locator("#report-title").waitFor();
    record(`${fact.period.end} 返回按钮定位原数值而非报告顶部`,
      new URL(page.url()).hash === `#claim-${index + 1}`);
  }

  const derivedIndex = report.claims.findIndex(claim => claim.formula_id === "p5-rule:R13:change_amount" && claim.period.end === "2024-05-31");
  article = page.locator(".claim").nth(derivedIndex);
  await article.getByRole("button", { name: "展开计算依据", exact: true }).click();
  await article.locator(".normalization-values").first().waitFor();
  const inputRows = article.locator(".claim-input");
  record("900 万美元差额展开本期与上期两项原始费用依据",
    await inputRows.count() === 2 && (await inputRows.allTextContents()).some(text => text.includes("2024-05-31") && text.includes("3514")) &&
    (await inputRows.allTextContents()).some(text => text.includes("2023-05-31") && text.includes("3505")));
  await article.screenshot({ path: path.join(outDir, "calculation-inputs.png") });
  const priorLink = inputRows.filter({ hasText: "2023-05-31" }).getByRole("link", { name: "查看原文", exact: true });
  await priorLink.click();
  await page.locator(".source-cell--target").waitFor();
  record("派生差额可直达上期原格而非仅能打开本期",
    (await page.locator(".source-cell--target").allTextContents()).some(text => text.includes("3,505")));
  await page.getByRole("link", { name: `返回数值 ${derivedIndex + 1}`, exact: true }).click();
  await page.locator("#report-title").waitFor();

  const ratios = report.claims.map((claim, index) => ({ claim, index })).filter(({ claim }) => claim.unit === "ratio");
  record("两项变化率均保留服务端原始小数且不附加 USD",
    (await Promise.all(ratios.map(async ({ claim, index }) => {
      const value = await page.locator(".claim").nth(index).locator(".claim__value").innerText();
      return value.includes(claim.value) && !value.includes("USD");
    }))).every(Boolean));

  for (const [name, width, height] of [["desktop", 1440, 900], ["tablet", 768, 1024], ["mobile", 390, 844], ["narrow", 320, 812]]) {
    await page.setViewportSize({ width, height });
    await page.getByRole("navigation", { name: "报告目录", exact: true }).getByRole("link", { name: "数值与依据", exact: true }).click();
    const layout = await checkLayout(page);
    const valueOverflow = await page.locator(".claim__value").evaluateAll(elements => elements.some(element => element.scrollWidth > element.clientWidth + 1));
    record(`${width}px 报告与长小数无横向溢出`, layout.scrollWidth <= layout.width && !valueOverflow, layout);
    await page.screenshot({ path: path.join(outDir, `${name}-values.png`) });
  }

  await page.setViewportSize({ width: 1440, height: 900 });
  const textScale = await page.addStyleTag({ content: ":root { font-size: 200% !important; }" });
  const enlarged = await checkLayout(page);
  record("200% 根字号的阅读布局保持在视口内",
    enlarged.scrollWidth <= enlarged.width && await page.locator("#report-claims-title").isVisible(), enlarged);
  await page.screenshot({ path: path.join(outDir, "enlarged-text.png") });
  await textScale.evaluate(element => element.remove());

  const touchContext = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const touchPage = await touchContext.newPage();
  attach(touchPage);
  await login(touchPage, `/reports/${runId}`);
  await touchPage.locator("#report-title").waitFor();
  const touchArticle = touchPage.locator(".claim").nth(currentIndex);
  await touchArticle.getByRole("button", { name: "展开计算依据", exact: true }).tap();
  await touchArticle.locator(".normalization-values").waitFor();
  record("移动端合成触控可展开费用依据", await touchPage.evaluate(() => navigator.maxTouchPoints > 0));
  await touchArticle.getByRole("link", { name: "查看原文", exact: true }).tap();
  await touchPage.locator(".source-cell--target").waitFor();
  record("移动端合成触控可进入原格，来源页无页面溢出",
    (await checkLayout(touchPage)).scrollWidth <= 390 &&
    (await touchPage.locator(".source-cell--target").allTextContents()).some(text => text.includes("3,514")));
  await touchPage.screenshot({ path: path.join(outDir, "mobile-source.png") });
  await touchPage.getByRole("link", { name: `返回数值 ${currentIndex + 1}`, exact: true }).tap();
  await touchPage.locator("#report-title").waitFor();
  record("移动端合成触控可返回原数值", new URL(touchPage.url()).hash === `#claim-${currentIndex + 1}`);
  await touchContext.close();

  const after = await api(`/p7/runs/${runId}/report`);
  const cost = await api(`/p7/runs/${runId}/cost`);
  record("页面验收未改发布报告，模型调用和用量仍为零",
    after.published_sha256 === publication.report_sha256 && cost.zero_model_confirmed && cost.calls.length === 0);
  record("所有页面交互均为读取，未创建、签核或修改任务", apiWrites.length === 0, apiWrites);
  record("页面无 JavaScript 异常及失败 API 响应", errors.length === 0 && httpErrors.length === 0, { errors, httpErrors });
} catch (error) {
  failure = String(error);
  console.error(failure);
  process.exitCode = 1;
} finally {
  save("browser.json", { run_id: runId, base, input_sha256: publication.input_sha256,
    published_sha256: publication.report_sha256, checks, errors, api_writes: apiWrites, http_errors: httpErrors, failure,
    evidence_kind: "Published Oracle B3 page acceptance; real keyboard/pointer navigation and Chromium synthesized touch; no response interception",
    limits: "No physical-device or screen-reader certification; text enlargement changes root font size to 200%, not browser zoom; no product signoff is submitted." });
  await browser.close();
}
