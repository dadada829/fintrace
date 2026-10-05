# P3-1 环境指纹探针记录（2026-10-04）

> 对象：`scripts/p3_env_fingerprint_probe.py`（新，单连接；DDL 仅事务内生效后整体回滚，
> 除只读计数外不改变数据库持久状态）。
> 用途：[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md) 采纳后动作第 1 步
> （先验证扩展适配与候选生成/查询表达式，再落唯一 FTS 迁移）的实测输入。

## 运行记录

| 日期 | 目标 | 一句话结论 |
|---|---|---|
| 2026-10-04 | 开发库（直连，`EnvSettings().database_url`） | 满足 ADR-0030 方案 A 的数据库能力前提：PG 16.15 + pg_jieba 1.1.1 + jiebacfg 就位，`to_tsvector(regconfig,text)` 为 immutable，generated column + GIN 查询实测可用；存量 11,586 片与 2026-09-22 盘点一致 |

## 1. 环境指纹（实测）

| 项 | 实测值 |
|---|---|
| PostgreSQL | 16.15（Debian 16.15-1.pgdg13+2），x86_64-pc-linux-gnu |
| 编码 / collate / ctype | UTF8 / en_US.utf8 / en_US.utf8 |
| 扩展 | `pg_jieba 1.1.1`（schema=public）、`vector 0.8.6`（schema=public）、`pg_trgm 1.6`、`plpgsql 1.0` |
| jieba text search configuration | `jiebacfg`（parser=jieba）、`jiebahmm`、`jiebamp`、`jiebaqry`，均在 public |

`to_tsvector(regconfig, text)` 的 `pg_proc.provolatile = 'i'`（immutable）——generated column 路线的前提成立。

## 2. 归一化函数 golden 输入输出（候选 `ft_norm_numbers_v1`，规则定稿前实测）

| 输入 | 输出 token |
|---|---|
| `416,161` | `416161` |
| `1,234,567.89` | `1234567 89`（整数/小数分 token，不拼接） |
| `(13,676)` | `13676`（括号负数：符号不进词项） |
| `-0.24%` | `0 24`（负号/百分号不进词项） |
| `116.10亿元` | `10 116` |
| `2024年12月31日` | `12 2024 31`（日期按 jieba 既有切分归一） |
| `归属于母公司股东的净利润 2,345.67 万元，同比增长 -12.5%` | `12 2345 5 67` |
| `Total cash and cash equivalents 3,000,000` | `3000000` |
| `。，、（）` / 空串 | 空（不产生全库匹配词项） |

符号/百分号/中文量级不作为独立词项是**有意决策**：辅助词项只服务召回，符号区分是 Facts 层的职责；该边界随 golden 版本化冻结。

## 3. generated column / GIN 实测（事务内，验证后回滚）

候选表达式 `to_tsvector('jiebacfg'::regconfig, text) || to_tsvector('pg_catalog.simple'::regconfig, ft_norm_numbers_v1(text))` 的实测形态：

```text
'营业收入 416,161 百万元' → '营业' '收入' '416' '161' '416161' '百万元' + 空白占位 token
'Total revenue 2024'      → 'total' 'revenue' '2024' + 空白占位 token
'毛利率下降 1,234,567.89 元' → '毛利率' '下降' '234' '567.89' '1234567' '89' '元' + 空白占位 token
```

- GIN 匹配：`to_tsquery('simple','416161')` → 命中；`to_tsquery('jiebacfg','营业收入')` → 命中；`'1234567 & 89'` → 命中；无关键词 `zzzz` → 空（无全库污染）；
- 空白 `' '` token 仍存在于 tsvector（2026-09-22 已知形态，读侧过滤或接受，不影响匹配语义）；
- 向生成列直接 INSERT 值被数据库拒绝（双写防线有效）。

## 4. 存量盘点（回填估算输入，只读）

`chunks total=11586`（text=4280 / row=6471 / intro=835），`docs=6`，`text_bytes=4,365,140`。
与 2026-09-22 探针盘点的 11,586 一致——**计数无漂移**；迁移执行前仍需重新盘点并记录实际行数
（ADR-0030 要求不以历史盘点代替迁移前盘点）。

## 5. 边界与未决项

- 本机无 docker：镜像构建定义（`infra/postgres/`）另行落盘，构建与**镜像 digest / 扩展源版本 / 词典文件级指纹**需在 CI 或有 docker 的环境采集后回填；
- 本次未对开发库执行任何持久变更；正式迁移验证必须用隔离库（ADR-0030 验证计划：干净库 + 存量副本），
  不得对共享开发库直接 `alembic upgrade`；
- 派生规则（归一化函数 v1）的 golden 以此实测为基础定稿，随迁移写入并由 golden 测试钉死。

复跑：`cd backend && .venv/Scripts/python.exe ../scripts/p3_env_fingerprint_probe.py`
