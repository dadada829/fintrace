# P3 冻结评测库启动执行记录：独立实例与 G1 schema 门（2026-10-06）

- **状态**：G1 schema 门通过（空库）；**G0～G2 及摄入未开始**，Task 0 仍未闭合。
- **依据**：[启动检查单](./2026-10-06-p3-freeze-bootstrap.md) §二、
  [ADR-0031](../adr/0031-p3-eval-corpus-and-freeze-strategy.md) D1。
- **证据目录**：[2026-10-06-p3-eval-instance-bootstrap-evidence/](./2026-10-06-p3-eval-instance-bootstrap-evidence/)。
- **授权边界**：本轮按检查单推进"目标预检 → 独立实例 → G1"。未摄入任何文档、
  未调用 LLM/embedding、未实现 Phase A 正式工具（Task 0～7）、未触碰 Holdout、
  未改动共享开发库与 P2 历史产物。未 commit / 未 push。

## 一、部署 profile 登记（D1 预检结论）

| 项 | 登记值 | 核验方式 |
|---|---|---|
| 宿主 | 192.168.100.128（CentOS，Docker 26.1.4；SSD 25G 可用 / 内存 3.7G） | SSH 实测 |
| 镜像 | `crpi-…aliyuncs.com/fintrace/fintrace-pg16-fts@sha256:832b8a6a…`（与 [versions.env](../../infra/postgres/versions.env) `registry_digest` 一致；运行容器 image_id=`sha256:cee69fb9…` 与 `final_digest` 一致） | `docker inspect` |
| 容器名 | `fintrace-eval-postgres`（不复用开发 `postgres-16` / compose `fintrace-postgres`） | `docker run` |
| 端口 | 宿主 **15432** → 容器 5432（开发库占 5432，不冲突） | 端口守卫 + `PortBindings` |
| 数据卷 | `fintrace_eval_pgdata`（独立新卷，非 `postgres_data`） | `docker volume create` |
| DB / 角色 | 库 `fintrace_eval`，用户 `fintrace_eval`，UTF8 / `datcollate=C` / `datctype=C`，`POSTGRES_INITDB_ARGS` 与 compose 一致 | 迁移前身份探针 |
| init | `infra/postgres/init/00-extensions.sql` 副本挂载 `:ro`（双侧 sha256 一致；扩展的真正保证仍在 Alembic 迁移） | sha256 比对 |
| 凭证 | VM `/root/fintrace-eval/eval.env`（chmod 600）；本地 DSN 副本 `backend/var/p3-eval/instance.env`（git 忽略）。**凭证不写入任何仓库文档** | 实测 |
| 连接 allowlist | 仅 `192.168.100.128:15432/fintrace_eval`；黑名单含开发目标 `192.168.100.128:5432/postgres` | 门探针强制 |
| 迁移 revision | `20261005_1200_p3_blocks_anchor`（单 head，17 版）；代码基线 HEAD `8886601f…`，`backend/` 范围工作树干净 | `git status` + `alembic heads` |

预检新发现（写实验测，与检查单 §三记载合并理解）：5432 上的共享开发库是普通
`postgres:16.14` 容器（`postgres-16`），compose 的 `fintrace-postgres` 栈当前并未
在 VM 运行；开发库版本注释 16.15 与镜像 tag 16.14 并存，以 `version()` 实测为准
（评测库实测 PostgreSQL 16.15）。

## 二、执行顺序与结果

```text
端口守卫 → init SQL 双侧 hash → eval.env(600) → 独立卷 + 容器 → healthy
        → 迁移前身份探针（allowlist/空库判定）→ alembic upgrade 登记版 revision
        → alembic check（ORM 零漂移）→ 实例门探针 + FTS 门探针 → 词典指纹
```

| 门项（检查单 §二 G1） | 结果 | 证据 |
|---|---|---|
| 迁移前身份核对（非开发目标、空库） | PASS | `pre-migration-identity.json` |
| 17 版迁移按序执行至登记 revision | PASS（`alembic current` = head） | `alembic-upgrade.txt` / `alembic-current.txt` |
| ORM 与 DB 一致（alembic check） | PASS，无待升级操作；含已知 UserWarning "Computed default on chunks.content_tsv cannot be modified"（generated column 的 alembic 已知提示，不构成漂移） | `alembic-check.txt` |
| 扩展指纹 | pg_jieba 1.1.1 / pg_trgm 1.6 / vector 0.8.7 | `fts-gate.txt` |
| 词典指纹 | tsearch_data 五个 jieba 文件逐字节 hash 与 `versions.env` 登记一致；聚合 hash 复算 = `dict_dir_sha256`（32ac6dfa…） | `image-dict-evidence.txt` |
| generated `content_tsv` + GIN + 归一化 golden + 双写拒绝 + UPDATE 重派生 | FTS 门 15/15 PASS（探针行全部回滚） | `fts-gate.txt` |
| blocks.source_anchor 列 + 注释逐字一致、blocks (doc_id, order_index) 索引 | PASS | `eval-instance-gate.txt` |
| vector(1024)（format_type 实测）+ HNSW（vector_cosine_ops, m=16, ef_construction=64） | PASS | `eval-instance-gate.txt` |
| 空库保持（documents/chunks/chunk_embeddings = 0，探针行未残留） | PASS | `eval-instance-gate.txt` |
| 负例：DSN 指向开发目标 | 拒绝并中止（exit 1），不建引擎、不发查询 | `eval-instance-gate-negative.txt` |
| 负例：缺 `FINTRACE_GATE_DATABASE_URL` | 拒跑（exit 2），不回落开发库默认配置 | 同上 |

