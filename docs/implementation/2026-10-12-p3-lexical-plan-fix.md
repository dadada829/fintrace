# P3 词法计划退化修复：代码与实测准备

本轮按交接推进词法查询计划退化修复。用户要求先完成代码及回归，再解决工程账号环境，实测通过后提交。**修复及普通工程身份的真实对照已完成：360/360 调用成功，84/84 查询的候选/文本/分值/严格顺序相等，180/180 修复调用强制 custom 且不增加 generic，语料前后守卫通过。** 默认仍为 ts_rank；50 ms 词法门、正式三轮及 P3 验收保持开放。

## 修复与回归

| 项 | 结论 | 关键改动 / 回归 |
| --- | --- | --- |
| 第六次转 generic | 真实驱动修复通过 | 180/180 修复调用 custom 计数增长且 generic 不增长；默认对照 160/180 调用执行 generic |
| 设置影响其他查询 | 成功路径立即恢复 | auto、force_generic_plan、force_custom_plan 三种原设置逐一恢复；空输入和非法范围不设置 |
| 查询错误与取消 | 原错误保留 | DBAPIError / CancelledError 不向坏事务追加清理 SQL，由事务结束或驱动断连清除 LOCAL；其他错误尝试恢复，恢复再失败则记录警告 |
| 清理错误伪成功 | 已拒绝 | 成功查询的设置恢复失败使该调用失败 |
| 检索契约 | SQL 骨架及 v3 保持 | 增加独立设置/恢复 SQL，不改 tsquery、过滤、Top-K、ts_rank、score 映射或严格排序 |
| 实测工具 | 真实运行完成 | 已封存 60 条 Dev 请求的 84 个词法输入，360/360 成功；独立复计分母/分位数与逐输入有序摘要相等 |

设计和成本见 [ADR-0037](../adr/0037-p3-lexical-custom-plan.md)。计划单测模拟驱动控制流，不代替 PostgreSQL 实际 prepared plan 计数。

负责人工作区 Python 3.13.12：聚焦 **157 通过、0 失败**，完整单元 **3,102 通过、0 失败、108 个集成测试未执行**；全局 Ruff 通过，**436 文件**格式检查通过，词法和六脚本共 **7 文件 Mypy 通过**。测试各有 1 条第三方 StarletteDeprecationWarning；Mypy 提示未使用 tests 配置段。

工程目录独立 Python 3.11.16：相同聚焦 **157 通过**，Ruff、**436 文件**格式、**7 文件 Mypy**及离线依赖锁通过。完整单元最终 **3,102 通过、0 失败、108 未执行**。首轮 **3,098 通过、4 失败、108 未执行**，失败均来自工程副本缺少历史 P2 的原件/参考证据；按已批准的 P2 manifest 和审计摘要恢复明确引用的资产后，相关 **41 项通过**，完整复测也通过。两轮原始日志保留，不把输入恢复签成生产提取修复或 P2 正式兼容验收。

这些工程目录检查仍由 WYH\wyh30 启动，不充当工程用户令牌或权限边界证明。

原始离线质量结果见 [首轮及失败包索引](./2026-10-12-p3-lexical-plan-fix-evidence/offline-quality-v1-index.json)、[工程环境最终复测及恢复收据索引](./2026-10-12-p3-lexical-plan-fix-evidence/offline-quality-v2-index.json)；本轮实际工程源码摘要见 [七文件索引](./2026-10-12-p3-lexical-plan-fix-evidence/executed-source-index.json)。

## 工程环境

`D:\fintrace-engineering` 已从 `293bc92` 快进到交接提交 `965cfba`，同步本轮尚未提交的实现/测试。按 committed archive 索引恢复公开 binding、60 条历史请求、manifest/chunks 和 24 份已见 Train/Dev 原件，共 **96 个公开文件**，逐文件校验 SHA256。历史 P2 单元所需资产另按其冻结 manifest/审计恢复，不执行生产评分或追加消费事件。

独立解释器、虚拟环境、uv 缓存均位于工程目录。跨 C/D 盘的默认 uv 缓存曾报 os error 17，已通过工程自己的 UV_CACHE_DIR 和 UV_PYTHON_INSTALL_DIR 解决；离线锁检查实际退出 0。公开 runtime.env 仅配置已登记的 fintrace_eval_v4_readonly，未复制 writer 条目。未读取工程用户私钥或私有 P3 Holdout 内容。

恢复收据位于 `D:\fintrace-engineering\backend\var\p3-engineering-restoration-v1`；engineering_token_execution_verified=false。文件恢复不等于身份切换。

用户首启截图暴露 Windows PowerShell 5.1 对无 BOM UTF-8 中文的解析失败。本轮启动器已改为 UTF-8 BOM，并用 **Windows PowerShell 5.1.26100.9444** 验证：**解析错误 0**；首启未到 Python 或数据库阶段。

