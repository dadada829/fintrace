# P4 验收期间的最新 P3 v4 数据库保护核验

2026-10-17。用户确认 v4 是最新库，本轮当前目标固定为
`192.168.100.128:15432/fintrace_eval_20261011_v4`，角色为 `fintrace_eval_v4_readonly`。
此前四个版本的入口探测保持为历史记录，本轮内容审计仅针对最新 v4。

**本轮通过：v4 的 17 张表、public/fts 定义及环境依赖，在零付费 OQ9 验收前后完全一致。**
历史冻结的 13 张语料表和 7 组依赖也全部匹配。
[机器汇总](../review/2026-10-17-p4-p3-v4-protection/summary.json)。

## 保护范围与实际数据

P3 通过独立只读进程采集；P4 的账本和随机测试 schema 位于 `192.168.100.128:5432/postgres`。
审计读取 `backend/var/p3-eval-v4/runtime.env` 的已登记读角色，不向 P4 worker 提供 P3 写账号。
容器身份通过工程账号调用现有白名单元数据助手取得；不使用 root SSH。

实际执行顺序：

```text
v4 只读前快照 + 历史冻结核对
    -> 固定 24 个 OQ9 进程终止/恢复场景
    -> v4 只读后快照 + 完整内容比较
```

两次均发现 `public`、`fts` 命名空间；public 实际 17 张表，共 **1,531,974 行**。
以下数量来自本轮全表扫描，不再引用历史数量代替当前观测。

| 表 | 当前行数 | 历史冻结对照 |
|---|---:|---|
| documents | 24 | 一致 |
| pages | 3,431 | 一致 |
| blocks | 61,209 | 一致 |
| tables | 6,947 | 一致 |
| table_cells | 1,300,169 | 一致 |
| chunks | 72,630 | 一致 |
| chunk_embeddings | 72,630 | 一致 |
| entities | 24 | 一致 |
| metric_dict | 83 | 一致 |
| facts | 2,670 | 一致 |
| fact_gaps | 12,012 | 一致 |
| xbrl_facts | 0 | 一致 |
| concept_map | 0 | 一致 |
| ingest_jobs | 24 | 本轮新增前后基线 |
| ingest_events | 120 | 本轮新增前后基线 |
| dynamic_config | 0 | 本轮新增前后基线 |
| alembic_version | 1 | 本轮新增前后基线；版本匹配登记 |

迁移版本为 `20261011_0200_p3_drop_dup_idx`。
历史对照采用 [v4 CorpusManifest](../review/2026-10-12-p3-corpus-manifest-evidence/manifest.json)，
先校验其文件摘要、内容摘要和运行身份，再逐表核验行数与内容摘要。
原清单没有覆盖四张控制表及完整 public/fts 定义，不能追溯宣称这些项目自历史日期起未变化；
本轮已为它们建立实际验收前后的完整比较基线。

schema 定义覆盖既有八组查询：关系、列/默认值、索引、约束、函数、枚举、触发器和视图。
另外核对服务器/编码/排序规则、扩展版本、FTS 函数定义、生成列表达式、文本搜索配置、
索引及容器 ID/image/mount/端口信息。历史七组依赖全部一致。
这是一组明确范围的数据库与部署元数据观测，未访问私有 Holdout，未读取本地 PDF 原件作新验收。

## 新增审计工具

[p4_oq9_p3_protection.py](../../scripts/p4_oq9_p3_protection.py) 固定最新 v4 登记，
连接前核验完整地址、数据库及读角色；连接使用默认只读及 repeatable-read 只读事务。
管理特权、CREATE、表写权限、RLS、外部表、迁移不符或不可完整读取均拒绝。

真实 v4 的单元格表超过原运行快照工具的扫描上限。本轮新增独立审计协议
`p4-protected-p3-snapshot-v1`，每表最多 2,000,000 行；超限报错，不截断后当作完整表。
数据库内逐行计算 SHA-256 并按 C 排序，通过服务端游标分批返回摘要，客户端增量计算：

- 历史 P3 的有序摘要 JSON 数组 hash，精确保留重复行。
- 既有 P4 的换行摘要＋行数 hash，真实 PG 回归验证其与原始全行 JSON 算法一致。

