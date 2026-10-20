"""从最终 XML/JSON 结果写本轮汇总，不覆盖旧验收记录。"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-20-p6-records-evidence"
EVAL = ROOT / "docs/evaluation/p6/gateway-v1-result-records-v1"
REPORT = ROOT / "docs/implementation/2026-10-20-p6-result-records.md"
result = json.loads((WORK / "results.json").read_text(encoding="utf-8"))
assert result["fixture_groups"] == 100 and result["scoped_integration_unique_cases"] == 48
commit = result["code_commit"][:7]
unit = result["mandatory_unit_cases"]

def text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")

text(REPORT, f'''# P6 结果最小记录、百组秘密夹具与无回执恢复

实施日期：2026-10-20（Asia/Shanghai）。承接[矩阵与进程专项](2026-10-20-p6-matrix-crash.md)，落实 ADR-0057 D7 的结果存储要求。本轮代码提交 `{commit}`，本地保存、未 push；生产未启用，费用 ¥0，WP06 总验收仍开放。

## 复现与修复

| 发现 | 结论 | 关键改动与回归 |
|---|---|---|
| F-01 原始结果/回执可保存明文密码 | 已修复 | P6 在持久化前脱敏；凭据命名空间继承到叶子，覆盖 URL 凭据、编码查询键和含密钥的对象键；百组实际数据库扫描 |
| F-02 合法 float 响应误走动作参数散列 | 已修复 | 结果采用允许有限 float 的 `receipt_json`；动作参数的禁止 float 身份协议保持；小数正例及 NaN/Infinity/NUL/代理符负例 |
| F-03 只有预览截断，步骤与回执仍可复制大正文 | 已修复 | 大结果进入既有不可变产物表；步骤/治理表保存受控引用及内容摘要，治理回执只保留身份、预留引用及合法时间，不复制查询历史；审计失败同事务回滚 |
| F-04 查询元数据与深度边界 | 已补齐 | 原回执先验证身份及实际用量；无效元数据只保存失败标记。超深结果显式待核对，不裁掉业务内容后成功；已核实的查询费用仍结算 |

真实基线探针读取 Git `1a99d26` 网关代码，仅在随机测试 schema 和假 MCP 中运行：成功调用的步骤结果 **30,221 字节**、治理回执 **16,427 字节**，两处均含夹具明文秘密，受管工具产物为 **0**，仅预览被截断。原密码泄漏和 float 结算失败的独立失败输出也已保留；见[基线实际结果](../review/2026-10-20-p6-records-evidence/baseline-large-observed.json)。

## 最终有效结果

| 检查 | 最终通过 | 失败 / 错误 / 跳过 |
|---|---:|---|
| 25 种凭据形态 × 4 条持久路径 | 100/100 组（4 个 pytest 用例） | 0 / 0 / 0 |
| 新增边界与投影单元 | {result['new_unit_cases']}/{result['new_unit_cases']} | 0 / 0 / 0 |
| 无回执能力的真实进程恢复 | 4/4 | 0 / 0 / 0 |
| 本轮唯一集成检查（去重） | 48/48 | 0 / 0 / 0 |
| 必须执行的提交钩子仓库单元 | {unit:,}/{unit:,} | 0 / 0 / 0 |
| Ruff / format / mypy | 各 8 个文件 | 0 / 0 / 0 |

48 项集成包含百组夹具的四个路径用例，以及四个无回执进程用例，不再与表中分项相加。新增单元使用相同夹具做纯函数检查，也包含在提交钩子的总数中；钩子数字来自当前工作区，含既有未提交 P3 测试，不能称为干净发布包的验收分母。

百组分为 L0 直返、L2 审批后直返、L3 丢响应后查回执、L2 查询已结算但父结算失败后的缓存回放，各 25 组。{result['managed_artifact_groups']} 组使用受管大产物；数据库步骤、治理表、产物、审计及持久 SSE 事件和公开工具查询中的夹具明文秘密均为 0。金额、计量、小数和允许深度内的业务内容保持，缓存回放没有第二次查询收费或业务发送。夹具输入和模拟供应商日记中的假秘密是测试源，不属于应用记录泄漏分母。

四个无回执用例覆盖 `export_report`、`import_document`、`delete_document`、`purge_run_data`。每案在响应后终止独立 worker，等待 lease 自然到期后由更高 fencing token 接管；连续恢复三次，业务发送始终 1 次、查询尝试 1 次、最终 `unknown`，工具预算已花费 0、仍预留 2，资源 pin 保留；重新审批不能洗掉未确认状态。

结果单份脱敏 JSON 上限 512 KiB，内联上限 8 KiB，嵌套深度上限 32；传输仍受现有 MCP 消息限制。大产物与结算在同一 fenced 事务，摘要对应脱敏业务内容；读取时校验 run/step、产物身份、摘要及字节数。未提供任意文件路径或远程 URI 解析入口，旧记录未回写清理。

## 候选和证据

这是按影响范围进行的工程增量验证。查询投影收紧后，受影响的 50 组与查询恢复回归已补测；直返 50 组不经过该分支而复用。末次深度守卫补测直返/查询的允许深度与超限边界；百组树均未达到边界，既有成功项不重复累计。逐用例选择及去重规则在 [results.json](../review/2026-10-20-p6-records-evidence/results.json)，八个最终源文件和运行时/依赖摘要在 [candidate.json](../review/2026-10-20-p6-records-evidence/candidate.json)。

本轮另验 16 个 API/工作流矩阵单元和三个终止窗口代表例，不将它们写成重跑全部 40 格或 30 次。此前专项保留其历史作用域。原始失败、测试断言修订和中间类型检查结果独立保留，未替换成最终成功输出。首次仓库单元钩子因 Windows 10055 套接字资源错误中断；连接创建探针与原失败点恢复后完整重跑钩子，未改系统设置或测试选择，失败日志另存。第三方 TestClient 弃用告警及 mypy 配置提示仍在日志中。

- [百组分项 CSV](../evaluation/p6/gateway-v1-result-records-v1/fixtures.csv)、[无回执 CSV](../evaluation/p6/gateway-v1-result-records-v1/no-receipt.csv)。
- [复跑命令、原始日志和封存索引](../review/2026-10-20-p6-records-evidence/README.md)。

## 仍开放

WP06 的全部硬门尚未在同一冻结候选统一完成：实际应用/锚定身份的操作系统与数据库权限隔离、暂停但仍存活的旧 owner 迟发、完整决策竞态、性能基线和审计证据统一冻结仍需推进。真实 L2/L3 适配器、不可变报告内容签核以及逐供应商幂等/对账证明也仍开放。下一步优先补暂停旧 owner 的迟发边界，再推进实际身份权限隔离。
''')

text(EVAL / "README.md", '''# P6 结果最小记录专项

100 组受控凭据/结果夹具，25 种形态 × 四条持久路径；不计作金融 gold。

- [完整分项](fixtures.csv)：每组含 run/call 身份、产物数量、秘密泄漏、工具预算及实际原始证据路径。
- [无回执进程恢复](no-receipt.csv)：四个 L2/L3 假工具，原动作与查询的预留都保持。
- [清单](manifest.json)及[最终说明](../../../implementation/2026-10-20-p6-result-records.md)。

原始证据按实际候选与路径选择，重复运行不累计为新夹具。本专项不关闭 WP06 总验收。
''')

text(RAW / "README.md", '''# P6 结果记录与无回执恢复原始证据

最终结论见[实现记录](../../implementation/2026-10-20-p6-result-records.md)。`results.json` 逐测试指定有效 XML 来源，`candidate.json` 绑定八个最终源文件和运行时/依赖；源文件副本在 `source/`。

有效百组为 `records-v1/records-direct-*.json` 的 50 组及 `records-query-v2/records-*.json` 的 50 组。v1 查询记录仅保留历史，不叠加进最终分母。无回执四案在 `no-receipt-v1/`；无效原用量、深度边界、审计失败回滚和恢复代表例各有对应 JSON。`unit-hook.xml` 与 `code-commit-hook.log` 是本次实际提交钩子输出。

`baseline_large_probe.py` 从 Git `1a99d26` 只加载旧版网关，使用当前受控假服务产生大响应，在随机 schema 实测旧记录缺口。它不回退共享库或修改工作区源文件。`before*.xml/log`、`unit-scope-v1.*`、中间检查和深度修订前的结果是历史，不计入最终通过数。

从仓库根设置 `PYTHONUTF8=1`，在 backend 使用 `.venv/Scripts/python.exe`，并把仓库根加入 `PYTHONPATH`。复跑主入口：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_result_records.py
.venv/Scripts/python.exe -m pytest tests/test_p6_result_records_integration.py tests/test_p6_no_receipt_process_integration.py -m integration
.venv/Scripts/python.exe -m pytest tests/test_p6_workflow_integration.py -m integration
.venv/Scripts/python.exe -m pytest tests/test_p6_call_matrix_integration.py tests/test_p6_process_crash_integration.py -m integration -k 'api or workflow or trial-01'
```

实际分组包括：`records-v1.xml` 选择直返两项；查询修订后执行 `records-query-v2.xml` 的两个查询路径及无效原用量负例；`recovery-final.xml` 补受影响恢复；`deep-final-v2.xml` 验深度正负例和查询已知费用。原始同名日志保留完整命令输出。设置 `P6_ACCEPTANCE_EVIDENCE_DIR` 可生成逐组 JSON，目录相对于 backend。

这里只运行随机 `p6_test_<uuid>` schema、受控输入、独立假 MCP 和探针；不访问 P3 冻结语料/Holdout、不调用收费模型、不真实外发/删除。操作者/供应商真实身份权限隔离未由本专项替代。

`prepare_evidence.py` 从实际 XML/JSON 生成去重清单；`SHA256SUMS.json` 按原始字节封存，排除索引自身。所有旧失败与中间结果保留，Markdown 只汇总最终有效指标。
''')

def replace(path, old, new):
    current = path.read_text(encoding="utf-8")
    assert current.count(old) == 1, (path, old)
    text(path, current.replace(old, new))

todo = ROOT / "TODO.md"
replace(todo, "| P6 | 流程内审批、40 格矩阵和 30 次终止专项已验；WP06 总验收开放 | [矩阵与终止专项](docs/implementation/2026-10-20-p6-matrix-crash.md)；100 组秘密夹具、实际权限隔离、无回执/迟发 owner、完整冻结及真实 L2/L3 接入仍开放 |", "| P6 | 流程审批、矩阵/终止及百组秘密/无回执专项已验；WP06 开放 | [最新结果记录专项](docs/implementation/2026-10-20-p6-result-records.md)；实际权限隔离、迟发 owner、完整冻结及真实 L2/L3 接入仍开放 |")
replace(todo, "本轮四十格矩阵与三十次 P6 终止专项已验，下一阶段补百组秘密/大结果夹具及无回执等恢复边界。", "百组秘密/大结果与四工具无回执恢复专项已验，下一阶段补暂停旧 owner 迟发和实际权限隔离，再完成同候选统一冻结。")
replace(todo, "40 个具名矩阵单元和三窗口各十次终止已有本轮专项，仍需 100 组嵌套凭据/大结果、实际权限隔离、无回执/迟发 owner、完整竞态/性能及审计证据的统一冻结", "40 个矩阵单元、三窗口各十次终止、100 组嵌套凭据/大结果和四工具无回执恢复均有专项，仍需实际权限隔离、迟发 owner、完整竞态/性能及审计证据的统一冻结")
replace(todo, "- [ ] P6 真实业务接入：", f"- [x] P6 结果记录专项：[100 组夹具与无回执恢复](docs/implementation/2026-10-20-p6-result-records.md)通过，应用记录明文秘密 0；8 KiB 内联/512 KiB 受管产物、回执最小化及合法小数响应已修，123 项新增单元、48 项去重集成和 {unit:,} 项钩子单元通过；四工具真实终止后各三次恢复保持 unknown，原动作与查询的未知预算不释放。\n- [ ] P6 真实业务接入：")
roadmap = ROOT / "ROADMAP.md"
replace(roadmap, "盲重发为零。勾选不表示所有退出硬门已经通过：100 组秘密夹具、实际权限隔离、无回执/迟发 owner、\n完整竞态/性能、真实 L2/L3 适配器及同候选统一冻结仍开放。", "盲重发为零。[结果最小记录专项](docs/implementation/2026-10-20-p6-result-records.md)另完成\n100 组凭据/大结果夹具及四工具无回执真实进程恢复，应用记录明文泄漏为零，未知预留保持。\n勾选不表示全部退出硬门通过：实际权限隔离、暂停旧 owner 迟发、完整竞态/性能、真实 L2/L3\n适配器及同候选统一冻结仍开放。")
index = ROOT / "docs/implementation/README.md"
replace(index, "| [P6 具名矩阵与真实进程终止]", f"| [P6 结果最小记录与无回执恢复](./2026-10-20-p6-result-records.md) | 百组夹具及四工具进程恢复通过；WP06 开放 | 明文泄漏 0、受管大产物及最小回执；123 新增单元、48 去重集成、{unit:,} 钩子单元；完整冻结及实际权限隔离仍开放 |\n| [P6 具名矩阵与真实进程终止]")
adr = ROOT / "docs/adr/0057-p6-tool-governance-and-human-approval.md"
text(adr, adr.read_text(encoding="utf-8") + '''
### 2026-10-20 实施补充：D7 结果最小记录与无回执恢复

工具结果在持久化前使用 P6 严格投影，凭据容器的敏感性继承到叶子；既有通用配置快照
脱敏契约不变。合法有限小数采用结果序列化协议，动作参数身份仍拒绝 float。脱敏业务内容
超过 8 KiB 时写入既有不可变产物表的 `p6-tool-result` 命名空间，单产物最多 512 KiB；
步骤和治理表保留受控引用及摘要，读取校验 run/step 归属、内容摘要和字节数。摘要对应
实际保留的脱敏业务内容，治理回执不复制供应商扩展或整份查询历史；未回写历史记录。

查询返回的原调用身份和用量在缓存前校验，协议外壳不再经过通用深度裁剪。业务树超过
32 层或字节限制时显式保持待核对，不以裁掉业务内容换取成功；查询自身费用已核实时
仍结算。产物、预算和终态使用既有 fenced 事务，无回执则保留原调用与未知查询的预留。

百组实际存储扫描、四工具真实终止及连续恢复和精确范围见
[实施与结果](../implementation/2026-10-20-p6-result-records.md)。本轮推进 D7/D11 的工程专项，
不替代实际身份权限隔离、迟发 owner、完整竞态/性能或全部硬门同候选统一冻结。
''')

hashes = [{"path": p.relative_to(RAW).as_posix(), "bytes": p.stat().st_size,
           "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
          for p in sorted(RAW.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.json"]
text(RAW / "SHA256SUMS.json", json.dumps({"files": hashes}, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"report": str(REPORT), "sealed_files": len(hashes), "code_commit": commit,
                  "unit_tests": unit}, ensure_ascii=False))
