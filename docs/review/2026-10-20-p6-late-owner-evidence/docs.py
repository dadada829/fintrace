"""只从最终结果生成本轮汇总和进度；保留既有历史快照。"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-20-p6-late-owner-evidence"
EVAL = ROOT / "docs/evaluation/p6/gateway-v1-late-owner-v1"
r = json.loads((WORK / "results.json").read_text(encoding="utf-8"))
assert r["integration_cases"] == 14 and r["new_unit_cases"] == 21
unit = r["mandatory_worktree_unit_cases"]

def text(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8", newline="\n")

text(ROOT / "docs/implementation/2026-10-20-p6-late-owner.md", f'''# P6 存活旧 owner 迟发与接管防重专项

实施时间：2026-10-20 启动，2026-10-21 完成（Asia/Shanghai）；证据目录沿用启动日期。承接[结果记录专项](2026-10-20-p6-result-records.md)，验证 ADR-0057 D5/D11 的存活旧 owner 边界。代码/测试提交 `{r['code_commit'][:7]}`，本地未 push；费用 ¥0、生产未启用，P6 WP06 总验收仍开放。

## 结论与边界

已验证：旧 worker 提交发送意图后暂停，lease 自然到期，新 owner 不能因暂时 `not_found` 补发原动作；旧 worker 恢复后仍可能发送其已经授权的请求，本地结果提交被 fencing 拒绝。后续由新 owner 查询同一调用回执完成结算，或继续保持 unknown 及未确认预留。

本轮未发现需修改业务运行时协议的缺陷。运行时代码只纠正“旧 lease 过期代表旧进程已死亡”的注释，`worker.py` 的 AST 与基线一致；新增实现是独立测试 CLI 和回归。暂停方式为真实 worker 主线程同步阻塞，业务协程与 heartbeat 同时停止，进程仍存活；MCP 传输线程可继续运行。没有直接改数据库 lease owner、到期时间或 fencing 值。

| 场景 | 工具/次数 | 恢复后的实际行为 | 最终工具预算：已花费 / 仍预留 |
|---|---:|---|---|
| 发送意图已提交、尚未发送，先查不到回执 | L2/L3 四工具，各 1 次 | 旧方恢复后发送 1 次，新方原动作发送 0；两次回执查询后 succeeded | 每案 3 / 0 |
| 已收到响应、旧方尚未本地提交 | 四工具，各 1 次 | 新方按回执完成后才恢复旧方；旧方提交被拒，无重复业务发送或结算 | 每案 2 / 0 |
| 供应商回执能力关闭 | 四工具，各 1 次 | 旧方迟发 1 次；新方保持 unknown，原动作和未知查询各留一份预留 | 每案 0 / 2 |
| 首次查不到回执后撤权 | export_report / delete_document，各 1 次 | 已越过 dispatch 边界的旧方仍可迟发；新方权限守卫阻止后续查询，保持 unknown | 每案 1 / 1 |

14 案中成功收敛 8 案、预期 unknown 6 案。每案实际业务发送均为 1 次，新 owner 业务发送为 0；旧 worker 的步骤、账本、审批/许可、资源 pin/效果、资源墓碑、审计、事件和发布指针等 **13 张表**在释放前后快照完全一致，原调用身份保持。未决期间的同效果新请求不能新建 run 或审批：L2 由效果占位拒绝，L3 由活动 pin 更早拒绝；许可发送尝试始终为 1。

假 MCP 的幂等显式关闭。独立负对照验证同一动作连续请求两次确实产生两条供应商记录，避免供应商去重掩盖网关重复发送。这里不声称本地 fencing 能撤销在途请求或保证外部 exactly-once；真实供应商的幂等、远程 fencing 和最终未执行证明仍须逐适配器验证。

## 最终有效验证

| 检查 | 通过 | 失败 / 错误 / 跳过 |
|---|---:|---|
| 真实存活旧 worker 迟发集成 | 14/14 | 0 / 0 / 0 |
| 新增控制边界与供应商负对照单元 | 21/21 | 0 / 0 / 0 |
| 提交钩子当前工作区仓库单元 | {unit:,}/{unit:,} | 0 / 0 / 0 |
| Ruff / format | 各 4 个文件 | 0 / 0 / 0 |
| mypy | 3 个源文件（脚本按项目约定不在类型检查范围） | 0 / 0 / 0 |

新增 21 项单元包含在钩子总数中，不重复相加；钩子分母含既有未提交的 P3 测试，不表述为干净发布包。集成第一项和未受断言修订影响的 import_document 成功项复用，同候选剩余十二项单独运行，逐项来源列于 [results.json](../review/2026-10-20-p6-late-owner-evidence/results.json)。先前矩阵、进程终止、百组秘密等保持原历史作用域，本轮不重跑或叠加这些分母。

探针复用自有 schema/完整业务表/审计函数和零模型能力守卫；控制文件绑定当前 run 和随机 nonce，拒绝陈旧控制目录、错误释放及超时。仅接受预登记的两个暂停窗口和四种高风险假工具。Windows 失败清理覆盖 venv launcher 与实际 Python worker 的进程树，关闭并回收管道。工作流 TaskGroup 中只有 LeaseLostError 可被识别为预期失权；混合未知异常仍失败，探针安装的诊断包装始终恢复。

原始试跑中对独立 run 重规划预算、pin/效果表快照字段、TaskGroup 失权异常和 L3 提前拒绝类型的夹具修订均保留日志，未计入最终通过数。第三方 TestClient 弃用告警保持原样。

证据：[逐案 CSV](../evaluation/p6/gateway-v1-late-owner-v1/cases.csv)、[复跑入口与原始日志](../review/2026-10-20-p6-late-owner-evidence/README.md)、[源文件及依赖摘要](../review/2026-10-20-p6-late-owner-evidence/candidate.json)。原始文件按 SHA256 封存，P3 既有改动未纳入本轮提交。

## 下一步

推进实际应用/锚定身份的操作系统与数据库权限隔离，再补完整决策竞态、性能基线及全部证据的同候选统一冻结。真实 L2/L3 适配器、不可变报告内容签核和逐供应商幂等/对账证明仍开放；本专项不关闭 P6。
''')
text(EVAL / "README.md", '''# P6 存活旧 owner 迟发专项

14 个真实独立 worker 场景：四工具 × 暂无回执/已有响应/无回执能力，另含 L2/L3 各一个撤权场景。假供应商幂等关闭，主线程与 heartbeat 一起暂停，lease 自然过期后接管。

[逐案结果](cases.csv)和[清单](manifest.json)包含身份、旧 worker PID、前后 fencing、发送/写入及预算；完整结论见[实施记录](../../../implementation/2026-10-20-p6-late-owner.md)。这不是全部 WP06 统一冻结。
''')
text(RAW / "README.md", '''# P6 存活旧 owner 迟发原始证据

最终结果与边界见[实现记录](../../implementation/2026-10-20-p6-late-owner.md)。`candidate.json` 绑定四个源文件和依赖；`source/` 保留对应源码。`results.json` 指定十四项有效 JUnit 来源，`probe-v4/`、`remaining-v1/`、`remaining-v2/` 保存实际逐案事件、PID、指纹、前后 fencing、查询答案及预算。

本轮仅使用受控 P5 输入和独立假 MCP，不计作财务 gold。暂停的是实际独立 worker 主线程和同一事件循环中的 heartbeat；进程存活。每案在本地数据库自然 lease 接管后才释放，业务结果仍由实际 P4/P6 事务处理，不模拟失权异常或重置 lease。诊断包装只记录真实 LeaseLostError。

`probe-v1/v2/v3.*` 和 `remaining-v1.xml` 中失败的 L3 期望是历史夹具修订，不计入最终分母；`probe-v4.xml` 一项、`remaining-v1.xml` 中 import_document 一项及 `remaining-v2.xml` 十二项构成最终 14 项。`unit-v2.xml` 二十项控制边界与 `negative-control.xml` 一项真实 MCP 重复请求对照组成新增 21 项。`unit-hook.xml` 及 `code-commit-hook.log` 是实际强制钩子结果。

在 backend 目录设置 `PYTHONUTF8=1`、`PYTHONPATH` 为仓库根，然后执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_late_owner_probe.py
.venv/Scripts/python.exe -m pytest tests/test_p6_late_owner_integration.py -m integration
```

`P6_ACCEPTANCE_EVIDENCE_DIR` 指定逐项 JSON 目录（相对于 backend）。独立 CLI 为 `scripts/p6_late_owner_probe.py`，参数见 `--help`，只接受 P6 随机 schema；它复用原 schema、业务表、审计函数及零模型守卫。`seal.py` 从实际 XML/JSON 去重汇总；SHA256 索引排除自身。费用 ¥0，未启用生产或修改操作系统策略。
''')

def replace(path, old, new):
    value = path.read_text(encoding="utf-8")
    assert value.count(old) == 1, (path, old)
    text(path, value.replace(old, new))

todo = ROOT / "TODO.md"
replace(todo, "| P6 | 流程审批、矩阵/终止及百组秘密/无回执专项已验；WP06 开放 | [最新结果记录专项](docs/implementation/2026-10-20-p6-result-records.md)；实际权限隔离、迟发 owner、完整冻结及真实 L2/L3 接入仍开放 |", "| P6 | 主要工程专项已验；WP06 完整统一验收开放 | [最新存活旧 owner 专项](docs/implementation/2026-10-20-p6-late-owner.md)；实际权限隔离、完整竞态/性能、统一冻结及真实 L2/L3 接入仍开放 |")
replace(todo, "百组秘密/大结果与四工具无回执恢复专项已验，下一阶段补暂停旧 owner 迟发和实际权限隔离，再完成同候选统一冻结。", "百组结果/无回执和存活旧 owner 迟发专项已验，下一阶段补实际身份权限隔离和完整竞态/性能基线，再完成同候选统一冻结。")
replace(todo, "仍需实际权限隔离、迟发 owner、完整竞态/性能及审计证据的统一冻结", "另有存活旧 owner 迟发专项，仍需实际权限隔离、完整竞态/性能及全部审计证据的统一冻结")
replace(todo, "- [ ] P6 真实业务接入：", f"- [x] P6 存活旧 owner 专项：[14 项集成与 21 项新增单元](docs/implementation/2026-10-20-p6-late-owner.md)通过，假供应商幂等关闭；新 owner 原动作发送 0、旧方本地写入 0，8 案成功/6 案预期 unknown，13 表快照一致；当前工作区钩子单元 {unit:,} 项通过。\n- [ ] P6 真实业务接入：")
roadmap = ROOT / "ROADMAP.md"
replace(roadmap, "勾选不表示全部退出硬门通过：实际权限隔离、暂停旧 owner 迟发、完整竞态/性能、真实 L2/L3\n适配器及同候选统一冻结仍开放。", "[存活旧 owner 专项](docs/implementation/2026-10-20-p6-late-owner.md)另验 14 案，假供应商幂等关闭，\n新 owner 不补发原动作、旧方结算被 fencing 拒绝；8 案成功/6 案预期 unknown。\n勾选不表示全部退出硬门通过：实际权限隔离、完整竞态/性能、真实 L2/L3 适配器及同候选\n统一冻结仍开放。")
replace(ROOT / "docs/implementation/README.md", "| [P6 结果最小记录与无回执恢复]", f"| [P6 存活旧 owner 迟发与接管防重](./2026-10-20-p6-late-owner.md) | 十四项真实进程专项通过；WP06 开放 | 主线程与 heartbeat 暂停、自然 lease 接管、供应商幂等关闭；旧方写入/新方重发均 0，8 成功/6 预期 unknown；21 新增单元与 {unit:,} 钩子单元通过 |\n| [P6 结果最小记录与无回执恢复]")
adr = ROOT / "docs/adr/0057-p6-tool-governance-and-human-approval.md"
text(adr, adr.read_text(encoding="utf-8") + '''
### 2026-10-21 实施补充：存活旧 owner 迟发专项

按 D5/D11 增加独立零模型进程探针：在发送意图提交后/实际 RPC 前或收到响应后同步
阻塞 worker 主线程，使业务协程与 heartbeat 一起停止，进程保持存活。只接受 P6 自有
随机 schema、两个预登记窗口和四个假高风险工具，复用完整命名空间及零模型守卫。
控制文件绑定当前 run 和随机 nonce，防止旧控制文件误释放；异常仅接受真实失权分组。

在假供应商幂等关闭的条件下，临时 not_found 不能解除 unknown 或触发新 owner 补发；
旧方随后仍可能执行先前已经授权的事务外请求，但其本地结算被 fencing 拒绝。撤权阻止
后续尝试，不声称撤回已越过持久 dispatch 边界的发送；无回执时保持原动作与未知查询
的预留。十四案、供应商负对照及精确边界见[实施记录](../implementation/2026-10-20-p6-late-owner.md)。
本轮补齐存活迟发工程专项，实际身份权限隔离、完整竞态/性能及全部硬门统一冻结仍开放。
''')
rows = [{"path":p.relative_to(RAW).as_posix(), "bytes":p.stat().st_size, "sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(RAW.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.json"]
text(RAW / "SHA256SUMS.json", json.dumps({"files":rows}, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"sealed_files":len(rows), "unit_tests":unit}, ensure_ascii=False))