## 三、执行中修复的探针缺陷（均有回归）

| 缺陷 | 关键改动 | 回归 |
|---|---|---|
| 探针用 PG16 已删除的 `lc_collate`/`lc_ctype` GUC | 改查 `pg_database.datcollate/datctype` | 重跑身份探针 PASS |
| HNSW 检查先删空格再找带空格子串，恒假阴性 | 修正归一化匹配 | 复跑 10/10 PASS（indexdef 为正确 HNSW） |
| 负例控制暴露 allowlist 打 FAIL 标签后仍继续连库 | 拒绝即中止（不建引擎、不发查询） | 负例 exit 1 无连接栈；缺 DSN exit 2 |

首次 psycopg 报错把含密码的 DSN 带进输出，已按"凭证不进日志"纪律**轮换评测库口令**
（DB 内 ALTER ROLE + eval.env 同步更新，全程远端生成不回显）。

## 四、复跑入口

```bash
# G1 实例门（DSN 见 backend/var/p3-eval/instance.env，git 忽略）
FINTRACE_GATE_DATABASE_URL=<评测库 asyncpg DSN> \
  backend/.venv/Scripts/python.exe scripts/p3_eval_instance_gate.py \
  --expect-revision 20261005_1200_p3_blocks_anchor
# FTS 门（golden + 写入一致性）
FINTRACE_GATE_DATABASE_URL=<同上> backend/.venv/Scripts/python.exe scripts/p3_fts_gate_probe.py
```

## 五、剩余阻塞（按检查单 §六写实，Task 0 未闭合）

- D2/D3 补充方案（≥6 份合格未见 + Holdout Structured/Calc 独立真值）未采纳/冻结，
  当前 protocol/gates（预算/分母/切片/错误上限/独立判定）未版本化。
- 新报告来源/许可/家族/暴露清单、评测标注角色未落实。
- 正式 Phase A 工具（gold schema/validator、match 契约、split/seal、manifest、
  guard、ceiling evaluator）未建；本轮新增仅环境门探针 `p3_eval_instance_gate.py`。
- G3 所需的 producer/模型/配置与原始 source、P2 旧产物恢复或重跑兼容方案未定。
- 备份/恢复核验（D6）未做：当前仅有空库实例，"能建"不等于"能恢复"。

下一自然步骤（待授权）：G2 候选 roster 盘点与 Train/Dev 分文档、Task 0 protocol/gates
版本化草案。消费 Holdout 前所有摄入/标注均不得启动。

## 六、后续审查校正与当前边界（2026-10-06）

上文及原始日志保留为本轮部署现场快照。以下校正优先于原有的状态/引用错误，
不修改历史执行证据；复核命令与结果见[新文档审查](../review/2026-10-06-p3-new-docs-review.md)。

| 原表述/位置 | 校正后的结论 | 依据 |
|---|---|---|
| 顶部“G0～G2 未开始” | G1 已完成；G0 当前协议未冻结、G2 roster/split/角色未就绪 | 本文 G1 日志 + Task 0 草案 |
| §二 source_anchor 与 blocks 索引合并引用实例门 | 列及注释由 `eval-instance-gate.txt` 证明；blocks 索引由 `fts-gate.txt` 的 `blocks_index_converged` 证明 | 原日志分别为 10/10、15/15；本次未重跑有写入的 FTS 探针 |
| §五 D2/D3 未采纳、Task 0 草案尚未起草 | D2/D3 八项按[拍板清单](./2026-10-06-p3-d2-d3-decision-checklist.md)已采纳；[Task 0 v0.2 草案](./2026-10-06-p3-task0-protocol-gates-draft.md)已起草、未冻结 | ADR-0031 与上述两份当前文档 |
| 末句“消费前所有摄入/标注不得启动” | split/角色及准备规则冻结后，可由独立准备入口进行私有摄入/标注；正式候选首次读取前持久化消费，输出封存后再评分 | D3-2/D3-3；避免把 Gold 准备与候选执行混为同一步 |
| schema 实例就绪 | 本次 READ ONLY 核验：PG 16.15，revision=`20261005_1200_p3_blocks_anchor`；documents/blocks/chunks/facts/chunk_embeddings 各 0；三项 P3 列及索引在位 | [只读结果](../review/2026-10-06-p3-new-docs-review-evidence/probe-result.json) |
| G1 与访问隔离的边界 | 当前只有 `fintrace_eval` 登记角色，`rolsuper=true`；这是部署角色，不能作只读运行或 Holdout 权限隔离证明 | 同上；读写分离、私有宿主/角色、日志与消费入口仍待落实 |

下一步为 Task 0 必填策略定稿、公开 Train/Dev 的 Task 1 契约/工具准备及 G2 元数据
盘点。正式数据工作仍依赖名单、split、隔离与生产方案；本次审查未摄入、迁移、建角色、
调用模型或提交。
