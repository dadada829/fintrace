# P3 F-01 协议预检修复（2026-10-09）

**F-01 已修复并通过回归。** 版本范围为 `3bf4d49` 上的本次工作树改动；用户已有修改保留，未 commit/push。

| 发现 | 结论 | 关键改动 | 回归测试 |
|---|---|---|---|
| F-01：删除验收门/绑定或填写非法摘要仍能通过预检 | 已修复 | 宽泛字典改为严格嵌套模型；各级字段必填，拒绝未知字段；八项绑定允许显式 null，但正式预检逐项阻断；采纳/P2/绑定摘要使用 SHA256 契约；同步生成 schema | 原审查失败样例、空门、缺键/嵌套缺键、拼错绑定、非法摘要、预算/比例/类别异常、正向完整声明、真实草案及生成器兼容 |

CLI 现在区分非法输入（退出 1）、尚未就绪（退出 2）、声明完整（退出 0）；非法输入仅输出错误类型，不回显输入或 traceback。
声明完整不等于已核验实库、正式采纳成立或业务验收通过；`formal_acceptance` 始终为 false。

## 最终验证结果

| 检查 | 最终结果 |
|---|---|
| 全量默认单元回归 | 2117 passed、0 failed、0 skipped；105 integration deselected；exit 0 |
| Ruff check / format | 通过；332 个文件格式符合要求 |
| mypy | 220 个源文件，0 错误 |
| 依赖锁 | `uv lock --project backend --check --offline` 通过 |
| 原审查探针 | 严格模型拒绝，不能再得到空阻断列表 |
| 真实草案 CLI | protocol_incomplete、exit 2；12 个采纳/绑定阻断项保留 |
| schema / 生成器兼容 | schema 与模型逐字一致；公开 pilot 生成的协议与现有草案内容一致 |
| 既有文件保护 | 1155 个既有文件字节无漂移；HEAD 未变 |

测试保留 1 条既有 Starlette/httpx 弃用告警。数据库集成及合并覆盖率本轮未执行；本次修复只涉及离线协议工具、schema 和测试，不连接 DB/模型，不读取或消费 Holdout。
现有协议 JSON、采纳状态、预算值、来源清单、P2 标签/审批/消费历史及历史验收结果均未改写。

## 证据与复跑

- [全量精确摘要](2026-10-09-p3-f01-protocol-fix-evidence/unit-summary.json)、[原始测试输出](2026-10-09-p3-f01-protocol-fix-evidence/all-unit-tests.log)。
- [探针/schema/保护核验](2026-10-09-p3-f01-protocol-fix-evidence/verification.json)、[真实草案 CLI](2026-10-09-p3-f01-protocol-fix-evidence/protocol-draft-cli.json)。
- [候选文件摘要](2026-10-09-p3-f01-protocol-fix-evidence/candidate-files.json)、[保护基线](2026-10-09-p3-f01-protocol-fix-evidence/baseline-protected.json)。

在项目根目录复跑探针：

```powershell
.\backend\.venv\Scripts\python.exe docs/implementation/2026-10-09-p3-f01-protocol-fix-evidence/verify.py
.\backend\.venv\Scripts\python.exe scripts/p3_protocol_contract.py docs/evaluation/p3/lexical-ab-gates-v1.json --require-bindings
```

第二条仍应退出 2。定向测试（在 backend 目录）：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_p3_protocol_contract.py tests/test_p3_gold_contract.py -o addopts= -q -p no:cacheprovider
```

全量回归的完整命令与工作目录保存在精确摘要中。
