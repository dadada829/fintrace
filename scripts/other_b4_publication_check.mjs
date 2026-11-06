/** B4 真实发布及原格浏览；不拦截或改写 API 响应。 */
import { existsSync, readFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { base, chrome, chromium, setup, checkLayout } from "./p7_f4_browser_support.mjs";

const [manifestPath, inputPath, outDir] = process.argv.slice(2);
const { manifest, api, login, save } = setup(manifestPath, outDir);
if (existsSync(path.join(outDir, "browser.json"))) throw new Error("保留已有收据，使用新输出目录");
const input = JSON.parse(readFileSync(inputPath, "utf8"));
const facts = input.target.snapshot.facts.filter(f =>
  ["capital_expenditure", "cash_dividends_paid", "share_repurchases"].includes(f.metric_code));
const checks = [], errors = [];
const record = (name, ok, detail = null) => {
  checks.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
  if (!ok) throw new Error(name);
};
const createdPath = path.join(outDir, "created-run.json");
let runId, failure = null;
const browser = await chromium.launch({ executablePath: chrome, headless: true });
try {
  if (existsSync(createdPath)) runId = JSON.parse(readFileSync(createdPath, "utf8")).run_id;
  else {
    const request = { kind: "due_diligence",
      diligence: { create_request_id: randomUUID(), input_sha256: manifest.b4_input_sha256 },
      budget_limits: { tokens: "0", tool_calls: "0", replans: "2" } };
    save("create-request.json", request);
    const response = await fetch(base + "/api/v1/p7/runs", {
      method: "POST", headers: { Authorization: `Bearer ${manifest.principals["fe-owner"].token}`,
        "Content-Type": "application/json", Origin: base }, body: JSON.stringify(request),
    });
    record("真实输入创建受理", response.ok, { status: response.status });
    runId = (await response.json()).data.run_id;
    save("created-run.json", { run_id: runId, input_sha256: manifest.b4_input_sha256 });
  }
  let run;
  for (let attempt = 0; attempt < 180; attempt++) {
    run = await api(`/p7/runs/${runId}`);
    if (["succeeded", "failed", "canceled"].includes(run.status)) break;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  save("run.json", run);
  record("真实工作流完成并可读", run.status === "succeeded" && run.report.readable);
  const cost = await api(`/p7/runs/${runId}/cost`);
  save("cost.json", cost);
  record("模型调用与费用用量为零", cost.zero_model_confirmed && cost.calls.length === 0 &&
    cost.budget.spent.tokens === "0" && cost.budget.spent.tool_calls === "0");
  const document = await api(`/p7/runs/${runId}/report`);
  const report = document.payload.report;
  record("报告绑定真实完整快照输入", report.input_sha256 === manifest.b4_input_sha256);
  record("六条现金支付原值均进入报告声明和引用", facts.length === 6 && facts.every(f =>
    report.claims.some(c => c.source_kind === "fact" && c.source_id === f.fact_id && c.value === f.value) &&
    report.citations.some(c => c.source_id === f.fact_id || c.source?.cell_id === f.source.cell_id)));
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  await login(page, `/reports/${runId}`);
  await page.locator("#report-title").waitFor();
  for (const [name, width, height] of [["desktop", 1440, 900], ["tablet", 768, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    const layout = await checkLayout(page);
    record(`${name} 真实报告无页面横向溢出`, layout.scrollWidth <= layout.width, layout);
    await page.screenshot({ path: path.join(outDir, `${name}-report.png`), fullPage: true });
  }
  for (const fact of facts) {
    const index = report.claims.findIndex(c => c.source_kind === "fact" && c.source_id === fact.fact_id);
    const detail = (await api(`/p7/runs/${runId}/claims/${report.claims[index].claim_id}`)).claim;
    record(`${fact.metric_code}/${fact.period.end} 保留原格文本及值`,
      detail.source.raw_text === fact.source.raw_text && detail.value === fact.value);
    const article = page.locator(".claim").nth(index);
    await article.getByRole("button", { name: "展开计算依据", exact: true }).click();
    if (fact.source.normalization_proof) {
      record(`${fact.period.end} 零值证明摘要不暴露完整证明包`,
        detail.source.normalization_proof.version === "p5-b4-note-zero-v1" &&
        detail.source.normalization_proof.transformation === "fixed_zero" &&
        detail.source.normalization_proof.qualified_value === "0" &&
        !Object.hasOwn(detail.source.normalization_proof, "payload_json"));
      const note = article.getByRole("note", { name: "现金支付零值来源说明", exact: true });
      await note.waitFor();
      const values = await note.locator(".normalization-values dd").allTextContents();
      record(`${fact.period.end} 浏览器显示原始破折号、零支付和说明`,
        values[0] === fact.source.raw_text && values[1] === "0" &&
        (await note.innerText()).includes("零支付"), values);
      await article.screenshot({ path: path.join(outDir, `zero-${fact.period.end}.png`) });
    }
    await article.getByRole("link", { name: "查看原文", exact: true }).first().click();
    await page.locator(".source-cell--target").waitFor();
    record(`${fact.metric_code}/${fact.period.end} 原文定位到原格`,
      (await page.locator(".source-cell--target").allTextContents()).some(t => t.includes(fact.source.raw_text)));
    if (fact.source.normalization_proof) {
      const layout = await checkLayout(page);
      record(`${fact.period.end} 手机原文页面无横向溢出`, layout.scrollWidth <= layout.width, layout);
      await page.screenshot({ path: path.join(outDir, `zero-source-${fact.period.end}.png`), fullPage: true });
    }
    await page.goBack();
    await page.locator("#report-title").waitFor();
  }
  record("页面没有 JavaScript 异常", errors.length === 0, errors);
  save("publication.json", { run_id: runId, input_sha256: report.input_sha256,
    report_sha256: document.published_sha256, claims: report.claims.length,
    citations: report.citations.length, cash_payment_facts: facts.length,
    standard_zero_facts: facts.filter(f => f.source.normalization_proof).length,
    evidence_kind: "Real HTTP-uploaded original, complete read-only snapshot, deterministic publication and original-cell navigation" });
} catch (error) {
  failure = String(error);
  console.error(failure);
  process.exitCode = 1;
} finally {
  save("browser.json", { run_id: runId, base, checks, errors, failure,
    evidence_kind: "B4 real publication and original source navigation; no intercepted responses" });
  await browser.close();
}
