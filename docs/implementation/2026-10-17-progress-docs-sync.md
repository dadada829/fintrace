# 当前进度文档全面同步

- 日期：2026-10-17 开始整理，2026-10-18 完成同步（Asia/Shanghai）；文件名保留任务起始日期。
- 范围：按用户要求更新 ROADMAP/TODO 中过期状态，并同步 README/ARCHITECTURE 的当前入口、运行状态及模板语义。只改文档；没有重跑业务测试、在线数据库验收、模型请求、部署、提交或推送。
- 依据：当前源码/迁移、实际 Git 历史、已采纳 ADR-0047/0052/0053/0054、P3 基础交付与最新 P4 封存证据。P5 ADR-0055 仍为提案，未将方案自动标成已采纳或已实现。

## 更新结果

| 过期描述 | 同步后的当前结论 |
|---|---|
| 当前入口堆积历史“下一步”，彼此矛盾 | ROADMAP 保留阶段状态/目标/门；TODO 集中当前任务。旧过程从当前任务中移出，完整原稿仍可追溯 |
| P3 业务验收未开始、只完成早期管线 | 基础模块已交付，公开测量/排序对照/校准与修复已执行；严格 P3 仍未关闭 |
| custom→generic、公开来源/绑定、首次 A/B 仍待做 | 已完成范围勾选，最终同候选性能/兼容/正式资格继续保留 |
| 13 秒仍按当前阻断门、全量 pro/三轮为下一步 | 按协议 v2 单列报告目标；基础优先与新增有界费用政策取代旧执行安排，其余硬门不改 |
| 私有生产/复核全部未做、宿主仍无隔离 | 按负责人核对及宿主隔离记录更新已完成范围；最终绑定、收据、CentOS Boundary 和密封仍开放 |
| P4 标题/任务仍强制 LangGraph 或全部未勾选 | 原生 PG＋asyncio 已实现，已有工程矩阵/活动 SSE/API 证据；真实供应商和收费全链仍开放 |
| 数据库中断/暂停测试仍是当前阻断 | 后续工程验收已完成；历史暂停不再占当前任务入口 |
| SSE 是未来功能，Redis 通知已交付 | run SSE 与活动断点已验；PG 轮询为当前行为，Redis 唤醒暂缓，UI/背压不在该关闭范围 |
| Gmail 待连接/待发送 | 询证已发送并回读，仓库未归档正式供应商答复 |
| P4～P8 合在一个“规划中” | 分别列出 P4 工程状态、P5 已自审提案及 P6～P8 阶段未实施边界 |
| P7 从零补 run_steps、模板表 | 复用现有步骤/事件/账本和模板注册，另建所需回放/成本读模型，不机械重复建表 |
| Run 混有 PAUSED/WAITING_APPROVAL/REPLANNING/DEGRADED | 架构对齐实际 RunStatus；挂起/重规划属 workflow，unknown 属 step/call，degraded 属报告业务覆盖 |
| resume 接口直接抢 lease、恢复读取 active 模板 | worker 负责 lease/CAS/对账；resume 不是授权；每次运行使用冻结模板快照 |
| 早期工期总计仍像当前交付承诺 | 明确为历史投入估算，P5 等剩余范围按数据/首链实际结果重估 |
| P1/P2 的旧技术阻塞与关闭项混在当前待办 | 保持 P0/P1/P2 年度核心正式关闭；季度/港股/附注、旧数据和长尾优化单独保留 |

## 原待办迁移与历史保留

本次清理前 TODO 的每个顶层未勾选任务都登记在[原待办清单](2026-10-17-progress-docs-sync/original-open-items.json)；其逐项保留、拆分、合并或转为执行约定的去向见[迁移映射](2026-10-17-progress-docs-sync/open-item-mapping.json)。已完成的子项没有抹掉仍未完成的复合任务；没有新证据的长尾优化继续开放。

原始字节快照及摘要见 [before-manifest.json](2026-10-17-progress-docs-sync/before-manifest.json)，包含 [ROADMAP](2026-10-17-progress-docs-sync/before/ROADMAP.md)、[TODO](2026-10-17-progress-docs-sync/before/TODO.md)、[README](2026-10-17-progress-docs-sync/before/README.md)、[ARCHITECTURE](2026-10-17-progress-docs-sync/before/ARCHITECTURE.md)。这些快照按原字节保留，其中相对链接应按原仓库根路径解释；正式历史交付文档和失败结果未重写。

历史链接继续兼容：P4 原 LangGraph 标题锚点仍可定位到当前原生编排阶段；旧 P1 TODO 锚点指向关闭/维护记录。当前入口不再要求读者将多条历史“最新”自行拼接。

## 验证及边界

验证限于本地文档/源码/封存证据：检查所有当前文档本地链接和锚点、原稿摘要、原待办映射覆盖、当前运行候选摘要、配置/模型字段及 Git 合入关系。数值字典通过只读 Python 调用实际返回 83 项；这不是财务业务测试。

本次最终检查见 [verification.json](2026-10-17-progress-docs-sync/verification.json)，源码/封存证据核对见 [source-facts.json](2026-10-17-progress-docs-sync/source-facts.json)，四份主文档相对任务开始时的修订见 [changes.diff](2026-10-17-progress-docs-sync/changes.diff)。原 TODO 26 个未完成项全部有迁移去向，原稿四份摘要保持，P4 冻结候选的运行文件无变化；这些检查不等同于重新运行封存测试。

P4 的原 XML/JSON 与候选清单只作为其封存日期/候选的工程证据读取，不产生新的数据库连接或“当前全仓测试通过”结论。原 P0 表格标成关闭时快照，后续 P3/P4 不同范围的数字不相加。P5 源码目录/业务表尚未实施，提案状态保持。

本次没有降低任何既有质量通过线，也没有关闭供应商、私有资格或扩展数据缺口。当前下一步统一见 [TODO](../../TODO.md)，总体状态见 [ROADMAP](../../ROADMAP.md)。