## 工程身份实测

结果目录 `D:\fintrace-engineering\backend\var\p3-lexical-plan-probe-20261012-215836`，实际身份 `wyh\fintrace-engineering`。来源于工程副本 `965cfba` 加本轮七文件修改；七文件与负责人工作区逐字相等。负责人侧并行提交 `7d38eb2` 的私有工具未进入本次工程运行，不按最终 Git 提交时间倒签执行内容。

同一共享只读快照，真实 SQLAlchemy/asyncpg 和原 ORM auto 对照；不读取私有 Holdout，不迁移或重建语料。全部 **360/360** 成功、失败 **0**；逐输入候选/文本/分值/严格顺序精确相等 **84/84**，范围核验 **12,580** 个返回候选、越界 **0**，调用后恢复 auto **360/360**。180/180 scoped_custom 的 custom 计数增加且 generic 增量为 0；auto 对照的 generic 执行 **160/180**。before/after guard 相等，实际工程 SSH 公开元数据助手和公开只读库均正向访问成功。

| 阶段 / 空间 | 每配置样本数 | auto p50 ms | scoped_custom p50 ms | auto p95 ms | scoped_custom p95 ms | 修复后 p95≤50 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 重复 / Narrative | 48 | 83.295 | 27.836 | 1120.536 | 46.133 | 是（工程诊断） |
| 重复 / Table | 48 | 328.628 | 26.729 | 2902.299 | 78.768 | 否 |
| 混合复用 / Narrative | 42 | 102.814 | 29.127 | 1428.510 | 61.432 | 否 |
| 混合复用 / Table | 42 | 342.639 | 25.780 | 2891.717 | 79.981 | 否 |

nearest-rank 分位数用未舍入值判断，表中显示到 0.001 ms。设置并非零成本：历史最慢 JPM 问句在原 auto 确实执行 custom 的两空间各 5 次，中位数 39.706 / 66.213 ms；修复两空间各 8 次为 44.371 / 72.008 ms。样本数及先后不同，这只是成本观测，不作严格因果或全部正常计划无退步的声明。后续优化需兼顾两次设置/恢复往返和规划成本。

语料摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`；候选源码 `a85b24c91a02f07c2fc7b843c8cd3259d9980aa25ac267f1634f0e1d389fbf6b`；评测器 `aadeae70ad5ffee215b1d8b42a9306034358a0453b76256635931c70568648df`；模型配置 `27ed90cfc3fa867fc95175f911f0b44b23c1f42a4f55565f5b669f44d930b4e3`。本轮配置摘要与旧排序轮不同且没有模型调用，不能拼接旧整链成绩。

[最终精确结果](./2026-10-12-p3-lexical-plan-fix-evidence/summary.json)、[独立复计与范围审计](./2026-10-12-p3-lexical-plan-fix-evidence/audit.json)、[逐调用原件索引](./2026-10-12-p3-lexical-plan-fix-evidence/engineering-run-index.json)、[实际完整源码索引](./2026-10-12-p3-lexical-plan-fix-evidence/engineering-source-index.json)。

## 复跑与剩余边界

从 Windows 用户 fintrace-engineering 的 PowerShell 执行：

```powershell
& 'D:\fintrace-engineering\scripts\p3_run_lexical_plan_probe.ps1'
```

入口自动选工程用户自身 SSH 密钥、固定公开只读运行名、新结果目录。运行期间冻结两目录的 backend/app 与 scripts/p3_*.py，after guard 完成前不执行可能暂存/恢复源码的提交钩子。

每空间按历史最慢题加固定题号顺序其余五题，每题八次；再执行全部 84 个输入的混合连接池复用，共 360 调用。每阶段/配置建新池，共享数据库缓冲区不清空；计时包含设置/恢复两次 SQL 往返，不含池获取或审计 SQL。本轮不含模型、原件回读或全链三轮。

逐调用记录真实计划计数、候选精确比较和来源范围。scoped_custom 必须有词法 prepared 记录，custom 计数增长、generic 不增长，退出恢复 auto；候选/文本/分值/顺序及文档/空间均须保持。超时、异常和比较失败保留在样本/分母；guard 失败落 invalid.json，不签有效结果。

工程用户通过 runas 实际执行，密码只在本机输入。首次进入控制台“选择”模式暂停于第一条日志，窗口标题及数据库 ClientRead 定位后按 Esc 恢复；词法计时已在控制台输出前结束。该暂停未排除任何请求。

本阶段只关闭预备计划退化的修复和结果保持验证，正常本地提交后默认不 push。下一步继续降低词法 p95 至 50 ms 预算，再在完整原件等待/真实模型条件下完成三轮每轮至少 100 请求；整链 13,000 ms、校准、P2 810 项生产兼容和全部正式绑定仍待完成。
