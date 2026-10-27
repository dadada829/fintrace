# 上传自动处理与问答开发接线

- 日期：2026-10-27（Asia/Shanghai）。
- 基线：`3251a06`；范围为交接第 4 节，U1／U2 及 U3 问答开发，不改变 P5 资格或正式质量门。
- 当前交付：独立索引作业、持久事件／恢复、自动策略、处理汇总、上传页、服务端文档授权、带原文引用的问答和共同费用闸门已实现。真实供应商验收执行中，尚不以开发检查代替 U3 退出。
- 契约：[upload-processing-v1／upload-answer-v1](2026-10-27-upload-processing-contract.md)。

## 实现与验证

| 内容 | 实现结果 | 本次证据 |
| --- | --- | --- |
| U1：默认与作业 | 解析事务同时登记索引和事实；独立执行、数据库领取、事件和 owner 检查；重复上传复用、仅补缺失向量 | 并发、重复、部分失败、重启、中断、主体待确认、预算暂停、版本漂移与供应商成功后写库失败反例通过 |
| U2：页面与异常流程 | `/upload`；文件上传、五项状态、主体确认、独立重试及指定旧文档补建；缺口、零事实和 no_data 可见 | HTTP 状态汇总和主体／费用状态检查通过；浏览器真实操作验收仍在执行 |
| U3：问答开发 | 复用事实／确定性计算／合格表格与原文水合；文字只选择绑定的原文证据，不生成无来源结论；服务端检查文档权限 | 数字的期间、范围、币种、倍率、no_data 和引用检查通过；其他身份访问文档、事件、事实、检索和问答被拒绝 |
| 费用 | 独立索引与查询共用总预算锁；外联前持久预留；超时、中断和写库失败保留已知／未知费用 | 预算不足时网络调用为零；已知用量与预留可回查；同文档／整体／输入容量／调用次数边界触发 |

本次定向检查 **34／34 通过＝21 离线＋13 真库**，失败 0、错误 0、跳过 0，耗时 **102.82 秒**。唯一告警为现有 Starlette／httpx 弃用提示。精确结果见 [JUnit](../review/2026-10-27-upload-processing-evidence/targeted-tests.xml)。受影响十个产品模块的类型检查通过；代码格式和提交门禁以本阶段实际命令结果补充，不把既有 72／8 或 86／26 当作本次验收。

复跑入口（只使用本批显式资源，不回落默认库）：

```powershell
$env:FINTRACE_UPLOAD_INDEX_RESOURCES = (Resolve-Path backend/var/upload-processing-20261027/resources.json).Path
& backend/.venv/Scripts/python.exe -m pytest -c backend/pyproject.toml backend/tests/test_upload_index_contracts.py backend/tests/test_upload_product_contracts.py backend/tests/test_upload_index_integration.py backend/tests/test_upload_product_integration.py -m 'integration or not integration'
```

## 真实验收与部署边界

开发定向／首轮试跑库 `fintrace_upload_index_f9303774e781` 与最终候选库 `fintrace_upload_index_f20f2ca9edcf` 已完成迁移；应用使用独立受限 writer，回查使用只读 reader。开发凭据在 `backend/var/upload-processing-20261027/resources.json`，最终候选凭据在其 `final/resources.json`，均不进入 Git。测试随机 schema 与实际应用 public 数据分开，历史验收库未写入。

首轮在问答前停止，保留于证据目录的 `pre-normalization/`；随后将新源文件统一 LF，并为最终字节候选登记新库。首轮付费问答及模型调用为 0，不拼接两批成绩。

用户已批准 CVX HTML、RBRK PDF、OKTA 合订本、最多 6 次问答、自动重试 0、共同硬上限 ¥5。计价来源和处理身份先登记于 [验收计划](../review/2026-10-27-upload-processing-evidence/acceptance-plan.json)。真实结果另行封存，不在执行前填入成功数字。

执行入口：`scripts/upload_processing_prepare.py` 仅创建新批资源；`scripts/upload_processing_acceptance.py prepare|serve|run|readback` 使用显式本批身份。`run` 是实际外联及写库入口，不能当只读检查反复执行。浏览器探针为 `scripts/upload_processing_browser.py`。

仓库默认自动索引／事实开关仍关闭；独立产品实例通过 SHA 绑定的访问清单、登记价格和预算显式启用。不全库补建，不更换在线向量模型，不升级旧事实／报告核验，不改 Gold／画像／M4/M5；生产启用另验。
