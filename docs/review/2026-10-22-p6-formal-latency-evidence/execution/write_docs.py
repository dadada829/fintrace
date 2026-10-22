"""从最终原始结果生成汇总，部分暂存 P6 文档，保留原有 P3 工作区。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-22-p6-formal-latency-evidence"
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import read_junit
result = json.loads((RAW / "results.json").read_text(encoding="utf-8"))
candidate = json.loads((RAW / "candidate/candidate.json").read_text(encoding="utf-8"))
focus_xml = WORK / "focused-junit.xml"
import xml.etree.ElementTree as ET
focus_cases = list(ET.parse(focus_xml).getroot().iter("testcase"))
focus_counts = {tag: sum(bool(row.findall(tag)) for row in focus_cases)
                for tag in ("failure", "error", "skipped")}
assert not any(focus_counts.values())
assert result["status"] == "passed", "未完成的候选不能生成全部通过的阶段总结"
assert not result["hooks"]["failure"] and not result["hooks"]["error"] and not result["hooks"]["skipped"]
latency_rows = result["isolated_latency"]["summary"]["rows"]
metrics = "\n".join(
    f"| {r['operation']} | {r['samples']} | {r['p50_ms']} | {r['p95_ms']} |" for r in latency_rows
)
group_rows = "\n".join(
    f"| {name} | {row['tests']} | {row['attempt']} | 通过 |" for name, row in result["groups"].items()
)
cleanup = json.loads((WORK / "database-cleanup.json").read_text(encoding="utf-8"))
assert cleanup["passed"]
body = f'''# P6 正式独立延迟门与新候选工程验收

2026-10-22（Asia/Shanghai）。承接 [P6 交接](2026-10-22-p6-handoff.md)：正式独立延迟门实现并实跑通过，新候选十组 **{result['group_tests_passed']}/{result['group_tests_expected']}** 与 Windows 双身份门全部通过，统一工程入口为 **passed**。WP06 的真实业务及生产资格仍开放，生产未启用。

实现提交 `{result['code_commit']}`；新候选 SHA256 `{result['candidate_sha256']}`，冻结 {result['sources_verified']} 项源码/固定夹具、解释器/依赖、完整用例身份及随机 nonce。旧候选保持原样，本轮没有移植旧指纹或 nonce 的通过回执。[最终结果](../review/2026-10-22-p6-formal-latency-evidence/results.json)、[原始证据与复跑说明](../review/2026-10-22-p6-formal-latency-evidence/README.md)、[逐文件摘要](../review/2026-10-22-p6-formal-latency-evidence/SHA256SUMS.json)。

统一入口新增 `latency --candidate ...`，只启动冻结的单个基线用例。实际 pytest 子进程持有仓库级 OS 排他文件锁，功能组也通过同一锁串行执行；控制器中断不会释放仍存活子进程的锁，进程退出由 OS 释放。锁不管理绕过入口的手动测试，测量期间仍应避免其他重负载。

status 重读执行记录、JUnit、日志、原始样本和汇总的摘要，独立核对候选指纹/nonce、run_id/PID、固定用例、退出码及失败/错误/跳过数；验证真实受限数据库登录、禁止直接审计写入、业务发送 0、并发 1、池 8、无预热剔除、每操作恰好 50 个正整数纳秒样本，再按 nearest-rank 重算所有统计。每次执行新建尝试目录，最新失败、中断或不完整尝试不能继承历史通过。

| 实现与质量门 | 最终结果 |
| --- | --- |
| 新增门契约及原入口/分位数定向回归 | {len(focus_cases)} 通过，失败/错误/跳过均 0 |
| 提交钩子非集成单元 | {result['hooks']['tests']} 通过，失败/错误/跳过均 0 |
| 依赖锁、全范围 lint/format 与适用静态钩子 | 通过 |
| Windows 实际锁持有者补充探针 | 启动器终止与直接终止实际 owner 两种场景均通过；直接终止的实际退出码 {result['lock_owner_probe']['actual_owner_termination']['actual_owner_exit_code']} |

负例覆盖异源候选/nonce、原文件篡改、重算摘要后的非法样本/汇总/登录/配置、缺样本/重复序号、错误用例、JUnit 跳过/失败/错误/损坏、最新尝试不完整及控制器中断；真实子进程另验并发锁拒绝和崩溃释放。历史真实样本只作冻结的门契约测试夹具，不冒充新候选实测。第三方 Starlette/httpx 弃用提示保留，未因此跳过用例。

补充探针区分 venv 启动器与实际 Python PID：先证明持锁期间拒绝并发，再通过实际进程句柄终止 owner，等待其退出后重新取得锁。本机启动器被终止时会连带结束实际 Python；早先两次“owner 总会继续存活”的探针假设不成立，历史结果保留，不计为最终有效通过或功能失败。补充探针不额外加入 pytest 分母，未修改冻结源码。

| 新候选分组 | 通过数 | 最新有效尝试 | 结果 |
| --- | --- | --- | --- |
{group_rows}

独立基线另执行 1 项，与 governance 内同名用例重叠，不额外计入 {result['group_tests_expected']} 的去重分母。所有功能组最终失败/错误/跳过均 0；本轮没有复用旧候选功能组。未执行全项目真库覆盖率或真实付费供应商业务，不能把本次成绩称为这些范围的验收。

| 本轮原始工程证据复核 | 结果 |
| --- | --- |
| 八工具、五调用路径矩阵 | {result['engineering']['matrix_cells']} 格 |
| 三窗口真实进程终止 | {result['engineering']['real_process_terminations']} 次，终止前后业务发送数不增加 |
| 供应商无回执恢复 | {result['engineering']['no_receipt_tools']} 工具，各三次恢复仍保持 unknown |
| 存活旧 owner 迟发/接管 | {result['engineering']['late_owner_cases']} 案；新 owner 原动作发送 {result['engineering']['late_owner_new_sends']}、旧方本地写入 {result['engineering']['stale_local_writes']} |
| 持久化凭据/大结果夹具 | {result['engineering']['secret_fixtures']} 组，明文泄漏 {result['engineering']['secret_leaks']} |
| 真实审计规模/攻击检测 | {result['engineering']['audit_clean_events']} 条干净事件，检测 {result['engineering']['audit_attacks_detected']}/90；更大伪造序号发布被拒绝 |

终止与迟发场景的预期 unknown/succeeded 分布保留在 results.json；unknown 是未获知供应商结果时的保守状态，不视为通过后已经执行成功。锚点缺失/落后仍为 internal_only，不冒充外部可信校验。

| 独立操作 | 纳秒原始样本数 | P50 ms | P95 ms |
| --- | --- | --- | --- |
{metrics}

独立进程在功能组前串行实测，全部样本参与 nearest-rank，实际应用登录、直接审计写权限 false、业务发送 0。范围为本机 ASGI + 真实 PostgreSQL，不含浏览器/HTTP 网络与人工等待；未新增 SLA 阈值，不声明生产 SLA 或历史改善。治理组内再次测量不替代此独立回执。

Windows 本轮实际应用账户登录、20/20 权限拒绝、两次签名及 complete 验签、206 个部署源码摘要一致，应用退出 0。新目录和新数据库角色绑定当前候选；命令完成后又只读查询本轮具名资源，共 {len(cleanup['checked_schemas'])} 个 schema/{len(cleanup['checked_roles'])} 个角色，残留均 0，包括独立延迟与一次准备失败资源，不扫描或删除其他 P6 对象。私钥仍保留原保护权限，不公开归档。

准备时的 UTF-8 解码、D 盘创建权限和提权默认所有者失败保留在独立历史日志中，不计入最终权限分母。启动辅助脚本只对新建的五个目录设置锚定账户所有者，随后仍运行未修改的正式 ACL 准备脚本；未修改 D 盘根目录 ACL 或机器策略。PowerShell 签名策略只在辅助进程临时 Bypass；原生控制台探针临时使用 PYTHONUTF8=0。两侧解释器/依赖分别保留在证据中，不宣称环境完全相同。

复跑入口为仓库根目录 `python -m scripts.p6_unified_acceptance`，先 `freeze` 新目录，再 `latency`，然后逐组 `run --group ...`，Windows 使用新的自有目录/实际身份并登记，最后 `status`。脚本与精确 JUnit/回执见证据目录。

本轮完成正式延迟门与同候选工程硬门。真实 L2/L3 适配器、供应商幂等/对账能力、已发布报告内容签核和生产生命周期仍需独立验收；不据此关闭 P6/WP06。模型调用 0、费用 ¥0，仅本地提交，未 push。原有 P3 工作区保持独立。
'''
(ROOT / "docs/implementation/2026-10-22-p6-formal-latency.md").write_text(body, encoding="utf-8", newline="\n")

def partial(path, transform):
    original = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT).decode("utf-8")
    stage = transform(original)
    current_path = ROOT / path
    current = current_path.read_text(encoding="utf-8")
    updated = transform(current)
    current_path.write_text(updated, encoding="utf-8", newline="\n")
    object_id = subprocess.check_output(["git", "hash-object", "-w", "--stdin"], input=stage.encode("utf-8"), cwd=ROOT).decode().strip()
    subprocess.check_call(["git", "update-index", "--cacheinfo", f"100644,{object_id},{path}"], cwd=ROOT)

def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)

old = "- [ ] P6 正式延迟门登记：实现 isolated_latency 的候选/原始证据绑定、独立重算和异源/篡改/中断负例；改入口后新建候选并重新统一核验。当前 status 仍 incomplete，不手工置绿，WP06 不关闭。"
new = f"- [x] P6 正式延迟门与新候选工程验收：[正式门及新冻结候选](docs/implementation/2026-10-22-p6-formal-latency.md)完成候选/原始证据绑定、独立重算和拒绝负例；新候选十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟及 Windows 通过，status passed，{result['hooks']['tests']} 项钩子单元通过。真实业务/生产生命周期及 WP06 仍开放。"
todo_replacements = [
    (old, new),
    ("| P6 | 十组 549/549 通过，Windows 已验；WP06 开放 | [分组与独立延迟](docs/implementation/2026-10-22-p6-unified-groups.md)：独立延迟已测；正式延迟登记缺失，入口仍 incomplete；真实业务/生产生命周期开放 |",
     f"| P6 | 同候选工程入口 passed；WP06 开放 | [正式延迟门与新候选](docs/implementation/2026-10-22-p6-formal-latency.md)：十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟及 Windows 通过；真实业务/内容签核/生产生命周期仍开放 |"),
    ("独立串行延迟已测，但正式延迟登记尚未实现，下一步补登记/负例校验并新建冻结候选，不能手工置绿或拼接成绩关闭 WP06。",
     f"正式延迟门及拒绝负例现已实现；新候选 {result['sources_verified']} 项冻结、十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟及 Windows 通过，统一工程入口 passed。下一步分别核验真实业务、内容签核与生产生命周期，WP06 不因工程通过关闭。"),
    ("当前同候选十组 549/549 及 Windows 已验，但正式延迟登记和完整退出资格仍未闭合，不能据此关闭 P6。",
     f"新候选十组 {result['group_tests_passed']}/{result['group_tests_expected']}、正式独立延迟及 Windows 已通过，工程入口 passed；真实业务、内容签核和生产生命周期资格仍未闭合，不能据此关闭 P6。"),
    ("上述真实业务和统一总验收当前未完成", "上述真实业务、内容签核和生产生命周期当前未完成"),
    ("- [x] P6 当前候选 Windows 实测：", "- [x] P6 上一候选 Windows 实测："),
    ("- [x] P6 当前候选其余分组与独立延迟：", "- [x] P6 上一候选其余分组与独立延迟："),
]
def apply_replacements(text, replacements):
    for before, after in replacements:
        text = replace_once(text, before, after)
    return text
def update_todo(text):
    text = apply_replacements(text, todo_replacements)
    start = "当前优先按用户 2026-10-20 的要求推进 P6；"
    end = "P5 数据工作继续按此前指定顺序："
    assert text.count(start) == text.count(end) == 1
    begin, stop = text.index(start), text.index(end)
    assert begin < stop and "\n" not in text[begin:stop]
    current = (
        start + "[正式延迟门与新候选工程验收](docs/implementation/2026-10-22-p6-formal-latency.md)已完成，"
        f"新候选 {result['sources_verified']} 项冻结、十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟及 Windows 全部通过，统一工程入口 passed。"
        "下一步分别核验真实 L2/L3 适配器、供应商幂等/对账、报告内容签核与生产生命周期，WP06 不因工程通过关闭。"
        "首轮失败与上一候选 549/549 保留为各自历史证据，不拼接成绩。"
    )
    return text[:begin] + current + text[stop:]
partial("TODO.md", update_todo)
old = "正式 isolated_latency 登记尚缺，入口仍 incomplete；补入口后须新建冻结候选，不手工修改门状态。"
new = f"[正式独立延迟门与新候选](docs/implementation/2026-10-22-p6-formal-latency.md)现已完成：新候选 {result['sources_verified']} 项冻结、十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟与 Windows 通过，统一工程入口 passed，{result['hooks']['tests']} 项钩子单元通过；真实业务及生产资格仍开放。"
roadmap_replacements = [
    (old, new),
    ("更新日期：2026-10-19（Asia/Shanghai）。", "更新日期：2026-10-22（Asia/Shanghai）。"),
    ("## 当前实施状态（2026-10-19）", "## 当前实施状态（2026-10-22）"),
    ("| P6 | WP01～WP05 代码已交付，WP06 开放 | MCP stdio/受控假服务、L0～L3、HITL、许可/拒绝/unknown、审计链与独立锚点、迁移/API/页面；见[代码交付记录](docs/implementation/2026-10-19-p6-governance-delivery.md) | 同候选完成 `p6-gateway-v1` 40 单元矩阵、30 次进程终止、100 组秘密夹具及阶段治理验收 |",
     f"| P6 | 同候选工程入口 passed；WP06 开放 | [正式延迟门与新候选](docs/implementation/2026-10-22-p6-formal-latency.md)：{result['sources_verified']} 项冻结，十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟及 Windows 通过 | 真实 L2/L3 适配器、供应商幂等/对账、报告内容签核与生产生命周期资格 |"),
    ("P6 WP01～WP05 代码及定向回归已交付，WP06 统一治理矩阵仍开放。",
     "P6 同候选工程入口已通过，WP06 真实业务与生产资格仍开放。"),
    ("勾选不表示全部退出硬门通过：生命周期矩阵统一核验、真实 L2/L3 适配器及全部审计证据同候选冻结仍开放。",
     "勾选不表示生产或真实业务退出硬门通过：真实 L2/L3 适配器、供应商幂等/对账、报告内容签核和生产生命周期仍开放；工程矩阵与审计证据已随上述新候选统一核验。"),
]
partial("ROADMAP.md", lambda text: apply_replacements(text, roadmap_replacements))
entry = f"| [P6 正式独立延迟门与新候选工程验收](./2026-10-22-p6-formal-latency.md) | 工程入口 passed；WP06/生产资格开放 | 新候选 {result['sources_verified']} 项冻结、十组 {result['group_tests_passed']}/{result['group_tests_expected']}、正式延迟及 Windows；{result['hooks']['tests']} 钩子单元、受限登录/原始样本/nonce/重算及拒绝负例 |\n"
partial("docs/implementation/README.md", lambda text: replace_once(text, "|---|---|---|\n", "|---|---|---|\n" + entry))
adr = ROOT / "docs/adr/0057-p6-tool-governance-and-human-approval.md"
with adr.open("a", encoding="utf-8", newline="\n") as stream:
    stream.write(f"\n### 2026-10-22 实施补充：正式延迟门与新候选工程入口通过\n\n正式延迟门绑定候选/nonce、独立进程与固定用例；OS 排他锁由实际 pytest 子进程持有，功能组也串行执行。status 校验 JUnit/退出码和原始字节摘要，再独立核对每操作 50 个正整数纳秒样本、受限实际登录、权限及 nearest-rank 汇总；最新失败/中断不能继承旧通过。\n\n实现后新冻结 {result['sources_verified']} 项，新候选十组 {result['group_tests_passed']}/{result['group_tests_expected']}、独立延迟与实际 Windows 门通过，统一工程入口 passed；精确结果及准备失败边界见[实施记录](../implementation/2026-10-22-p6-formal-latency.md)。旧候选保持原样，未移植回执。没有生产 SLA/历史改善声明，真实业务适配、内容签核和生产生命周期继续开放，WP06/P6 不关闭。\n")
subprocess.check_call(["git", "add", "--", "docs/implementation/2026-10-22-p6-formal-latency.md", "docs/adr/0057-p6-tool-governance-and-human-approval.md"], cwd=ROOT)
# 全局 *.log 忽略规则不适用于已逐文件检查的本轮公开证据白名单。
subprocess.check_call(["git", "add", "-f", "--", "docs/review/2026-10-22-p6-formal-latency-evidence"], cwd=ROOT)