不向本机传输全部正文/向量，也不在 Python 内保存完整行摘要列表。
工具输出独占创建，比较失败仍保存本次真实快照；前快照字节被改写会在远程访问前拒绝。
新协议产物用于保护审计，业务检索仍需独立登记的业务/验收副本。
本轮没有修改原业务运行代码或放宽检索动作连接 eval 库的限制。

## 最终验证

| 项目 | 最终实际结果 | 证据 |
|---|---|---|
| 历史语料内容 | 13/13 表行数与全行内容摘要一致 | [前快照结果](../review/2026-10-17-p4-p3-v4-protection/before/manifest.json) |
| 历史环境依赖 | 7/7 组一致 | [后快照结果](../review/2026-10-17-p4-p3-v4-protection/after/manifest.json) |
| OQ9 实际进程终止验收 | 24/24 符合预期，含 4 个应保留 unknown 的场景；266.05 秒 | [矩阵报告](../review/2026-10-17-p4-p3-v4-protection/oq9-crash/report.md) |
| 当前 v4 前后比较 | 17/17 表内容、public/fts 定义和环境依赖一致；两份快照原字节完全一致 | [前快照](../review/2026-10-17-p4-p3-v4-protection/before/snapshot.json)、[后快照](../review/2026-10-17-p4-p3-v4-protection/after/snapshot.json) |
| 聚焦单元 | 70 passed、0 failed/errors/skipped；含新增审计用例 14 项 | [日志](../review/2026-10-17-p4-p3-v4-protection/unit-final.log)、[XML](../review/2026-10-17-p4-p3-v4-protection/unit-final.xml) |
| 新增真实 PG 回归 | 1 passed、0 failed/errors/skipped；仅操作自有随机 schema | [日志](../review/2026-10-17-p4-p3-v4-protection/integration.log)、[XML](../review/2026-10-17-p4-p3-v4-protection/integration.xml) |
| 静态检查 | Ruff 通过；3 文件格式通过；新工具 mypy 1 源文件通过 | [lint](../review/2026-10-17-p4-p3-v4-protection/ruff-final.log)、[格式](../review/2026-10-17-p4-p3-v4-protection/format-final.log)、[类型](../review/2026-10-17-p4-p3-v4-protection/mypy.log) |
| 同候选与清理 | 188 份运行源码验收前后摘要不变；随机 schema/角色均已清理，独立 worker/HTTP 服务无遗留 | [源码核验](../review/2026-10-17-p4-p3-v4-protection/runtime-source-after.json)、[清理核验](../review/2026-10-17-p4-p3-v4-protection/cleanup.json) |

新增用例验证空表/重复行、非法或乱序摘要、扫描超限、同数量内容变化、依赖漂移、
控制表变化、基线被改写及写角色拒绝；PG 回归包含中文、引用符、NULL、重复行及特殊浮点值。
既有 Starlette/httpx 弃用告警保留；未重跑全项目单元、全项目 mypy 或旧四窗口矩阵。

## 当前关闭范围与后续

已完成“**最新 v4 在本次零付费 OQ9 验收前后未漂移**”这项核验。
两次快照证明观测点一致；它们不提供连续审计，也不证明本轮未访问对象的状态。
P3 质量、校准、未见集资格仍沿用原阶段结果，本轮不重新签署。

P4-A 整体收尾仍需 [供应商准备记录](2026-10-17-p4-supplier-and-p3-readiness.md) 中的
真实计费总量硬上界、用量/错误收费协议和取得授权后的有界真实回执试验。
业务检索副本的实际 manifest/只读 DSN 与部署接线验收也仍待完成；当前检索与生产工作流默认配置保持。
本轮模型调用 0，未 commit、未 push。

复跑时使用新目录，先保存前快照、运行 OQ9，再比较后快照。下列 key 是工程账号现有入口：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
& backend/.venv/Scripts/python.exe scripts/p4_oq9_p3_protection.py --out docs/review/p4-v4-rerun/before --ssh-key C:/Users/wyh30/.ssh/fintrace_vm
& backend/.venv/Scripts/python.exe scripts/p4_oq9_acceptance.py --out docs/review/p4-v4-rerun/oq9-crash
& backend/.venv/Scripts/python.exe scripts/p4_oq9_p3_protection.py --out docs/review/p4-v4-rerun/after --compare docs/review/p4-v4-rerun/before --ssh-key C:/Users/wyh30/.ssh/fintrace_vm
```

每条命令均须退出 0 后再执行下一条；任一失败保留证据并停止，不切换历史库或写账号重试。
