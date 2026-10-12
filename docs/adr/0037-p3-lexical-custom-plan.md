# ADR-0037：词法调用期间限定自定义预备计划

状态：依据用户授权实现，工程身份实库对照通过（2026-10-12）。360/360 成功、84/84 输入的严格有序结果相等，180/180 修复调用 custom 增长且 generic 不增长。用户要求“先完成修复代码和回归测试，再解决工程账号的实测环境；实测通过后提交阶段成果”。50 ms 性能门仍未通过。

## 背景

[既存真实驱动诊断](../implementation/2026-10-12-p3-public-rank.md)已复现原 ORM 查询第六次转为 generic plan 后耗时跃升。只计算一次 tsquery 的查询重写在默认直接计划中更慢，不能据强制 generic 的改善替换全部生产查询。

## 决策

保留现有查询骨架、v3 候选规则及 ts_rank。词法调用先以单独的 MATERIALIZED CTE 保存原 plan_cache_mode，并通过 set_config(..., true) 限定为 force_custom_plan；检索完成后恢复原值。设置只在当前事务有效，不调整引擎、连接池、全局数据库配置或其他通道的默认计划策略。

该设置 CTE 不参与检索 SQL。文档和空间过滤、Top-K、score 结果映射及 score DESC / chunk_id ASC 顺序保持。空输入和非法文档范围在设置之前退出。

数据库错误使事务失败、asyncpg 取消使连接失效时，保留原错误并由调用方结束事务或驱动断连恢复 LOCAL 设置，不向坏事务追加清理 SQL。不提交或回滚调用方的事务。其他 Python 错误尝试恢复；清理再失败时记录 lexical_plan_restore_failed 并保留原错误。正常路径恢复失败则该调用失败。

## 理由

[PostgreSQL 16 计划配置](https://www.postgresql.org/docs/16/runtime-config-query.html)说明 plan_cache_mode 在执行预备计划时生效；[SET LOCAL 语义](https://www.postgresql.org/docs/16/sql-set.html)限定设置到当前事务。SQLAlchemy/asyncpg 的[预备语句缓存](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#prepared-statement-cache)属于连接级缓存，关闭整个缓存会扩大本次修复范围。

## 备选方案

| 方案 | 为什么未选 |
| --- | --- |
| 全连接 force_custom_plan | 影响结构化和向量等其他查询，超出词法退化修复的范围 |
| 禁用整个 asyncpg 预备缓存 | 增加其他 SQL 的准备成本，仍需验证驱动语义 |
| MATERIALIZED query_once 重写检索 | 既存默认计划实测更慢，当前缺少多问句证明 |
| 仅 SET LOCAL，不立即恢复 | 直接调用者可能继续在同一事务执行其他 SQL，设置范围过大 |
| SQL 内嵌 set_config | 设置发生在执行期，不能保证当前检索语句的计划选择受其影响 |

## 代价

每次非空词法查询增加设置、恢复两次 SQL 往返，并承担 custom plan 的规划成本。此次代码和单测只证明控制流与接口保持；是否减少真实延迟、是否满足 50 ms 门，仍以普通工程身份的公开多问句实测和后续三轮全链测试为准。

实际工程多问句运行见 [结果记录](../implementation/2026-10-12-p3-lexical-plan-fix.md)：重复 Narrative/Table p95 从 1120.536/2902.299 降至 46.133/78.768 ms，全部 Dev 混合复用从 1428.510/2891.717 降至 61.432/79.981 ms。原本执行 custom 的两空间也观测到设置成本；来源和排序保持，性能验收继续开放。

## 触发重新评估的条件

候选、分值、严格顺序或来源范围变化，实际 prepared plan 计数未证明 custom，默认计划较好的题出现显著退步，设置恢复失败，或完整词法 p95 仍超过预算时，重新评估查询形状与往返成本。保留原默认计划对照与失败包，不改写既存成绩或正式验收协议。
