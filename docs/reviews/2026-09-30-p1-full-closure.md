# 2026-09-30 P1 整体验收与关闭状态

**结论：同源 C-v6 的全部退出门已通过；用户确认 40 表标签后复验退出 0，Phase 1 已整体验收关闭。**

用户已授权实现和修复，并明确回复“确认 完成p1整体的关闭”，尚未授权 commit/push。承接[上一轮代码验收](./2026-09-30-p1-code-acceptance.md)，保留全部失败和标注修订记录。人工标签依据本次用户确认单独冻结，原候选包、来源和通过线未改变。

生产候选 SHA-256：`00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1`（`8ca3257` + 未提交工作树）。指纹覆盖 `backend/app`、迁移、`pyproject.toml`、`uv.lock` 与 `config.yaml`；评测输入、脚本和环境另行记录。最终代码、核心集复验、全量 PDF、HTTP、迁移与三轮基线使用该候选。

## 运行记录

| 日期/UTC | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-30 | `8ca3257` + P1 已验收代码修复 | 按 ROADMAP P1/ADR-0015/ADR-0027 继续整体关闭 | 初始进行中；原现场页首另存 |
| 2026-09-30T07:26:54+00:00 | 8ca3257 + 本轮迭代 | [依赖：为 OCR 可选扩展生成冻结锁](#run-001) | 退出 2；原始输出保留 |
| 2026-09-30T07:29:23+00:00 | 8ca3257 + 本轮迭代 | [依赖：同盘缓存下重跑 OCR 与上传依赖锁](#run-002) | 通过 |
| 2026-09-30T07:32:25+00:00 | 8ca3257 + 本轮迭代 | [依赖：独立 P1 环境冻结安装 dev 与 OCR](#run-003) | 通过 |
| 2026-09-30T07:43:41+00:00 | 8ca3257 + 本轮迭代 | [实现检查：摄取入口与 OCR 定向静态规则](#run-004) | 退出 1；原始输出保留 |
| 2026-09-30T07:43:42+00:00 | 8ca3257 + 本轮迭代 | [实现检查：摄取入口与 OCR 格式化](#run-005) | 通过 |
| 2026-09-30T07:44:18+00:00 | 8ca3257 + 本轮迭代 | [实现检查：全仓静态与格式检查](#run-006) | 通过 |
| 2026-09-30T07:44:17+00:00 | 8ca3257 + 本轮迭代 | [实现检查：全仓静态规则与类型检查](#run-007) | 退出 1；原始输出保留 |
| 2026-09-30T07:45:18+00:00 | 8ca3257 + 本轮迭代 | [实现检查：指定独立 P1 环境的类型检查](#run-008) | 退出 1；原始输出保留 |
| 2026-09-30T07:47:12+00:00 | 8ca3257 + 本轮迭代 | [迁移：新摄取 schema 离线 SQL](#run-009) | 退出 4294967295；原始输出保留 |
| 2026-09-30T07:49:33+00:00 | 8ca3257 + 本轮迭代 | [迁移：单一 head 下新摄取 schema 离线 SQL](#run-010) | 通过 |
| 2026-09-30T07:49:35+00:00 | 8ca3257 + 本轮迭代 | [实现检查：修正适配接口后的类型检查](#run-011) | 通过 |
| 2026-09-30T07:51:18+00:00 | 8ca3257 + 本轮迭代 | [迁移：隔离 schema 升级、降级、再升级及回滚](#run-012) | 通过 |
| 2026-09-30T07:55:28+00:00 | 8ca3257 + 本轮迭代 | [实现回归：真实 HTTP、SSE、幂等、向量续跑与来源输入防线](#run-013) | 退出 1；原始输出保留 |
| 2026-09-30T07:56:16+00:00 | 8ca3257 + 本轮迭代 | [实现回归：修正隔离 schema 的 public 可见性后重跑](#run-014) | 通过 |
| 2026-09-30T08:10:20+00:00 | 8ca3257 + 本轮迭代 | [页级进度与现存向量水位：静态检查](#run-015) | 退出 1；原始输出保留 |
| 2026-09-30T08:10:20+00:00 | 8ca3257 + 本轮迭代 | [冻结未见文档来源，不调用生产解析器](#run-016) | 通过 |
| 2026-09-30T08:15:00+00:00 | 8ca3257 + 本轮迭代 | [准备原页派生输入与逐表人审候选包](#run-017) | 退出 1；原始输出保留 |
| 2026-09-30T08:15:38+00:00 | 8ca3257 + 本轮迭代 | [页级进度代码：类型检查](#run-018) | 通过 |
| 2026-09-30T08:16:03+00:00 | 8ca3257 + 本轮迭代 | [按已验证的增量迁移升级开发库](#run-019) | 通过 |
| 2026-09-30T08:15:38+00:00 | 8ca3257 + 本轮迭代 | [扩展财务附注原页以准备足额人审候选](#run-020) | 通过 |
| 2026-09-30T08:17:03+00:00 | 8ca3257 + 本轮迭代 | [视觉核对排除误识别正文：重新准备财务表候选](#run-021) | 退出 1；原始输出保留 |
| 2026-09-30T08:21:32+00:00 | 8ca3257 + 本轮迭代 | [覆盖三份报告的完整表候选，标签仍待人审](#run-022) | 退出 1；原始输出保留 |
| 2026-09-30T08:23:27+00:00 | 8ca3257 + 本轮迭代 | [完成三份真实报告的足额人审候选与扫描输入封存](#run-023) | 通过 |
| 2026-09-30T08:24:49+00:00 | 8ca3257 + 本轮迭代 | [真实 Uvicorn 上传三类文档、终止进程后恢复、SSE 与幂等](#run-024) | 退出 1；原始输出保留 |
| 2026-09-30T08:27:05+00:00 | 8ca3257 + 本轮迭代 | [补齐续表各原页截图，保留已封存上传输入字节](#run-025) | 通过 |
| 2026-09-30T08:29:20+00:00 | 8ca3257 + 本轮迭代 | [原页词坐标核对候选切词形态，尚未作为人工 gold](#run-026) | 通过 |
| 2026-09-30T08:27:06+00:00 | 8ca3257 + 本轮迭代 | [修正回读字段后复跑真实 HTTP 全链路](#run-027) | 通过 |
| 2026-09-30T08:33:34+00:00 | 8ca3257 + 本轮迭代 | [按原页形态修正健康候选，加入原词碎裂证据](#run-028) | 通过 |
| 2026-09-30T08:36:38+00:00 | 8ca3257 + 本轮迭代 | [更新后的候选原页切词核对](#run-029) | 通过 |
| 2026-09-30T08:36:38+00:00 | 8ca3257 + 本轮迭代 | [上传、OCR、原词碎裂及原有 PDF/续表回归](#run-030) | 退出 1；原始输出保留 |
| 2026-09-30T08:38:15+00:00 | 8ca3257 + 本轮迭代 | [修正 Windows pytest 超长参数 ID 后回归](#run-031) | 通过 |
| 2026-09-30T08:42:03+00:00 | 8ca3257 + 本轮迭代 | [独立 DOM 来源标注并冻结 p1-core-v1，未使用生产分类器](#run-032) | 退出 1；原始输出保留 |
| 2026-09-30T08:42:51+00:00 | 8ca3257 + 本轮迭代 | [从原申报上下文确认报告期与官方来源 URL，冻结统一清单](#run-033) | 通过 |
| 2026-09-30T08:46:53+00:00 | 8ca3257 + 本轮迭代 | [统一冻结集：逐来源表定位、分层表头与 PDF 闸门候选验收](#run-034) | 退出 1；原始输出保留 |
| 2026-09-30T08:47:40+00:00 | 8ca3257 + 本轮迭代 | [统一冻结集正式计分；缺失表头计入失败分母](#run-035) | 退出 1；原始输出保留 |
| 2026-09-30T08:49:09+00:00 | 8ca3257 + 本轮迭代 | [开发集 MSFT 表头失败原表定位；不据 holdout 调参](#run-036) | 通过 |
| 2026-09-30T08:51:08+00:00 | 8ca3257 + 本轮迭代 | [原始 manifest 保留：纠正 JPM 财务摘要被当主表的独立来源标注错误](#run-037) | 通过 |
| 2026-09-30T08:54:03+00:00 | 8ca3257 + 本轮迭代 | [将 MSFT 空行表头与 GS 利润表真实失败输入保存为离线回归 fixture](#run-038) | 退出 1；原始输出保留 |
| 2026-09-30T08:54:32+00:00 | 8ca3257 + 本轮迭代 | [真实源码截取：使用不冲突的定位方法重跑](#run-039) | 通过 |
| 2026-09-30T08:54:35+00:00 | 8ca3257 + 本轮迭代 | [内部空行、GS 分类、自定义前缀超时边界回归](#run-040) | 退出 1；原始输出保留 |
| 2026-09-30T08:54:35+00:00 | 8ca3257 + 本轮迭代 | [仅开发集修复后复验同一 core 与已消费 holdout，保留首次失败](#run-041) | 退出 1；原始输出保留 |
| 2026-09-30T08:57:11+00:00 | 8ca3257 + 本轮迭代 | [来源核对排除 JPM 财务摘要与母公司报表；所有修订版本保留](#run-042) | 通过 |
| 2026-09-30T08:57:21+00:00 | 8ca3257 + 本轮迭代 | [空白不计语义表头层级，目录否决与超时边界继续生效](#run-043) | 通过 |
| 2026-09-30T08:57:22+00:00 | 8ca3257 + 本轮迭代 | [同源 core：严格主表位置与固定表头分母复验](#run-044) | 退出 2；原始输出保留 |
| 2026-09-30T09:15:43+00:00 | C-v1 | [最终候选 C-v1：完整质量门（锁、静态、单元、真库、覆盖率）](#run-045) | 退出 1；原始输出保留 |
| 2026-09-30T09:17:44+00:00 | C-v2 | [最终候选 C-v2：完整质量门（正确项目目录与100列配置）](#run-046) | 退出 1；原始输出保留 |
| 2026-09-30T09:18:49+00:00 | C-v3 | [最终候选 C-v3：完整质量门（锁、静态、单元、真库、覆盖率）](#run-047) | 通过 |
| 2026-09-30T09:24:55+00:00 | C-v3 | [最终候选 C-v3：真实 HTTP 九份上传、终止进程恢复、SSE、OCR与真实供应商向量落库](#run-048) | 通过 |
| 2026-09-30T09:31:46+00:00 | 8ca3257 + 本轮迭代 | [F-P1-08：真实 PG 复现 SSE 断连取消会话清理（修复前）](#run-049) | 退出 1；原始输出保留 |
| 2026-09-30T09:32:53+00:00 | 8ca3257 + 本轮迭代 | [F-P1-08：SSE 只读事务清理屏蔽断连取消（真实 PG 回归）](#run-050) | 通过 |
| 2026-09-30T09:32:57+00:00 | C-v4 | [C-v4：声明 AnyIO 直接依赖，更新锁且不升级包](#run-051) | 通过 |
| 2026-09-30T09:34:16+00:00 | C-v4 | [最终候选 C-v4：完整质量门（锁、静态、单元、真库、覆盖率）](#run-052) | 退出 1；原始输出保留 |
| 2026-09-30T09:35:13+00:00 | C-v4 | [C-v4.b：冻结核心集与候选 PDF 标签复验（无人工确认返回2）](#run-053) | 退出 2；原始输出保留 |
| 2026-09-30T09:40:10+00:00 | C-v4 | [最终候选 C-v4.b：隔离迁移往返、OCR 来源 CHECK 与回滚](#run-054) | 通过 |
| 2026-09-30T09:40:14+00:00 | C-v4 | [最终候选 C-v4.b：真实数据库与 ORM 迁移一致性](#run-055) | 通过 |
| 2026-09-30T09:35:02+00:00 | C-v4 | [最终候选 C-v4.b：完整质量门（锁、静态、单元、真库、覆盖率）](#run-056) | 通过 |
| 2026-09-30T09:41:47+00:00 | C-v4 | [最终候选 C-v4.b：三份完整 PDF 全源格、全部 chunk、重复摄取及事实回归（事务回滚）](#run-057) | 退出 1；原始输出保留 |
| 2026-09-30T09:45:48+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：完整平安银行 PDF 固定源格回归失败诊断（原分母不变）](#run-058) | 退出 1；原始输出保留 |
| 2026-09-30T09:41:46+00:00 | C-v4 | [最终候选 C-v4.b：真实 HTTP 九份上传、进程恢复、全部 SSE 后缀、断连清理、OCR 与供应商](#run-059) | 通过 |
| 2026-09-30T09:47:47+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：PDF 原始表头边界回归（修复前）](#run-060) | 退出 1；原始输出保留 |
| 2026-09-30T09:48:12+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：按实际 gap 字段回读完整 PDF 源格、表头和期间失败现场](#run-061) | 通过 |
| 2026-09-30T09:50:04+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：HTML 空白与原生 PDF 原行边界分开处理后回归](#run-062) | 退出 4；原始输出保留 |
| 2026-09-30T09:50:59+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：定向表头与续表回归（按实际用例路径复跑）](#run-063) | 退出 4；原始输出保留 |
| 2026-09-30T09:51:02+00:00 | C-v5 | [最终候选 C-v5：冻结集定位、表头、候选 PDF 标签复验](#run-064) | 退出 2；原始输出保留 |
| 2026-09-30T09:51:37+00:00 | 8ca3257 + 本轮迭代 | [F-P1-09：真实 PDF 表头边界、MSFT 表头与目录守卫回归](#run-065) | 通过 |
| 2026-09-30T09:50:07+00:00 | C-v5 | [最终候选 C-v5：三份完整 PDF 全源格、全部 chunk、幂等及事实回归（回滚）](#run-066) | 通过 |
| 2026-09-30T09:55:00+00:00 | C-v5 | [最终候选 C-v5：锁定依赖下冻结同步 dev+OCR（离线）](#run-067) | 通过 |
| 2026-09-30T09:55:49+00:00 | C-v5 | [最终候选 C-v5：完整质量门（锁、静态、单元、强制真库、分支覆盖率）](#run-068) | 通过 |
| 2026-09-30T09:55:50+00:00 | C-v5 | [最终候选 C-v5：真实 HTTP 九份上传、恢复、SSE、断连清理、OCR 与真实供应商](#run-069) | 通过 |
| 2026-09-30T10:02:49+00:00 | C-v5 | [最终候选 C-v5：隔离迁移往返、OCR来源 CHECK 与回滚](#run-070) | 通过 |
| 2026-09-30T10:02:52+00:00 | C-v5 | [最终候选 C-v5：实际数据库与ORM迁移一致性](#run-071) | 通过 |
| 2026-09-30T10:02:38+00:00 | C-v5 | [最终候选 C-v5：SEC十份完整HTML摄取与事实来源回归（回滚，历史库复用单列）](#run-072) | 通过 |
| 2026-09-30T10:11:06+00:00 | C-v5 | [最终候选 C-v5：固定环境串行三轮、每文档独立进程的CPU与原生峰值内存基线](#run-073) | 退出 1；原始输出保留 |
| 2026-09-30T10:26:47+00:00 | 8ca3257 + 本轮迭代 | [F-P1-10：无文字插图 OCR 空输出与低置信拒绝分开（定向回归）](#run-074) | 通过 |
| 2026-09-30T10:26:50+00:00 | 8ca3257 + 本轮迭代 | [F-P1-10：只有图像无可用文本时显式失败且不落空文档（真实 PG）](#run-075) | 通过 |
| 2026-09-30T10:29:37+00:00 | 8ca3257 + 本轮迭代 | [F-P1-10：真实平安完整年报末页图像保留与OCR空输出提示](#run-076) | 通过 |
| 2026-09-30T10:29:45+00:00 | C-v6 | [最终候选 C-v6：完整质量门（锁、静态、单元、强制真库、分支覆盖率）](#run-077) | 退出 1；原始输出保留 |
| 2026-09-30T10:31:17+00:00 | C-v6 | [最终候选 C-v6：冻结定位、表头与待确认PDF标签同源复验](#run-078) | 退出 2；原始输出保留 |
| 2026-09-30T10:29:44+00:00 | C-v6 | [最终候选 C-v6：真实HTTP九份上传、恢复、SSE、断连清理、OCR与供应商](#run-079) | 通过 |
| 2026-09-30T10:31:07+00:00 | C-v6 | [最终候选 C-v6：OCR开启下三份完整PDF全源格、全部chunk、幂等及事实回归](#run-080) | 通过 |
| 2026-09-30T10:30:56+00:00 | C-v6 | [最终候选 C-v6：完整质量门（诊断断言不随-O优化消失，重跑）](#run-081) | 通过 |
| 2026-09-30T10:45:53+00:00 | C-v6 | [最终候选 C-v6：隔离迁移往返、OCR来源 CHECK 与回滚](#run-082) | 通过 |
| 2026-09-30T10:45:56+00:00 | C-v6 | [最终候选 C-v6：实际数据库与ORM迁移一致性](#run-083) | 通过 |
| 2026-09-30T10:45:59+00:00 | C-v6 | [最终候选 C-v6：SEC十份完整HTML摄取与事实来源回归（回滚，历史库复用单列）](#run-084) | 通过 |
| 2026-09-30T10:52:04+00:00 | C-v6 | [最终候选 C-v6：固定环境串行三轮、每文档独立进程的CPU与原生峰值内存基线](#run-085) | 通过 |
| 2026-09-30T11:00:06+00:00 | C-v6 | [最终候选 C-v6：运行台账整理、全部stdout无损分卷与还原校验](#run-086) | 通过 |
| 2026-09-30T11:00:27+00:00 | C-v6 | [最终候选 C-v6：最终证据hash、JSON、P1链接、文件大小与diff自检](#run-087) | 通过 |
| 2026-09-30T11:03:04+00:00 | C-v6 | [最终候选 C-v6：索引与分卷解码说明更新后的文档交付自检](#run-088) | 通过 |
| 2026-09-30T12:59:15+00:00 | C-v6 | [最终候选 C-v6：用户确认40表人工标签，绑定冻结候选hash并保留确认前状态](#run-089) | 通过 |
| 2026-09-30T12:59:17+00:00 | C-v6 | [最终候选 C-v6：人工确认后全部核心退出门复验（固定原分母）](#run-090) | 通过 |
| 2026-09-30T13:06:10+00:00 | C-v6 | [最终候选 C-v6：人工确认后整体关闭证据、冻结环境和阶段状态自检](#run-091) | 通过 |
| 2026-09-30T13:08:59+00:00 | C-v6 | [最终候选 C-v6：架构现状与全部关闭文档同步后的最终自检](#run-092) | 通过 |

## 退出门与最终证据

| 门 | 结果 | 同源证据 |
|---|---|---|
| 工程质量门 | 通过 | 896 单元 + 78 真库集成，合并分支覆盖率 91%；离线锁门、225 文件 Ruff/格式、159 源文件 mypy 通过；真库不能跳过 |
| 冻结集与拆分 | 通过 | 10 SEC HTML + 3 A 股完整 PDF；3/13 原报告 holdout =23.08%；扫描/文本页变体跟随父文档 |
| 主表定位 | 通过 | 30/30 =100%；每文档均 3/3；holdout 首次 9/9 |
| 已分类表头 | 通过 | 88/90 =97.78%（目标 ≥90%）；两个失败仍计入分母 |
| C 类多数值列表头 | 通过 | 811/820 =98.90%（目标 ≥95%）；九个失败仍计入分母 |
| 完整 PDF 来源/落库 | 通过 | 3 份完整报告、785 页、967 表、159,018/159,018 格；原文/数值/页码/bbox/span/ordinal 与行来源一致 |
| 全部 chunk 来源 | 通过 | 9,691/9,691 可解析；表格块 990/990 可解析；三份完整 PDF 重放，六张业务表的增量均 0 |
| 产品入口与恢复 | 通过 | 3 HTML + 3 文本 PDF + 3 扫描 PDF；真实 Uvicorn/HTTP/PG；进程终止恢复 attempt=2；全部合法 SSE 后缀无丢失/重复；断连会话清理通过 |
| 向量化 | 通过 | 真实供应商 6/6 向量落库；真库失败续跑保留已写批次，仅补剩余向量；批量大小 7/32 边界回归 |
| 迁移 | 通过 | 隔离 schema 升级/降级/再升级、OCR CHECK、回滚通过；真实库 `alembic check` 无漂移；开发库仅增量升级 schema |
| 三轮性能 | 通过 | 固定硬件/环境，16 输入 ×3 轮，独立进程串行；P50/P95、每页平均耗时、Windows 原生峰值工作集均有完整记录；三轮产物计数一致 |
| PDF 人工真值 | 通过 | 用户已确认 20 健康 +20 碎裂表；确认记录绑定冻结包 hash；同一 C-v6 复验碎裂召回 20/20 =100%、健康误拒 0/20 =0%，拒收均有原因，评测退出 0 |

ROADMAP 要求“至少 20 张人工标注的健康 PDF 表和 20 张已知碎裂表”。用户已在本会话明确确认既有 [40 表核对包](../../backend/var/p1-review/index.html)的全部标签，未提出修订；[人工确认记录](../../backend/tests/fixtures/p1/pdf-review-approval-v1.json)单独保存，并绑定原候选包 SHA-256。确认落盘时间为 `2026-09-30T12:59:16+00:00`（北京时间 2026-09-30 20:59:16），随后核心评测复验通过。

当前评测状态：`passed`；人工确认状态：`confirmed`；阶段状态：**已验收关闭**。此前 `awaiting_human_review` 和退出 2 的现场输出继续保留，作为确认前历史，不改写为通过。

人工确认文件 SHA-256：`e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3`。本次仅增加确认记录、复验最后一道门并同步文档；生产候选、依赖锁、冻结样本和性能环境与上轮一致，因此沿用 C-v6 已通过的完整质量门、HTTP/完整 PDF/迁移及三轮基线证据。

README、ROADMAP、TODO、架构快照和审查索引已同步关闭状态。架构文档的实际目录/任务事件表清单已更新，原“P1 收尾”规划项改为当前实现；P4 目标执行内核仍单独建设。

## 冻结集、首次 holdout 与来源标注

- [core-v1.json](../../backend/tests/fixtures/p1/core-v1.json)，SHA-256 `e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058`。结构化主路径单独统计；原生 PDF 与扫描页另列，不混入 HTML 表头分母。
- [holdout-v1.json](../../backend/tests/fixtures/p1/holdout-v1.json) 在生产解析前封存 Meta 2024、Walmart 2025、Costco 2025；[首次消费记录](../../backend/tests/fixtures/p1/holdout-consumption-v1.json)保留首次时间、source hash 和逐文档输出。首次为 9/9 主表、15/15 已分类表头、137/140 C 类表头；之后均为已消费 holdout 的复验。
- 七份历史 HTML 和三份完整 A 股 PDF 是开发集；八份额外历史扩展报告也不追认为未见。MSFT/GS 修复依据来自开发集，未据 holdout 失败调参或换样本。
- 来源标注 revision 3 修正 JPM 摘要/母公司表与合并主表混淆，以及 AMZN 注释/主表混淆。[initial](../../backend/tests/fixtures/p1/core-v1.initial.json) 与 [revision2](../../backend/tests/fixtures/p1/core-v1.revision2.json) 保留；没有改变报告、拆分或通过线。未以标注修订隐藏 MSFT/GS 的真实代码失败。
- [PDF 候选包](../../backend/tests/fixtures/p1/pdf-review-candidates-v1.json) SHA-256 `040c5592d34d5ceb5a261c962b6efc088d97aa84f6486b86dda01d551d9c7023`；20 健康候选来自茅台原生线框表，20 碎裂候选来自真实 Apple HTML 的 PyMuPDF Story 派生 PDF。后者不冒充发行人官方 PDF。样本领域有限，不宣称跨市场通用准确率。JSON 只压缩空白，原始副本与原 hash 保留，所有 40 表内容与标签相同。
- [upload-cases-v1.json](../../backend/tests/fixtures/p1/upload-cases-v1.json)钉住三份报告的 1 页原生/栅格扫描变体、父来源 URL/hash 与预期标签。原报告未改写，派生字节在封存后不再重建；不将这些页变体计作六份新独立报告。

| 文档 | 拆分 | 主表 | 已分类表头 | C 类多数值列表头 |
|---|---|---|---|---|
| aapl | development | 3/3 | 3/3 | 37/40 |
| baba | development | 3/3 | 15/15 | 47/47 |
| jpm | development | 3/3 | 27/28 | 236/237 |
| msft | development | 3/3 | 5/5 | 57/57 |
| tsla | development | 3/3 | 5/5 | 57/58 |
| amzn | development | 3/3 | 5/6 | 45/45 |
| gs | development | 3/3 | 13/13 | 195/196 |
| meta-2024 | holdout | 3/3 | 6/6 | 45/47 |
| wmt-2025 | holdout | 3/3 | 5/5 | 55/55 |
| cost-2025 | holdout | 3/3 | 4/4 | 37/38 |

PDF 不混入 HTML 表头分母；逐表位置和每个失败的表 ordinal、原因保留在核心评测原始输出。

| 完整 PDF | 页 | 表 | 格 | chunk 来源 | TABLE block 来源 |
|---|---:|---:|---:|---:|---:|
| 平安银行 000001 | 296 | 415 | 53,501 | 3,427/3,427 | 423/423 |
| 贵州茅台 600519 | 143 | 367 | 59,202 | 3,424/3,424 | 377/377 |
| 中国平安 601318 | 346 | 185 | 46,315 | 2,840/2,840 | 190/190 |
| 合计 | 785 | 967 | 159,018 | 9,691/9,691 | 990/990 |

## 实现与缺陷关闭

本轮交付 `POST /documents`、任务状态/恢复、持久 SSE 与表格来源查询。上传输入和事件持久化到 PG；同一文件通过活动任务唯一约束与 advisory lock 排他，owner token 拦旧执行器回写。解析整份重跑，L1/chunks 同事务；向量按实际落库水位续跑。采用 ADR-0015 的最小摄取执行器，P4 的动态 DAG、lease/预算内核仍单独建设。

| 编号 | 现象与修复 | 真实来源/回归 |
|---|---|---|
| F-P1-01～04 | HTML 行尾/隐藏空列 rowspan、续表块 ordinal、Decimal 舍入、兼容续表行来源已修复 | 继承上一轮真实 JPM 和完整 PDF 证据，本轮完整门继续覆盖 |
| F-P1-05 | 原页完整词被切进相邻单元格，密度门仍可能放过；新增原词/bbox 反例与 `needs_review`、可解释原因 | Apple PDF 原词 `Financing` 被抽成 `nancing` 的真实案例；不改原文或拼接数值 |
| F-P1-06 | MSFT DOM 的单位/期间之间空行截断表头 | 真实 ordinal 18/23/25/26；HTML 排版空行不计语义深度；目录/封面否决保留 |
| F-P1-07 | GS 主利润表 `Net earnings` 未被分类规则覆盖 | 真实主表 ordinal 232；增加来源支持的锚点组合 |
| F-P1-08 | SSE 断连会取消只读事务清理，引发 asyncpg 连接终止错误 | 修复前真实 PG 失败；短只读事务屏蔽断连取消，流继续可取消；真库回归与网络断连日志验证通过 |
| F-P1-09 | HTML 空行规则扩散到 PDF，续表多裁三行，使平安银行固定源格 (37,3) 错位 | 完整 PDF 失败保留；HTML/PDF 原行边界分开；原 gold 不改，162 源格绑定和 160 唯一事实查询恢复通过 |
| F-P1-10 | 平安完整年报第 346 页山景插图没有文字，空 OCR 输出导致整份失败；空输出保留原页/图像和 warning，缺失字段及低置信输出仍拒绝；只有图像而没有可用文本的文档显式失败 | 原始插图渲染、真实 CPU OCR、三份完整 PDF 开启 OCR 验收、空/不完整/低置信回归及真库负向回归通过 |

本轮还验证并修正自定义 API 前缀的 SSE 超时边界：真实事件路径自动豁免，普通 job 路径和相似前缀仍受请求超时约束。晚到页回写在任务结束/执行器关闭后被拒绝；批量向量化使用配置 batch_size，并拒绝模型在运行中改变。

质量 `is_low_quality` 继续保留原密度/矩形下限；原词切裂另列 `needs_review` 和定位证据，每物理表最多保存三个反例，不声称是完整碎片总数。P2 的可推理事实仍经过独立行结构/口径校验。完整 PDF 的 162 源格绑定、160/160 唯一查询通过；P1 验收不替代 P2 的覆盖率与全分母业务门。

## 性能方法、环境与结果

硬件：Intel(R) Core(TM) i7-14650HX，24 逻辑核；OS `Windows-10-10.0.26200-SP0`；Python `3.11.16`。
锁 SHA-256：`209e66358b21d73bc1b4ea41285a0db71c3100b49cf0bdd1ddb6d8b04143c03a`；环境和输入 hash 三轮固定。

| 轮次 | 输入 | 累计解析/切片秒 | 文档 P50 秒 | 文档 P95 秒 | 峰值工作集 MiB | PDF 页 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 16 | 124.180 | 0.857 | 32.615 | 737.27 | 788 |
| 2 | 16 | 131.132 | 0.979 | 35.511 | 736.48 | 788 |
| 3 | 16 | 131.240 | 0.976 | 35.952 | 736.94 | 788 |

| 轮次 | 类型 | 输入 | 文档 P50/P95 秒 | 每页平均耗时 P50/P95 秒 | 峰值 MiB |
|---|---|---:|---:|---:|---:|
| 1 | html_filing | 10 | 0.306/1.313 | — | 107.65 |
| 1 | native_pdf | 3 | 30.573/37.924 | 0.1120/0.2036 | 737.27 |
| 1 | scan | 3 | 7.743/9.710 | 7.7427/9.7095 | 509.90 |
| 2 | html_filing | 10 | 0.350/1.505 | — | 108.39 |
| 2 | native_pdf | 3 | 35.001/36.837 | 0.1071/0.2310 | 736.48 |
| 2 | scan | 3 | 8.373/9.093 | 8.3727/9.0927 | 513.86 |
| 3 | html_filing | 10 | 0.344/1.575 | — | 108.44 |
| 3 | native_pdf | 3 | 35.526/37.059 | 0.1076/0.2344 | 736.94 |
| 3 | scan | 3 | 8.162/9.644 | 8.1623/9.6437 | 510.66 |

计时包含解析、OCR 模型加载/推理和确定性切片；不含上传、PG 写入或供应商响应。每个文档单独新进程，串行三轮，没有并行运行其他验收负载。内存取进程峰值工作集，包含 Python 与原生库；未以 Python 堆内存冒充。HTML 无物理页，`per_page=null`；PDF 是整份耗时/实际页数的平均值，不冒充逐页尾延迟。原生 PDF、扫描页和 HTML 各自分列 P50/P95；分位数使用线性插值。首版冻结基线，按 ADR-0027 不设跨硬件绝对秒数门。

CPU、逻辑核数、OS、Python、完整包版本、OCR 三个 ONNX 权重 SHA、lock/manifest/candidate SHA 和所有逐文档记录均保存在原始输出与 `backend/var/p1-review/performance-v1.json`。

## 复跑与边界

统一环境是 `backend/var/p1-full`（Python 3.11.16，冻结 dev+ocr）。Windows 下缓存和临时目录在工作区同盘，避免曾复现的 os error 17 与旧目录 ACL 干扰；质量门命令与 stdout 全部在下面。

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD/backend/var/p1-full"
$env:COVERAGE_FILE = "$PWD/backend/var/p1-full.coverage"
$env:UV_CACHE_DIR = "$PWD/backend/var/p0-cache"
$env:TEMP = "$PWD/backend/var/p0-temp"
$env:TMP = $env:TEMP
$env:PYTEST_ADDOPTS = '--basetemp=var/p1-full-pytest -o cache_dir=var/p1-full-pytest-cache'
python scripts/dev.py check
& backend/var/p1-full/Scripts/python.exe scripts/p1_core_eval.py
& backend/var/p1-full/Scripts/python.exe scripts/p2_a_share_pdf_e2e.py
& backend/var/p1-full/Scripts/python.exe scripts/p1_http_recovery_probe.py --with-provider
& backend/var/p1-full/Scripts/python.exe scripts/p1_migration_probe.py
& backend/var/p1-full/Scripts/python.exe scripts/p1_performance_baseline.py
```

性能命令须在其他负载结束后单独执行。样本缓存位于 gitignore 的 `backend/var/samples`；manifest 保存官方 URL/hash，先恢复对应字节再计分，hash 不一致即失败。作者工具不会自动换已有 core 样本。人工确认文件缺失时 core 命令退出 2；当前确认文件已冻结，复验退出 0。真实供应商探针需要已有有效 embedding 配置，不能用缺服务跳过来声明通过。

开发库既有 6 文档/930 表/165,108 格/11,586 chunks 未重建；本轮测试写入使用随机 schema 或事务回滚，最终持久化计数与原值一致。文件 hash 去重不会自动修复旧解析结果，后续需另做保留历史来源的重建流程。SEC 补充数据库探针解析十份报告，其中四份是新入库、六份复用已有 L1，8/8 金标准查询通过；不将复用写成十份全新存储验收。

固定产品验证采用默认单任务执行；其它并发配置未做压力验收。OCR 当前用于无文本且有图像的扫描页，仅保留识别文本和原页坐标；三个扫描输入为受控真实报告页，没有扫描表格结构或 OCR 数值事实准确率主张。全文索引在 P3，LLM 表级摘要仍是评测后的可选项。

## 原始命令与输出

所有失败过程保留。汇总前全部原始 stdout 按仓库单文件大小约束，以 JSON 字符串逐行无损分卷到 Markdown；[分卷清单](./p1-full-closure-raw/manifest.json)绑定每次 stdout 与每卷 SHA-256。JSON 解码后按顺序拼接可还原原始输出，包括行尾空白。下面保留命令、时间、退出码与可读输出副本；超长 pytest 参数 ID 仅在分卷展示，未删减错误内容。初始整份记录的 SHA 和原始页首现场快照也在分卷清单中。整理与最终文档自检的输出随后直接追加到本文。

<a id="run-001"></a>

## 依赖：为 OCR 可选扩展生成冻结锁

- 开始时间（UTC）：`2026-09-30T07:26:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe' lock`
- 退出码：`2`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `dfec821e9b4e48db2766ea86c669a0956bf8b59696d0627b3cc251eeedaff2c3`。

```text
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
error: Failed to query Python interpreter
  cause: Failed to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\3f0ab298b7166473.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
```

<a id="run-002"></a>

## 依赖：同盘缓存下重跑 OCR 与上传依赖锁

- 开始时间（UTC）：`2026-09-30T07:29:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe' lock`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `956f063d1289ff22ef70c18170b98de542a8ce8545cbe245783a5fff94c14753`。

```text
Resolved 104 packages in 9.44s
Added antlr4-python3-runtime v4.9.3
Added colorlog v6.12.0
Added flatbuffers v25.12.19
Added omegaconf v2.3.1
Added onnxruntime v1.30.0
Added opencv-python v5.0.0.93
Added pillow v12.3.0
Added protobuf v7.36.2
Added pyclipper v1.4.0
Added python-multipart v0.0.32
Added rapidocr v3.9.2
Added shapely v2.1.2
```

<a id="run-003"></a>

## 依赖：独立 P1 环境冻结安装 dev 与 OCR

- 开始时间（UTC）：`2026-09-30T07:32:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe' sync --frozen --extra dev --extra ocr --python 'var\p0-clean-b-v2\Scripts\python.exe'`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `62e513d5e2f5a2b7894b6ce8d16c0a95f77919f264f9a0b99292de3b20e4f0b6`。

```text
Using CPython 3.11.16 interpreter at: var\p0-clean-b-v2\Scripts\python.exe
Creating virtual environment at: var/p1-full
   Building antlr4-python3-runtime==4.9.3
   Building fintrace-backend @ file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend
Downloading pillow (6.9MiB)
Downloading numpy (12.3MiB)
Downloading rapidocr (26.0MiB)
Downloading shapely (1.6MiB)
Downloading opencv-python (42.0MiB)
Downloading onnxruntime (13.6MiB)
      Built fintrace-backend @ file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend
      Built antlr4-python3-runtime==4.9.3
 Downloaded shapely
 Downloaded pillow
 Downloaded numpy
 Downloaded onnxruntime
 Downloaded rapidocr
 Downloaded opencv-python
Prepared 19 packages in 21.56s
Installed 80 packages in 1.75s
 + alembic==1.20.0
 + annotated-doc==0.0.5
 + annotated-types==0.8.0
 + antlr4-python3-runtime==4.9.3
 + anyio==4.15.1
 + ast-serialize==0.11.2
 + asyncpg==0.31.0
 + certifi==2026.7.22
 + cfgv==3.5.0
 + charset-normalizer==3.5.1
 + click==8.5.0
 + colorama==0.4.6
 + colorlog==6.12.0
 + coverage==7.16.2
 + distlib==0.4.3
 + fastapi==0.142.1
 + filelock==4.0.7
 + fintrace-backend==0.1.0 (from file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend)
 + flatbuffers==25.12.19
 + greenlet==3.5.6
 + h11==0.16.0
 + httpcore==1.0.9
 + httptools==0.8.0
 + httpx==0.28.1
 + identify==2.6.20
 + idna==3.20
 + iniconfig==2.3.0
 + librt==0.16.0
 + mako==1.4.3
 + markupsafe==3.0.3
 + mypy==2.3.1
 + mypy-extensions==1.1.0
 + nodeenv==1.11.0
 + numpy==2.2.6
 + omegaconf==2.3.1
 + onnxruntime==1.30.0
 + opencv-python==5.0.0.93
 + opentelemetry-api==1.45.0
 + packaging==26.3
 + pathspec==1.1.1
 + pgvector==0.5.0
 + pillow==12.3.0
 + platformdirs==4.12.2
 + pluggy==1.6.0
 + pre-commit==4.6.2
 + protobuf==7.36.2
 + psycopg==3.3.6
 + psycopg-binary==3.3.6
 + pyclipper==1.4.0
 + pydantic==2.13.5
 + pydantic-core==2.46.5
 + pydantic-settings==2.15.0
 + pygments==2.21.0
 + pymupdf==1.28.2
 + pytest==9.1.1
 + pytest-asyncio==1.4.0
 + pytest-cov==7.1.0
 + python-discovery==1.6.1
 + python-dotenv==1.2.3
 + python-multipart==0.0.32
 + pyyaml==6.0.3
 + rapidocr==3.9.2
 + redis==8.1.0
 + requests==2.34.2
 + ruff==0.16.9
 + shapely==2.1.2
 + six==1.17.0
 + sqlalchemy==2.0.54
 + starlette==1.7.0
 + tqdm==4.70.1
 + types-pyyaml==6.0.12.20260906
 + typing-extensions==4.16.0
 + typing-inspection==0.4.4
 + tzdata==2026.4
 + urllib3==2.8.0
 + uv==0.12.21
 + uvicorn==0.54.0
 + virtualenv==21.14.1
 + watchfiles==1.3.0
 + websockets==17.1
```

<a id="run-004"></a>

## 实现检查：摄取入口与 OCR 定向静态规则

- 开始时间（UTC）：`2026-09-30T07:43:41+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check --fix app/ingest/jobs.py app/ingest/ocr.py app/ingest/parser.py app/ingest/pdf_tables.py app/ingest/models.py app/db/models/jobs.py app/db/models/__init__.py app/config/models.py app/main.py app/api/routers/documents.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `bab27071a97919814ef4736a6aa8b9895d35ec88d6bd7ba8f0bee7f53c61d086`。

```text
N818 Exception name `OwnershipLost` should be named with an Error suffix
  --> app\ingest\jobs.py:35:7
   |
35 | class OwnershipLost(RuntimeError):
   |       ^^^^^^^^^^^^^
36 |     """恢复进程已接管；旧执行器不得写结果或失败状态。"""
   |

B904 Within an `except` clause, raise exceptions with `raise ... from err` or `raise ... from None` to distinguish them from errors in exception handling
   --> app\ingest\jobs.py:101:17
    |
 99 |                 raise
100 |             if active.embed_requested != embed:
101 |                 raise ValidationError("同一文件正在处理，向量化选项与现有任务不同", http_status=409)
    |                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
102 |             return active
    |

E501 Line too long (104 > 100)
   --> app\ingest\jobs.py:203:101
    |
201 |             digest = job.file_hash
202 |             existing = await session.scalar(select(Document).where(Document.file_hash == digest))
203 |             data = await session.scalar(select(IngestJob.source_data).where(IngestJob.job_id == job_id))
    |                                                                                                     ^^^^
204 |         if data is None or content_hash(data) != digest:
205 |             raise ValueError("持久上传内容缺失或 hash 不一致")
    |

E501 Line too long (121 > 100)
   --> app\ingest\jobs.py:225:101
    |
223 |             if doc is None:
224 |                 raise RuntimeError("摄取文档不存在")
225 |             tables = await session.scalar(select(func.count()).select_from(Table).where(Table.doc_id == job.doc_id)) or 0
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^
226 |             chunks = await session.scalar(select(func.count()).select_from(Chunk).where(Chunk.doc_id == job.doc_id)) or 0
227 |             job.progress = {
    |

E501 Line too long (121 > 100)
   --> app\ingest\jobs.py:226:101
    |
224 |                 raise RuntimeError("摄取文档不存在")
225 |             tables = await session.scalar(select(func.count()).select_from(Table).where(Table.doc_id == job.doc_id)) or 0
226 |             chunks = await session.scalar(select(func.count()).select_from(Chunk).where(Chunk.doc_id == job.doc_id)) or 0
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^
227 |             job.progress = {
228 |                 "pages": {"processed": doc.page_count, "total": doc.page_count},
    |

E501 Line too long (103 > 100)
   --> app\ingest\jobs.py:231:101
    |
229 |                 "tables": {"processed": tables, "total": tables},
230 |                 "chunk": {"processed": chunks, "total": chunks},
231 |                 "embed": {"processed": 0, "total": chunks, "state": "pending" if embed else "skipped"},
    |                                                                                                     ^^^
232 |                 "warnings": doc.parse_warnings,
233 |             }
    |

E501 Line too long (145 > 100)
   --> app\ingest\jobs.py:257:101
    |
255 | …g.model == model)) or 0
256 | …
257 | …ocessed": count, "total": total, "state": "completed" if count == total else "running"}}
    |                                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
258 | …
259 | …
    |

E501 Line too long (148 > 100)
   --> app\ingest\jobs.py:277:101
    |
275 | …ding.model == model)) or 0
276 | …
277 | …"processed": count, "total": total, "state": "running" if count < total else "completed"}}
    |                                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
278 | …
279 | …
    |

E501 Line too long (122 > 100)
   --> app\ingest\parser.py:267:101
    |
265 |         return parse_html_filing(data, filename=filename)
266 |     if kind is SourceKind.NATIVE_PDF:
267 |         return parse_pdf(data, filename=filename, ocr_enabled=True) if ocr_enabled else parse_pdf(data, filename=filename)
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^
268 |
269 |     # extractor 留空（NULL）：来源未知时写 html_table 是在撒谎，
    |

Found 12 errors (3 fixed, 9 remaining).
```

<a id="run-005"></a>

## 实现检查：摄取入口与 OCR 格式化

- 开始时间（UTC）：`2026-09-30T07:43:42+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/ingest/jobs.py app/ingest/ocr.py app/ingest/parser.py app/ingest/pdf_tables.py app/ingest/models.py app/db/models/jobs.py app/db/models/__init__.py app/config/models.py app/main.py app/api/routers/documents.py migrations/versions/20260930_1600_p1_ingest_events.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `f44b53d267035ed67c39d51a75f0904eb2b02d3259125237fb42f0a6b35cb9a0`。

```text
6 files reformatted, 5 files left unchanged
```

<a id="run-006"></a>

## 实现检查：全仓静态与格式检查

- 开始时间（UTC）：`2026-09-30T07:44:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' 'scripts\dev.py' lint`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `464a0e07f3e68116c0e661876751f198c2bace754e38dc05a7f3b3211368448d`。

```text
All checks passed!
208 files already formatted
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
```

<a id="run-007"></a>

## 实现检查：全仓静态规则与类型检查

- 开始时间（UTC）：`2026-09-30T07:44:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' 'scripts\dev.py' typecheck`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `ac616029f7720e56fa33ae04ec139b23aeabdf3f6dad083f0ac6ec84fd487c8f`。

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
app\ingest\ocr.py:25: error: Cannot find implementation or library stub for module named "rapidocr"  [import-not-found]
app\ingest\ocr.py:25: note: See https://mypy.readthedocs.io/en/stable/running_mypy.html#missing-imports
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
app\ingest\jobs.py:21: error: Module "app.embed.store" has no attribute "embedding_rows"; maybe "build_embedding_rows"?  [attr-defined]
app\api\routers\documents.py:33: error: Returning Any from function declared to return "IngestRuntime"  [no-any-return]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 3 errors in 3 files (checked 156 source files)
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Scripts\python.exe -m mypy
```

<a id="run-008"></a>

## 实现检查：指定独立 P1 环境的类型检查

- 开始时间（UTC）：`2026-09-30T07:45:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' 'scripts\dev.py' typecheck`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `006e6b800a8c73d229e8c46069a899e862863e323efd0216c00b6683347360fa`。

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
app\ingest\jobs.py:21: error: Module "app.embed.store" has no attribute "embedding_rows"; maybe "build_embedding_rows"?  [attr-defined]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
app\api\routers\documents.py:33: error: Returning Any from function declared to return "IngestRuntime"  [no-any-return]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 2 errors in 2 files (checked 156 source files)
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
```

<a id="run-009"></a>

## 迁移：新摄取 schema 离线 SQL

- 开始时间（UTC）：`2026-09-30T07:47:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m alembic upgrade head --sql`
- 退出码：`4294967295`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `3493c5290f8d7bd37720e8c9baceb892405d497a38977389e9090819b0b669dc`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Generating static SQL
INFO  [alembic.runtime.migration] Will assume transactional DDL.
BEGIN;

ERROR [alembic.util.messaging] Multiple head revisions are present for given argument 'head'; please specify a specific target revision, '<branchname>@head' to narrow to a specific head, or 'heads' for all heads
FAILED: Multiple head revisions are present for given argument 'head'; please specify a specific target revision, '<branchname>@head' to narrow to a specific head, or 'heads' for all heads
```

<a id="run-010"></a>

## 迁移：单一 head 下新摄取 schema 离线 SQL

- 开始时间（UTC）：`2026-09-30T07:49:33+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m alembic upgrade head --sql`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `b15c5f33dc9cbd2715e24f211fe2542bb09c3c2502ed11dc0645d6a7b564a814`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Generating static SQL
INFO  [alembic.runtime.migration] Will assume transactional DDL.
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
-- Running upgrade  -> 20250917_1200_p0_baseline

CREATE EXTENSION IF NOT EXISTS vector;

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE dynamic_config (
    key VARCHAR(200) NOT NULL,
    value JSONB NOT NULL,
    description VARCHAR(500),
    is_active BOOLEAN DEFAULT true NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    updated_by VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_dynamic_config PRIMARY KEY (key)
);

COMMENT ON COLUMN dynamic_config.key IS '点号路径，如 logging.level';

COMMENT ON COLUMN dynamic_config.value IS 'JSON 值（标量或对象）';

COMMENT ON COLUMN dynamic_config.version IS '每次修改自增';

CREATE INDEX ix_dynamic_config_is_active ON dynamic_config (is_active);

INSERT INTO alembic_version (version_num) VALUES ('20250917_1200_p0_baseline') RETURNING alembic_version.version_num;

INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
-- Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables

CREATE TABLE documents (
    doc_id UUID DEFAULT gen_random_uuid() NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    filename VARCHAR(300),
    byte_size INTEGER DEFAULT 0 NOT NULL,
    source_kind VARCHAR(32) NOT NULL,
    page_count INTEGER DEFAULT 0 NOT NULL,
    extractor VARCHAR(32),
    version INTEGER DEFAULT 1 NOT NULL,
    supersedes_id UUID,
    parse_warnings JSONB DEFAULT '[]'::jsonb NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_documents PRIMARY KEY (doc_id),
    CONSTRAINT fk_documents_supersedes_id_documents FOREIGN KEY(supersedes_id) REFERENCES documents (doc_id) ON DELETE SET NULL,
    CONSTRAINT uq_documents_file_hash UNIQUE (file_hash),
    CONSTRAINT ck_documents_source_kind CHECK (source_kind IN ('html_filing', 'native_pdf', 'unknown')),
    CONSTRAINT ck_documents_extractor CHECK (extractor IN ('html_table', 'pdf_lines', 'pdf_text'))
);

COMMENT ON COLUMN documents.file_hash IS '内容 sha256（十六进制）；幂等去重的键，重复上传直接命中已有文档';

COMMENT ON COLUMN documents.source_kind IS 'html_filing（主路径）/ native_pdf（回退路径）';

COMMENT ON COLUMN documents.extractor IS '该文档实际使用的抽取器；按来源统计质量时需要（ADR-0014）';

COMMENT ON COLUMN documents.version IS '更正公告等产生新版本';

COMMENT ON COLUMN documents.supersedes_id IS '本版本取代的旧版本；构成版本链';

COMMENT ON COLUMN documents.parse_warnings IS '抽取期的降级留痕（ParseResult.warnings）';

CREATE TABLE pages (
    doc_id UUID NOT NULL,
    page_no INTEGER NOT NULL,
    width NUMERIC(12, 2),
    height NUMERIC(12, 2),
    text_layer_ok BOOLEAN DEFAULT true NOT NULL,
    render_key VARCHAR(500),
    CONSTRAINT pk_pages PRIMARY KEY (doc_id, page_no),
    CONSTRAINT fk_pages_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE
);

COMMENT ON COLUMN pages.page_no IS '1 起';

COMMENT ON COLUMN pages.width IS 'PDF 点；写入方由 float 转 Decimal';

COMMENT ON COLUMN pages.text_layer_ok IS 'false 表示需要 OCR（扫描件）';

COMMENT ON COLUMN pages.render_key IS '页面渲染图在对象存储里的 key（高亮用）';

CREATE TABLE blocks (
    block_id UUID DEFAULT gen_random_uuid() NOT NULL,
    doc_id UUID NOT NULL,
    page_no INTEGER,
    block_type VARCHAR(32) NOT NULL,
    bbox JSONB,
    order_index INTEGER NOT NULL,
    parent_block_id UUID,
    text TEXT,
    CONSTRAINT pk_blocks PRIMARY KEY (block_id),
    CONSTRAINT fk_blocks_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE,
    CONSTRAINT fk_blocks_parent_block_id_blocks FOREIGN KEY(parent_block_id) REFERENCES blocks (block_id) ON DELETE SET NULL,
    CONSTRAINT ck_blocks_block_kind CHECK (block_type IN ('title', 'para', 'table', 'figure', 'footnote', 'header', 'footer'))
);

COMMENT ON COLUMN blocks.page_no IS '可空：HTML 源无页概念';

COMMENT ON COLUMN blocks.bbox IS '[x0,y0,x1,y1]';

COMMENT ON COLUMN blocks.order_index IS '阅读顺序';

COMMENT ON COLUMN blocks.parent_block_id IS '标题树的父子关系（切片用）';

COMMENT ON COLUMN blocks.text IS '归一化后的文本';

CREATE INDEX ix_blocks_doc_id_page_no_order_index ON blocks (doc_id, page_no, order_index);

CREATE TABLE tables (
    table_id UUID DEFAULT gen_random_uuid() NOT NULL,
    doc_id UUID NOT NULL,
    page_no INTEGER,
    ordinal INTEGER NOT NULL,
    title TEXT,
    n_rows INTEGER NOT NULL,
    n_cols INTEGER NOT NULL,
    header_rows INTEGER DEFAULT 0 NOT NULL,
    data_col_start INTEGER DEFAULT 0 NOT NULL,
    data_col_end INTEGER DEFAULT 0 NOT NULL,
    statement_kind VARCHAR(32) DEFAULT 'other' NOT NULL,
    extractor VARCHAR(32) NOT NULL,
    extract_quality JSONB DEFAULT '{}'::jsonb NOT NULL,
    unit VARCHAR(50),
    scale INTEGER,
    currency VARCHAR(10),
    period_hint VARCHAR(100),
    spans_pages INTEGER[] DEFAULT '{}'::int[] NOT NULL,
    source_pages JSONB,
    CONSTRAINT pk_tables PRIMARY KEY (table_id),
    CONSTRAINT fk_tables_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE,
    CONSTRAINT ck_tables_statement_kind CHECK (statement_kind IN ('balance_sheet', 'income_statement', 'cash_flow', 'other')),
    CONSTRAINT ck_tables_extractor CHECK (extractor IN ('html_table', 'pdf_lines', 'pdf_text'))
);

COMMENT ON COLUMN tables.page_no IS '可空：HTML 源无页概念，定位靠 doc_id + ordinal';

COMMENT ON COLUMN tables.ordinal IS '在源文档中的序号（0 起），高亮的寻址键';

COMMENT ON COLUMN tables.title IS '如“合并资产负债表”';

COMMENT ON COLUMN tables.header_rows IS '0 = 未识别出表头';

COMMENT ON COLUMN tables.data_col_start IS '有效列范围 [start, end)';

COMMENT ON COLUMN tables.extract_quality IS 'is_rectangular / numeric_ratio / anchor_hits —— 质量闸门的输出';

COMMENT ON COLUMN tables.unit IS '如 千元 / million';

COMMENT ON COLUMN tables.scale IS '如 1000';

COMMENT ON COLUMN tables.spans_pages IS '跨页表的页码';

COMMENT ON COLUMN tables.source_pages IS '逻辑行 → 原始页码+bbox 的映射（跨页还原关键）';

CREATE INDEX ix_tables_doc_id_statement_kind ON tables (doc_id, statement_kind);

CREATE INDEX ix_tables_doc_id_ordinal ON tables (doc_id, ordinal);

CREATE TABLE table_cells (
    cell_id UUID DEFAULT gen_random_uuid() NOT NULL,
    table_id UUID NOT NULL,
    row_idx INTEGER NOT NULL,
    col_idx INTEGER NOT NULL,
    row_span INTEGER DEFAULT 1 NOT NULL,
    col_span INTEGER DEFAULT 1 NOT NULL,
    header_path TEXT[],
    raw_text TEXT,
    norm_text TEXT,
    value_num NUMERIC(28, 10),
    value_type VARCHAR(32) DEFAULT 'empty' NOT NULL,
    is_header BOOLEAN DEFAULT false NOT NULL,
    bbox JSONB,
    page_no INTEGER,
    CONSTRAINT pk_table_cells PRIMARY KEY (cell_id),
    CONSTRAINT fk_table_cells_table_id_tables FOREIGN KEY(table_id) REFERENCES tables (table_id) ON DELETE CASCADE,
    CONSTRAINT uq_table_cells_table_id_row_idx_col_idx UNIQUE (table_id, row_idx, col_idx),
    CONSTRAINT ck_table_cells_cell_kind CHECK (value_type IN ('number', 'text', 'date', 'percent', 'empty', 'covered'))
);

COMMENT ON COLUMN table_cells.row_span IS '只写在锚点格上';

COMMENT ON COLUMN table_cells.header_path IS '多级表头路径；未识别出表头时为 NULL（非空数组）';

COMMENT ON COLUMN table_cells.raw_text IS '原文，保真';

COMMENT ON COLUMN table_cells.norm_text IS '归一化文本（弯引号 → 直引号等），锚点与数值解析都用它';

COMMENT ON COLUMN table_cells.value_num IS '归一后的数值；括号负数、破折号已处理';

COMMENT ON COLUMN table_cells.value_type IS 'covered（被合并覆盖）与 empty（源表确实为空）必须区分';

COMMENT ON COLUMN table_cells.bbox IS '被覆盖格取锚点格 bbox，保证任何格都能反查坐标';

COMMENT ON COLUMN table_cells.page_no IS '跨页表中该行所在页';

CREATE INDEX ix_table_cells_table_id_value_type ON table_cells (table_id, value_type);

UPDATE alembic_version SET version_num='20260919_1930_p1_l1_tables' WHERE alembic_version.version_num = '20250917_1200_p0_baseline';

INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
-- Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs

CREATE TABLE ingest_jobs (
    job_id UUID DEFAULT gen_random_uuid() NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    doc_id UUID,
    status VARCHAR(32) DEFAULT 'pending' NOT NULL,
    stage VARCHAR(32) DEFAULT 'parse' NOT NULL,
    progress JSONB DEFAULT '{}'::jsonb NOT NULL,
    attempt INTEGER DEFAULT 1 NOT NULL,
    error TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_ingest_jobs PRIMARY KEY (job_id),
    CONSTRAINT fk_ingest_jobs_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE,
    CONSTRAINT ck_ingest_jobs_job_status CHECK (status IN ('pending', 'running', 'succeeded', 'failed', 'canceled')),
    CONSTRAINT ck_ingest_jobs_job_stage CHECK (stage IN ('parse', 'chunk', 'embed'))
);

COMMENT ON COLUMN ingest_jobs.file_hash IS '任务的幂等键（与 documents.file_hash 同源）';

COMMENT ON COLUMN ingest_jobs.doc_id IS '落库后回填；解析完成前 document 还不存在';

COMMENT ON COLUMN ingest_jobs.stage IS '当前阶段';

COMMENT ON COLUMN ingest_jobs.progress IS '各阶段水位，如 {"parse": {"processed": 93, "total": 93}}';

COMMENT ON COLUMN ingest_jobs.attempt IS '重试时 +1';

CREATE UNIQUE INDEX uq_ingest_jobs_active_file_hash ON ingest_jobs (file_hash) WHERE status IN ('pending', 'running');

CREATE INDEX ix_ingest_jobs_status_created_at ON ingest_jobs (status, created_at);

UPDATE alembic_version SET version_num='20260919_2100_p1_ingest_jobs' WHERE alembic_version.version_num = '20260919_1930_p1_l1_tables';

INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
-- Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks

CREATE TABLE chunks (
    chunk_id UUID DEFAULT gen_random_uuid() NOT NULL,
    doc_id UUID NOT NULL,
    table_id UUID,
    block_id UUID,
    chunk_type VARCHAR(32) NOT NULL,
    text TEXT NOT NULL,
    row_idx INTEGER,
    has_header_path BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_chunks PRIMARY KEY (chunk_id),
    CONSTRAINT fk_chunks_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE,
    CONSTRAINT fk_chunks_table_id_tables FOREIGN KEY(table_id) REFERENCES tables (table_id) ON DELETE CASCADE,
    CONSTRAINT fk_chunks_block_id_blocks FOREIGN KEY(block_id) REFERENCES blocks (block_id) ON DELETE CASCADE,
    CONSTRAINT uq_chunks_table_id_chunk_type_row_idx UNIQUE (table_id, chunk_type, row_idx),
    CONSTRAINT ck_chunks_chunk_type CHECK (chunk_type IN ('row', 'intro'))
);

COMMENT ON COLUMN chunks.table_id IS '表格片所属表；text 片为 NULL';

COMMENT ON COLUMN chunks.block_id IS '文本片所属版面块（text 片预留）；当前恒 NULL';

COMMENT ON COLUMN chunks.chunk_type IS 'row=行片 / intro=表头片；text 随 blocks 接入';

COMMENT ON COLUMN chunks.text IS '切片正文（ADR-0017 模板，golden 测试钉死）';

COMMENT ON COLUMN chunks.row_idx IS 'row 片对应 table_cells.row_idx；intro 片 NULL';

COMMENT ON COLUMN chunks.has_header_path IS 'False=表头探测失败的退化片，检索可降权';

CREATE INDEX ix_chunks_doc_id ON chunks (doc_id);

CREATE INDEX ix_chunks_table_id ON chunks (table_id);

UPDATE alembic_version SET version_num='20260919_2230_p1_l2_chunks' WHERE alembic_version.version_num = '20260919_2100_p1_ingest_jobs';

INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
-- Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text

ALTER TABLE chunks DROP CONSTRAINT ck_chunks_chunk_type;

ALTER TABLE chunks ADD CONSTRAINT ck_chunks_chunk_type CHECK (chunk_type IN ('row', 'intro', 'text'));

UPDATE alembic_version SET version_num='20260920_1000_p1_chunk_type_text' WHERE alembic_version.version_num = '20260919_2230_p1_l2_chunks';

INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
-- Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings

CREATE TABLE chunk_embeddings (
    chunk_id UUID NOT NULL,
    model VARCHAR(100) NOT NULL,
    embedding VECTOR(1024) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_chunk_embeddings PRIMARY KEY (chunk_id),
    CONSTRAINT fk_chunk_embeddings_chunk_id_chunks FOREIGN KEY(chunk_id) REFERENCES chunks (chunk_id) ON DELETE CASCADE
);

COMMENT ON COLUMN chunk_embeddings.chunk_id IS '切片 ID（一对一）；切片可重建，向量跟随删除';

COMMENT ON COLUMN chunk_embeddings.model IS '产生该向量的模型标识；换模型 = 按此列筛选重建';

COMMENT ON COLUMN chunk_embeddings.embedding IS 'dense 向量（BGE-M3 1024 维，余弦距离）';

COMMENT ON COLUMN chunk_embeddings.created_at IS '本条向量的生成时间（upsert 时刷新）';

CREATE INDEX ix_chunk_embeddings_model ON chunk_embeddings (model);

CREATE INDEX ix_chunk_embeddings_embedding_hnsw ON chunk_embeddings USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

UPDATE alembic_version SET version_num='20260920_1200_chunk_embeddings' WHERE alembic_version.version_num = '20260920_1000_p1_chunk_type_text';

INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
-- Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span

ALTER TABLE chunks ADD COLUMN min_block_order INTEGER;

COMMENT ON COLUMN chunks.min_block_order IS 'text 片覆盖的起始版面块 order_index；row/intro 片 NULL（small-to-big 用）';

ALTER TABLE chunks ADD COLUMN max_block_order INTEGER;

COMMENT ON COLUMN chunks.max_block_order IS 'text 片覆盖的结束版面块 order_index；row/intro 片 NULL（small-to-big 用）';

COMMENT ON COLUMN chunks.block_id IS '单值版面块引用（text 片预留）；text 片跨多块，v1 恒 NULL，块跨度见 min/max_block_order';

UPDATE alembic_version SET version_num='20260921_1900_chunk_block_span' WHERE alembic_version.version_num = '20260920_1200_chunk_embeddings';

INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
-- Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor

CREATE INDEX ix_chunks_created_id ON chunks (created_at, chunk_id);

UPDATE alembic_version SET version_num='20260921_2000_chunks_cursor' WHERE alembic_version.version_num = '20260921_1900_chunk_block_span';

INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
-- Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b

CREATE TABLE entities (
    entity_id UUID NOT NULL,
    name VARCHAR(256) NOT NULL,
    cik VARCHAR(32),
    ticker VARCHAR(32),
    market VARCHAR(8),
    reporting_currency VARCHAR(10),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_entities PRIMARY KEY (entity_id),
    CONSTRAINT uq_entities_cik UNIQUE (cik)
);

CREATE INDEX ix_entities_name ON entities (name);

CREATE TABLE metric_dict (
    code VARCHAR(64) NOT NULL,
    name_cn VARCHAR(128) NOT NULL,
    name_en VARCHAR(256) NOT NULL,
    statement VARCHAR(32) NOT NULL,
    period_type VARCHAR(32) NOT NULL,
    aliases TEXT[] NOT NULL,
    is_computed BOOLEAN DEFAULT false NOT NULL,
    calc_formula TEXT,
    CONSTRAINT pk_metric_dict PRIMARY KEY (code)
);

CREATE INDEX ix_metric_dict_aliases ON metric_dict USING gin (aliases);

CREATE TABLE concept_map (
    concept VARCHAR(256) NOT NULL,
    metric_code VARCHAR(64) NOT NULL,
    mapping VARCHAR(16) NOT NULL,
    note TEXT,
    CONSTRAINT pk_concept_map PRIMARY KEY (concept, metric_code),
    CONSTRAINT fk_concept_map_metric_code_metric_dict FOREIGN KEY(metric_code) REFERENCES metric_dict (code)
);

CREATE TABLE fact_gaps (
    gap_id UUID NOT NULL,
    entity_id UUID,
    document_id UUID,
    metric_code VARCHAR(64),
    label TEXT NOT NULL,
    reason TEXT NOT NULL,
    missing_fields TEXT[] NOT NULL,
    source_table_ordinal INTEGER,
    source_row INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_fact_gaps PRIMARY KEY (gap_id),
    CONSTRAINT fk_fact_gaps_document_id_documents FOREIGN KEY(document_id) REFERENCES documents (doc_id),
    CONSTRAINT fk_fact_gaps_entity_id_entities FOREIGN KEY(entity_id) REFERENCES entities (entity_id)
);

CREATE INDEX ix_fact_gaps_entity_metric ON fact_gaps (entity_id, metric_code);

CREATE TABLE xbrl_facts (
    xbrl_fact_id UUID NOT NULL,
    entity_id UUID NOT NULL,
    concept VARCHAR(256) NOT NULL,
    period_end DATE NOT NULL,
    period_start DATE,
    value_num NUMERIC NOT NULL,
    unit VARCHAR(50) NOT NULL,
    scale INTEGER NOT NULL,
    currency VARCHAR(10),
    fiscal_year INTEGER,
    fiscal_period VARCHAR(8),
    form VARCHAR(16),
    filed_at DATE,
    raw JSONB,
    CONSTRAINT pk_xbrl_facts PRIMARY KEY (xbrl_fact_id),
    CONSTRAINT fk_xbrl_facts_entity_id_entities FOREIGN KEY(entity_id) REFERENCES entities (entity_id),
    CONSTRAINT uq_xbrl_facts_identity UNIQUE (entity_id, concept, period_end, unit, scale)
);

CREATE TABLE facts (
    fact_id UUID NOT NULL,
    entity_id UUID NOT NULL,
    metric_code VARCHAR(64) NOT NULL,
    scope VARCHAR(16) NOT NULL,
    period_type VARCHAR(16) NOT NULL,
    period_end DATE NOT NULL,
    period_start DATE,
    unit VARCHAR(50) NOT NULL,
    scale INTEGER NOT NULL,
    currency VARCHAR(10),
    value_num NUMERIC NOT NULL,
    source_cell_id UUID NOT NULL,
    source_chunk_id UUID,
    source_table_ordinal INTEGER NOT NULL,
    source_row INTEGER NOT NULL,
    source_col INTEGER NOT NULL,
    label TEXT NOT NULL,
    extractor VARCHAR(16) NOT NULL,
    confidence NUMERIC(3, 2) NOT NULL,
    unit_source VARCHAR(32) NOT NULL,
    period_precision VARCHAR(32) NOT NULL,
    xbrl_agreement VARCHAR(32) NOT NULL,
    superseded_by UUID,
    chosen_reason TEXT,
    CONSTRAINT pk_facts PRIMARY KEY (fact_id),
    CONSTRAINT fk_facts_entity_id_entities FOREIGN KEY(entity_id) REFERENCES entities (entity_id),
    CONSTRAINT fk_facts_metric_code_metric_dict FOREIGN KEY(metric_code) REFERENCES metric_dict (code),
    CONSTRAINT fk_facts_source_cell_id_table_cells FOREIGN KEY(source_cell_id) REFERENCES table_cells (cell_id),
    CONSTRAINT fk_facts_source_chunk_id_chunks FOREIGN KEY(source_chunk_id) REFERENCES chunks (chunk_id),
    CONSTRAINT fk_facts_superseded_by_facts FOREIGN KEY(superseded_by) REFERENCES facts (fact_id),
    CONSTRAINT uq_facts_identity UNIQUE (entity_id, metric_code, period_end, scope, unit, scale),
    CONSTRAINT ck_facts_unit_source CHECK (unit_source IN ('table', 'inherited')),
    CONSTRAINT ck_facts_period_precision CHECK (period_precision IN ('exact', 'year')),
    CONSTRAINT ck_facts_xbrl_agreement CHECK (xbrl_agreement IN ('match', 'mismatch', 'rounding_diff', 'no_data'))
);

CREATE INDEX ix_facts_lookup ON facts (entity_id, metric_code, period_end, scope);

UPDATE alembic_version SET version_num='feb081462c5b' WHERE alembic_version.version_num = '20260921_2000_chunks_cursor';

INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
-- Running upgrade feb081462c5b -> a3f1c0de5b27

ALTER TABLE facts DROP CONSTRAINT uq_facts_identity;

CREATE UNIQUE INDEX uq_facts_identity ON facts (entity_id, metric_code, period_end, scope, unit, scale) WHERE superseded_by IS NULL;

UPDATE alembic_version SET version_num='a3f1c0de5b27' WHERE alembic_version.version_num = 'feb081462c5b';

INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
-- Running upgrade a3f1c0de5b27 -> b7d2a023f941

ALTER TABLE facts ADD COLUMN source_authority VARCHAR(16) DEFAULT 'unknown' NOT NULL;

ALTER TABLE facts ALTER COLUMN source_authority DROP DEFAULT;

ALTER TABLE facts ADD COLUMN source_format VARCHAR(16) DEFAULT 'unknown' NOT NULL;

ALTER TABLE facts ALTER COLUMN source_format DROP DEFAULT;

UPDATE alembic_version SET version_num='b7d2a023f941' WHERE alembic_version.version_num = 'a3f1c0de5b27';

INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
-- Running upgrade b7d2a023f941 -> c8e3b034a052

DROP INDEX uq_facts_identity;

CREATE UNIQUE INDEX uq_facts_identity ON facts (entity_id, metric_code, period_end, scope, unit, scale, period_type, period_start, currency) NULLS NOT DISTINCT WHERE superseded_by IS NULL;

UPDATE alembic_version SET version_num='c8e3b034a052' WHERE alembic_version.version_num = 'b7d2a023f941';

INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
-- Running upgrade c8e3b034a052 -> d9f4c045b163

ALTER TABLE xbrl_facts ADD COLUMN accession VARCHAR(64) DEFAULT 'unknown' NOT NULL;

ALTER TABLE xbrl_facts ALTER COLUMN accession DROP DEFAULT;

ALTER TABLE xbrl_facts DROP CONSTRAINT uq_xbrl_facts_identity;

CREATE UNIQUE INDEX uq_xbrl_facts_identity ON xbrl_facts (entity_id, concept, period_end, period_start, unit, scale, currency, accession) NULLS NOT DISTINCT;

UPDATE alembic_version SET version_num='d9f4c045b163' WHERE alembic_version.version_num = 'c8e3b034a052';

INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
-- Running upgrade d9f4c045b163 -> eaf5d156c274

ALTER TABLE table_cells ALTER COLUMN value_num TYPE NUMERIC;

ALTER TABLE blocks ADD COLUMN source_table_ordinal INTEGER;

COMMENT ON COLUMN blocks.source_table_ordinal IS 'TABLE 块对应的源表序号；不依赖阅读顺序计数推断';

CREATE UNIQUE INDEX uq_blocks_doc_order ON blocks (doc_id, order_index);

DROP INDEX ix_tables_doc_id_ordinal;

CREATE UNIQUE INDEX ix_tables_doc_id_ordinal ON tables (doc_id, ordinal);

CREATE UNIQUE INDEX uq_chunks_table_intro ON chunks (table_id) WHERE chunk_type = 'intro' AND table_id IS NOT NULL;

ALTER TABLE facts ADD CONSTRAINT ck_facts_ck_facts_positive_scale CHECK (scale > 0);

ALTER TABLE facts ADD CONSTRAINT ck_facts_ck_facts_confidence CHECK (confidence >= 0 AND confidence <= 1);

ALTER TABLE facts ADD CONSTRAINT ck_facts_ck_facts_finite_value CHECK (value_num NOT IN ('NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric));

ALTER TABLE facts ADD CONSTRAINT ck_facts_ck_facts_period_start CHECK (period_start IS NULL OR (period_start <= period_end AND period_type <> 'point_in_time'));

UPDATE alembic_version SET version_num='eaf5d156c274' WHERE alembic_version.version_num = 'd9f4c045b163';

INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
-- Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events

ALTER TABLE ingest_jobs ADD COLUMN filename VARCHAR(300);

ALTER TABLE ingest_jobs ADD COLUMN source_data BYTEA;

ALTER TABLE ingest_jobs ADD COLUMN embed_requested BOOLEAN DEFAULT false NOT NULL;

ALTER TABLE ingest_jobs ADD COLUMN event_seq INTEGER DEFAULT 0 NOT NULL;

ALTER TABLE ingest_jobs ADD COLUMN trace_id VARCHAR(128);

ALTER TABLE ingest_jobs ADD COLUMN owner_token VARCHAR(36);

CREATE TABLE ingest_events (
    job_id UUID NOT NULL,
    event_id INTEGER NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_ingest_events PRIMARY KEY (job_id, event_id),
    CONSTRAINT fk_ingest_events_job_id_ingest_jobs FOREIGN KEY(job_id) REFERENCES ingest_jobs (job_id) ON DELETE CASCADE
);

ALTER TABLE documents DROP CONSTRAINT ck_documents_source_kind;

ALTER TABLE documents ADD CONSTRAINT ck_documents_source_kind CHECK (source_kind IN ('html_filing', 'native_pdf', 'unknown', 'scanned_pdf'));

ALTER TABLE documents DROP CONSTRAINT ck_documents_extractor;

ALTER TABLE documents ADD CONSTRAINT ck_documents_extractor CHECK (extractor IN ('html_table', 'pdf_lines', 'pdf_text', 'rapidocr'));

ALTER TABLE tables DROP CONSTRAINT ck_tables_extractor;

ALTER TABLE tables ADD CONSTRAINT ck_tables_extractor CHECK (extractor IN ('html_table', 'pdf_lines', 'pdf_text', 'rapidocr'));

UPDATE alembic_version SET version_num='20260930_1600_p1_ingest_events' WHERE alembic_version.version_num = 'eaf5d156c274';

COMMIT;

```

<a id="run-011"></a>

## 实现检查：修正适配接口后的类型检查

- 开始时间（UTC）：`2026-09-30T07:49:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' 'scripts\dev.py' typecheck`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `82c19da108b0479b756d881de91a3dc77646859871a95f4ce869778009c7846a`。

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 156 source files
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
```

<a id="run-012"></a>

## 迁移：隔离 schema 升级、降级、再升级及回滚

- 开始时间（UTC）：`2026-09-30T07:51:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' 'scripts\p1_migration_probe.py'`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `2c8aa8175f5184ae05272378477108dea749564656a4df01442a390b16694811`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 20260930_1600_p1_ingest_events -> eaf5d156c274, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
P1 migration roundtrip: PASS；升级/降级/再升级与 OCR CHECK 通过。
ROLLBACK: PASS；临时 schema 不存在，未降级开发库。
```

<a id="run-013"></a>

## 实现回归：真实 HTTP、SSE、幂等、向量续跑与来源输入防线

- 开始时间（UTC）：`2026-09-30T07:55:28+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest -o addopts= tests/test_ingest_jobs_integration.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `53f8b09ae3dc1690e34859d6379062d61d16cca29ebdccd8f467795eb6497893`。

```text
============================= test session starts =============================
platform win32 -- Python 3.11.16, pytest-9.1.1, pluggy-1.6.0
cachedir: var\p1-full-pytest-cache
rootdir: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend
configfile: pyproject.toml
plugins: anyio-4.15.1, platformdirs-4.12.2, asyncio-1.4.0, cov-7.1.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collected 5 items

tests\test_ingest_jobs_integration.py FFFFF                              [100%]

================================== FAILURES ===================================
_____________ test_http_real_source_store_preview_sse_and_replay ______________

self = <sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_cursor object at 0x00000201DF22BEE0>
operation = 'INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, e...R, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at'
parameters = (UUID('a8c9fcab-19a6-4c5b-8c18-11c526d38e1d'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)

    async def _prepare_and_execute(self, operation, parameters):
        adapt_connection = self._adapt_connection

        async with adapt_connection._execute_mutex:
            if not adapt_connection._started:
                await adapt_connection._start_transaction()

            if parameters is None:
                parameters = ()

            try:
>               prepared_stmt, attributes = await adapt_connection._prepare(
                    operation, self._invalidate_schema_cache_asof
                )

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:526:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:773: in _prepare
    prepared_stmt = await self._connection.prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:638: in prepare
    return await self._prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:657: in _prepare
    stmt = await self._get_statement(
var\p1-full\Lib\site-packages\asyncpg\connection.py:443: in _get_statement
    statement = await self._protocol.prepare(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

>   ???
E   asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

asyncpg/protocol/protocol.pyx:165: UndefinedColumnError

The above exception was the direct cause of the following exception:

self = <sqlalchemy.engine.base.Connection object at 0x00000201DF2FA8D0>
dialect = <sqlalchemy.dialects.postgresql.asyncpg.PGDialect_asyncpg object at 0x00000201DED6A5D0>
context = <sqlalchemy.dialects.postgresql.asyncpg.PGExecutionContext_asyncpg object at 0x00000201DF2FAF90>
statement = <sqlalchemy.dialects.postgresql.asyncpg.PGCompiler_asyncpg object at 0x00000201DF2FAF50>
parameters = [(UUID('a8c9fcab-19a6-4c5b-8c18-11c526d38e1d'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)]

    def _exec_single_context(
        self,
        dialect: Dialect,
        context: ExecutionContext,
        statement: Union[str, Compiled],
        parameters: Optional[_AnyMultiExecuteParams],
    ) -> CursorResult[Any]:
        """continue the _execute_context() method for a single DBAPI
        cursor.execute() or cursor.executemany() call.

        """
        if dialect.bind_typing is BindTyping.SETINPUTSIZES:
            generic_setinputsizes = context._prepare_set_input_sizes()

            if generic_setinputsizes:
                try:
                    dialect.do_set_input_sizes(
                        context.cursor, generic_setinputsizes, context
                    )
                except BaseException as e:
                    self._handle_dbapi_exception(
                        e, str(statement), parameters, None, context
                    )

        cursor, str_statement, parameters = (
            context.cursor,
            context.statement,
            context.parameters,
        )

        effective_parameters: Optional[_AnyExecuteParams]

        if not context.executemany:
            effective_parameters = parameters[0]
        else:
            effective_parameters = parameters

        if self._has_events or self.engine._has_events:
            for fn in self.dispatch.before_cursor_execute:
                str_statement, effective_parameters = fn(
                    self,
                    cursor,
                    str_statement,
                    effective_parameters,
                    context,
                    context.executemany,
                )

        if self._echo:
            self._log_info(str_statement)

            stats = context._get_cache_stats()

            if not self.engine.hide_parameters:
                self._log_info(
                    "[%s] %r",
                    stats,
                    sql_util._repr_params(
                        effective_parameters,
                        batches=10,
                        ismulti=context.executemany,
                    ),
                )
            else:
                self._log_info(
                    "[%s] [SQL parameters hidden due to hide_parameters=True]",
                    stats,
                )

        evt_handled: bool = False
        try:
            if context.execute_style is ExecuteStyle.EXECUTEMANY:
                effective_parameters = cast(
                    "_CoreMultiExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_executemany:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_executemany(
                        cursor,
                        str_statement,
                        effective_parameters,
                        context,
                    )
            elif not effective_parameters and context.no_parameters:
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute_no_params:
                        if fn(cursor, str_statement, context):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_execute_no_params(
                        cursor, str_statement, context
                    )
            else:
                effective_parameters = cast(
                    "_CoreSingleExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
>                   self.dialect.do_execute(
                        cursor, str_statement, effective_parameters, context
                    )

var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DEA70>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError

The above exception was the direct cause of the following exception:

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x00000201DEB58BC0>, autoflush=False, expire_on_commit=False)

    async def test_http_real_source_store_preview_sse_and_replay(factory):
        app = create_app(make_env(), configure_logging=False, load_db_overrides=False,
            ingest_session_factory=factory)
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://fixture",
        ) as client:
>           response = await client.post("/api/v1/documents", files={"file": ("jpm.htm", REAL_HTML)})
                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_jobs_integration.py:95:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\httpx\_client.py:1859: in post
    return await self.request(
var\p1-full\Lib\site-packages\httpx\_client.py:1540: in request
    return await self.send(request, auth=auth, follow_redirects=follow_redirects)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\httpx\_client.py:1629: in send
    response = await self._send_handling_auth(
var\p1-full\Lib\site-packages\httpx\_client.py:1657: in _send_handling_auth
    response = await self._send_handling_redirects(
var\p1-full\Lib\site-packages\httpx\_client.py:1694: in _send_handling_redirects
    response = await self._send_single_request(request)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\httpx\_client.py:1730: in _send_single_request
    response = await transport.handle_async_request(request)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\httpx\_transports\asgi.py:170: in handle_async_request
    await self.app(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\applications.py:1215: in __call__
    await super().__call__(scope, receive, send)
var\p1-full\Lib\site-packages\starlette\applications.py:96: in __call__
    await self.middleware_stack(scope, receive, send)
var\p1-full\Lib\site-packages\starlette\middleware\errors.py:186: in __call__
    raise exc
var\p1-full\Lib\site-packages\starlette\middleware\errors.py:164: in __call__
    await self.app(scope, receive, _send)
var\p1-full\Lib\site-packages\fastapi\telemetry\_asgi.py:151: in __call__
    await self.app(scope, receive, send)
app\api\middleware\trace.py:116: in __call__
    await self.app(scope, receive, send_wrapper)
app\api\middleware\timeout.py:89: in __call__
    await self.app(scope, receive, send_wrapper)
var\p1-full\Lib\site-packages\starlette\middleware\exceptions.py:63: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
var\p1-full\Lib\site-packages\starlette\_exception_handler.py:53: in wrapped_app
    raise exc
var\p1-full\Lib\site-packages\starlette\_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
var\p1-full\Lib\site-packages\fastapi\middleware\asyncexitstack.py:18: in __call__
    await self.app(scope, receive, send)
var\p1-full\Lib\site-packages\starlette\routing.py:676: in __call__
    await self.middleware_stack(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:2786: in app
    await route.handle(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:1817: in handle
    await self.original_router.handle(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:2869: in handle
    await included_router._handle_selected(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:1843: in _handle_selected
    await original_route.handle(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:1308: in handle
    await effective_context.app(scope, receive, send)
var\p1-full\Lib\site-packages\fastapi\routing.py:165: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
var\p1-full\Lib\site-packages\starlette\_exception_handler.py:53: in wrapped_app
    raise exc
var\p1-full\Lib\site-packages\starlette\_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
var\p1-full\Lib\site-packages\fastapi\routing.py:151: in app
    response = await f(request)
               ^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\fastapi\routing.py:727: in app
    raw_response = await run_endpoint_function(
var\p1-full\Lib\site-packages\fastapi\routing.py:360: in run_endpoint_function
    return await dependant.call(**values)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\api\envelope.py:113: in async_wrapper
    return _wrap(await endpoint(*args, **kwargs))
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
app\api\routers\documents.py:57: in upload_document
    job = await submit_job(
app\ingest\jobs.py:112: in submit_job
    await session.flush()
var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:203: in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:94: in save_obj
    _emit_insert_statements(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:1234: in _emit_insert_statements
    result = connection.execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1421: in execute
    return meth(
var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py:526: in _execute_on_connection
    return connection._execute_clauseelement(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1643: in _execute_clauseelement
    ret = self._execute_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1848: in _execute_context
    return self._exec_single_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1988: in _exec_single_context
    self._handle_dbapi_exception(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:2365: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969: in _exec_single_context
    self.dialect.do_execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DEA70>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
E                   [SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
E                   [parameters: (UUID('a8c9fcab-19a6-4c5b-8c18-11c526d38e1d'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', 1, None, 'jpm.htm', b'<table style="border-collapse:collapse;display:inline-table;margin-bottom:5pt;vertical-align:text-bottom;width:100.000%"><tr><td style="width:1.0%"/ ... (7050 characters truncated) ... 00%">&#160;</span></td><td style="border-bottom:1.5pt solid #000000;padding:2px 1pt 2px 0;text-align:right;vertical-align:bottom"/></td></tr></table>', False, 0, '88ad2817ceeda6760dd3b5de830e5475', None, None)]
E                   (Background on this error at: https://sqlalche.me/e/20/f405)

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError
------------------------------ Captured log call ------------------------------
ERROR    fintrace.access:trace.py:145 request
ERROR    fintrace.error:errors.py:227 unhandled_exception
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 526, in _prepare_and_execute
    prepared_stmt, attributes = await adapt_connection._prepare(
                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 773, in _prepare
    prepared_stmt = await self._connection.prepare(
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\asyncpg\connection.py", line 638, in prepare
    return await self._prepare(
           ^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\asyncpg\connection.py", line 657, in _prepare
    stmt = await self._get_statement(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\asyncpg\connection.py", line 443, in _get_statement
    statement = await self._protocol.prepare(
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "asyncpg/protocol/protocol.pyx", line 165, in prepare
asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1969, in _exec_single_context
    self.dialect.do_execute(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py", line 952, in do_execute
    cursor.execute(statement, parameters)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 585, in execute
    self._adapt_connection.await_(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 132, in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 196, in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 563, in _prepare_and_execute
    self._handle_exception(error)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 513, in _handle_exception
    self._adapt_connection._handle_exception(error)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 797, in _handle_exception
    raise translated_error from error
sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\middleware\errors.py", line 164, in __call__
    await self.app(scope, receive, _send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\telemetry\_asgi.py", line 151, in __call__
    await self.app(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\api\middleware\trace.py", line 116, in __call__
    await self.app(scope, receive, send_wrapper)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\api\middleware\timeout.py", line 89, in __call__
    await self.app(scope, receive, send_wrapper)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\middleware\exceptions.py", line 63, in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\_exception_handler.py", line 53, in wrapped_app
    raise exc
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\_exception_handler.py", line 42, in wrapped_app
    await app(scope, receive, sender)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\middleware\asyncexitstack.py", line 18, in __call__
    await self.app(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\routing.py", line 676, in __call__
    await self.middleware_stack(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 2786, in app
    await route.handle(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 1817, in handle
    await self.original_router.handle(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 2869, in handle
    await included_router._handle_selected(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 1843, in _handle_selected
    await original_route.handle(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 1308, in handle
    await effective_context.app(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 165, in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\_exception_handler.py", line 53, in wrapped_app
    raise exc
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\starlette\_exception_handler.py", line 42, in wrapped_app
    await app(scope, receive, sender)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 151, in app
    response = await f(request)
               ^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 727, in app
    raw_response = await run_endpoint_function(
                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\routing.py", line 360, in run_endpoint_function
    return await dependant.call(**values)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\api\envelope.py", line 113, in async_wrapper
    return _wrap(await endpoint(*args, **kwargs))
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\api\routers\documents.py", line 57, in upload_document
    job = await submit_job(
          ^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\ingest\jobs.py", line 112, in submit_job
    await session.flush()
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py", line 787, in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 203, in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py", line 4353, in flush
    self._flush(objects)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py", line 4488, in _flush
    with util.safe_reraise():
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py", line 4449, in _flush
    flush_context.execute()
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py", line 465, in execute
    rec.execute(self)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py", line 641, in execute
    util.preloaded.orm_persistence.save_obj(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py", line 94, in save_obj
    _emit_insert_statements(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py", line 1234, in _emit_insert_statements
    result = connection.execute(
             ^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1421, in execute
    return meth(
           ^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py", line 526, in _execute_on_connection
    return connection._execute_clauseelement(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1643, in _execute_clauseelement
    ret = self._execute_context(
          ^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1848, in _execute_context
    return self._exec_single_context(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1988, in _exec_single_context
    self._handle_dbapi_exception(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 2365, in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py", line 1969, in _exec_single_context
    self.dialect.do_execute(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py", line 952, in do_execute
    cursor.execute(statement, parameters)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 585, in execute
    self._adapt_connection.await_(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 132, in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py", line 196, in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 563, in _prepare_and_execute
    self._handle_exception(error)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 513, in _handle_exception
    self._adapt_connection._handle_exception(error)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py", line 797, in _handle_exception
    raise translated_error from error
sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
[SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
[parameters: (UUID('a8c9fcab-19a6-4c5b-8c18-11c526d38e1d'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', 1, None, 'jpm.htm', b'<table style="border-collapse:collapse;display:inline-table;margin-bottom:5pt;vertical-align:text-bottom;width:100.000%"><tr><td style="width:1.0%"/ ... (7050 characters truncated) ... 00%">&#160;</span></td><td style="border-bottom:1.5pt solid #000000;padding:2px 1pt 2px 0;text-align:right;vertical-align:bottom"/></td></tr></table>', False, 0, '88ad2817ceeda6760dd3b5de830e5475', None, None)]
(Background on this error at: https://sqlalche.me/e/20/f405)
________________ test_active_file_identity_and_option_conflict ________________

self = <sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_cursor object at 0x00000201DF2F1600>
operation = 'INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, e...R, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at'
parameters = (UUID('c7de57b9-e3a6-4572-903c-837ed0a3e747'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)

    async def _prepare_and_execute(self, operation, parameters):
        adapt_connection = self._adapt_connection

        async with adapt_connection._execute_mutex:
            if not adapt_connection._started:
                await adapt_connection._start_transaction()

            if parameters is None:
                parameters = ()

            try:
>               prepared_stmt, attributes = await adapt_connection._prepare(
                    operation, self._invalidate_schema_cache_asof
                )

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:526:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:773: in _prepare
    prepared_stmt = await self._connection.prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:638: in prepare
    return await self._prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:657: in _prepare
    stmt = await self._get_statement(
var\p1-full\Lib\site-packages\asyncpg\connection.py:443: in _get_statement
    statement = await self._protocol.prepare(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

>   ???
E   asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

asyncpg/protocol/protocol.pyx:165: UndefinedColumnError

The above exception was the direct cause of the following exception:

self = <sqlalchemy.engine.base.Connection object at 0x00000201E0F59350>
dialect = <sqlalchemy.dialects.postgresql.asyncpg.PGDialect_asyncpg object at 0x00000201E15B9A90>
context = <sqlalchemy.dialects.postgresql.asyncpg.PGExecutionContext_asyncpg object at 0x00000201E0F59690>
statement = <sqlalchemy.dialects.postgresql.asyncpg.PGCompiler_asyncpg object at 0x00000201E0F596D0>
parameters = [(UUID('c7de57b9-e3a6-4572-903c-837ed0a3e747'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)]

    def _exec_single_context(
        self,
        dialect: Dialect,
        context: ExecutionContext,
        statement: Union[str, Compiled],
        parameters: Optional[_AnyMultiExecuteParams],
    ) -> CursorResult[Any]:
        """continue the _execute_context() method for a single DBAPI
        cursor.execute() or cursor.executemany() call.

        """
        if dialect.bind_typing is BindTyping.SETINPUTSIZES:
            generic_setinputsizes = context._prepare_set_input_sizes()

            if generic_setinputsizes:
                try:
                    dialect.do_set_input_sizes(
                        context.cursor, generic_setinputsizes, context
                    )
                except BaseException as e:
                    self._handle_dbapi_exception(
                        e, str(statement), parameters, None, context
                    )

        cursor, str_statement, parameters = (
            context.cursor,
            context.statement,
            context.parameters,
        )

        effective_parameters: Optional[_AnyExecuteParams]

        if not context.executemany:
            effective_parameters = parameters[0]
        else:
            effective_parameters = parameters

        if self._has_events or self.engine._has_events:
            for fn in self.dispatch.before_cursor_execute:
                str_statement, effective_parameters = fn(
                    self,
                    cursor,
                    str_statement,
                    effective_parameters,
                    context,
                    context.executemany,
                )

        if self._echo:
            self._log_info(str_statement)

            stats = context._get_cache_stats()

            if not self.engine.hide_parameters:
                self._log_info(
                    "[%s] %r",
                    stats,
                    sql_util._repr_params(
                        effective_parameters,
                        batches=10,
                        ismulti=context.executemany,
                    ),
                )
            else:
                self._log_info(
                    "[%s] [SQL parameters hidden due to hide_parameters=True]",
                    stats,
                )

        evt_handled: bool = False
        try:
            if context.execute_style is ExecuteStyle.EXECUTEMANY:
                effective_parameters = cast(
                    "_CoreMultiExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_executemany:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_executemany(
                        cursor,
                        str_statement,
                        effective_parameters,
                        context,
                    )
            elif not effective_parameters and context.no_parameters:
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute_no_params:
                        if fn(cursor, str_statement, context):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_execute_no_params(
                        cursor, str_statement, context
                    )
            else:
                effective_parameters = cast(
                    "_CoreSingleExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
>                   self.dialect.do_execute(
                        cursor, str_statement, effective_parameters, context
                    )

var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF7C15D0>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError

The above exception was the direct cause of the following exception:

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x00000201E15BAE40>, autoflush=False, expire_on_commit=False)

    async def test_active_file_identity_and_option_conflict(factory):
        kwargs = {"data": REAL_HTML, "filename": "jpm.htm", "embed": False, "trace_id": "fixture-trace"}
>       first, second = await asyncio.gather(submit_job(factory, **kwargs), submit_job(factory, **kwargs))
                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_jobs_integration.py:123:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\jobs.py:112: in submit_job
    await session.flush()
var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:203: in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:94: in save_obj
    _emit_insert_statements(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:1234: in _emit_insert_statements
    result = connection.execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1421: in execute
    return meth(
var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py:526: in _execute_on_connection
    return connection._execute_clauseelement(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1643: in _execute_clauseelement
    ret = self._execute_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1848: in _execute_context
    return self._exec_single_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1988: in _exec_single_context
    self._handle_dbapi_exception(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:2365: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969: in _exec_single_context
    self.dialect.do_execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF7C15D0>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
E                   [SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
E                   [parameters: (UUID('c7de57b9-e3a6-4572-903c-837ed0a3e747'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', 1, None, 'jpm.htm', b'<table style="border-collapse:collapse;display:inline-table;margin-bottom:5pt;vertical-align:text-bottom;width:100.000%"><tr><td style="width:1.0%"/ ... (7050 characters truncated) ... 00%">&#160;</span></td><td style="border-bottom:1.5pt solid #000000;padding:2px 1pt 2px 0;text-align:right;vertical-align:bottom"/></td></tr></table>', False, 0, 'fixture-trace', None, None)]
E                   (Background on this error at: https://sqlalche.me/e/20/f405)

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError
______ test_embedding_partial_commit_retry_uses_real_persisted_watermark ______

self = <sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_cursor object at 0x00000201DFA07EE0>
operation = 'INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, e...R, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at'
parameters = (UUID('b011038e-0687-4322-99de-cacf89740a93'), 'ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f', None, 'pending', 'parse', '{}', ...)

    async def _prepare_and_execute(self, operation, parameters):
        adapt_connection = self._adapt_connection

        async with adapt_connection._execute_mutex:
            if not adapt_connection._started:
                await adapt_connection._start_transaction()

            if parameters is None:
                parameters = ()

            try:
>               prepared_stmt, attributes = await adapt_connection._prepare(
                    operation, self._invalidate_schema_cache_asof
                )

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:526:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:773: in _prepare
    prepared_stmt = await self._connection.prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:638: in prepare
    return await self._prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:657: in _prepare
    stmt = await self._get_statement(
var\p1-full\Lib\site-packages\asyncpg\connection.py:443: in _get_statement
    statement = await self._protocol.prepare(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

>   ???
E   asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

asyncpg/protocol/protocol.pyx:165: UndefinedColumnError

The above exception was the direct cause of the following exception:

self = <sqlalchemy.engine.base.Connection object at 0x00000201E14C6A50>
dialect = <sqlalchemy.dialects.postgresql.asyncpg.PGDialect_asyncpg object at 0x00000201E160D2D0>
context = <sqlalchemy.dialects.postgresql.asyncpg.PGExecutionContext_asyncpg object at 0x00000201E1396750>
statement = <sqlalchemy.dialects.postgresql.asyncpg.PGCompiler_asyncpg object at 0x00000201E1395ED0>
parameters = [(UUID('b011038e-0687-4322-99de-cacf89740a93'), 'ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f', None, 'pending', 'parse', '{}', ...)]

    def _exec_single_context(
        self,
        dialect: Dialect,
        context: ExecutionContext,
        statement: Union[str, Compiled],
        parameters: Optional[_AnyMultiExecuteParams],
    ) -> CursorResult[Any]:
        """continue the _execute_context() method for a single DBAPI
        cursor.execute() or cursor.executemany() call.

        """
        if dialect.bind_typing is BindTyping.SETINPUTSIZES:
            generic_setinputsizes = context._prepare_set_input_sizes()

            if generic_setinputsizes:
                try:
                    dialect.do_set_input_sizes(
                        context.cursor, generic_setinputsizes, context
                    )
                except BaseException as e:
                    self._handle_dbapi_exception(
                        e, str(statement), parameters, None, context
                    )

        cursor, str_statement, parameters = (
            context.cursor,
            context.statement,
            context.parameters,
        )

        effective_parameters: Optional[_AnyExecuteParams]

        if not context.executemany:
            effective_parameters = parameters[0]
        else:
            effective_parameters = parameters

        if self._has_events or self.engine._has_events:
            for fn in self.dispatch.before_cursor_execute:
                str_statement, effective_parameters = fn(
                    self,
                    cursor,
                    str_statement,
                    effective_parameters,
                    context,
                    context.executemany,
                )

        if self._echo:
            self._log_info(str_statement)

            stats = context._get_cache_stats()

            if not self.engine.hide_parameters:
                self._log_info(
                    "[%s] %r",
                    stats,
                    sql_util._repr_params(
                        effective_parameters,
                        batches=10,
                        ismulti=context.executemany,
                    ),
                )
            else:
                self._log_info(
                    "[%s] [SQL parameters hidden due to hide_parameters=True]",
                    stats,
                )

        evt_handled: bool = False
        try:
            if context.execute_style is ExecuteStyle.EXECUTEMANY:
                effective_parameters = cast(
                    "_CoreMultiExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_executemany:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_executemany(
                        cursor,
                        str_statement,
                        effective_parameters,
                        context,
                    )
            elif not effective_parameters and context.no_parameters:
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute_no_params:
                        if fn(cursor, str_statement, context):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_execute_no_params(
                        cursor, str_statement, context
                    )
            else:
                effective_parameters = cast(
                    "_CoreSingleExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
>                   self.dialect.do_execute(
                        cursor, str_statement, effective_parameters, context
                    )

var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DE6B0>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError

The above exception was the direct cause of the following exception:

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x00000201E160C100>, autoflush=False, expire_on_commit=False)

    async def test_embedding_partial_commit_retry_uses_real_persisted_watermark(factory):
        data = (ROOT / "backend/var/samples/html/aapl-10k.htm").read_bytes()
>       job = await submit_job(factory, data=data, filename="aapl.htm", embed=True, trace_id="fixture-trace")
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_jobs_integration.py:134:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\jobs.py:112: in submit_job
    await session.flush()
var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:203: in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:94: in save_obj
    _emit_insert_statements(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:1234: in _emit_insert_statements
    result = connection.execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1421: in execute
    return meth(
var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py:526: in _execute_on_connection
    return connection._execute_clauseelement(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1643: in _execute_clauseelement
    ret = self._execute_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1848: in _execute_context
    return self._exec_single_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1988: in _exec_single_context
    self._handle_dbapi_exception(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:2365: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969: in _exec_single_context
    self.dialect.do_execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DE6B0>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
E                   [SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
E                   [parameters: (UUID('b011038e-0687-4322-99de-cacf89740a93'), 'ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f', None, 'pending', 'parse', '{}', 1, None, 'aapl.htm', b'<?xml version=\'1.0\' encoding=\'ASCII\'?>\n<!--XBRL Document Created with the Workiva Platform-->\n<!--Copyright 2025 Workiva-->\n<!--r:b93d322a-f6 ... (1526859 characters truncated) ... ></div></div></div><script type="text/javascript"  src="/X0L2wG6IjbWT/rmO68lCl6t/Vj/9tQ9tXD8zmQc6fiL/dnwZFnQB/EU8SCV/gpfHo"></script></body></html>\n', True, 0, 'fixture-trace', None, None)]
E                   (Background on this error at: https://sqlalche.me/e/20/f405)

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError
___________ test_running_job_recovers_and_stale_owner_cannot_write ____________

self = <sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_cursor object at 0x00000201DF278E80>
operation = 'INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, e...R, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at'
parameters = (UUID('299cc633-4a8b-42dd-a0ea-5f49841c6523'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)

    async def _prepare_and_execute(self, operation, parameters):
        adapt_connection = self._adapt_connection

        async with adapt_connection._execute_mutex:
            if not adapt_connection._started:
                await adapt_connection._start_transaction()

            if parameters is None:
                parameters = ()

            try:
>               prepared_stmt, attributes = await adapt_connection._prepare(
                    operation, self._invalidate_schema_cache_asof
                )

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:526:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:773: in _prepare
    prepared_stmt = await self._connection.prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:638: in prepare
    return await self._prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:657: in _prepare
    stmt = await self._get_statement(
var\p1-full\Lib\site-packages\asyncpg\connection.py:443: in _get_statement
    statement = await self._protocol.prepare(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

>   ???
E   asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

asyncpg/protocol/protocol.pyx:165: UndefinedColumnError

The above exception was the direct cause of the following exception:

self = <sqlalchemy.engine.base.Connection object at 0x00000201E0BED290>
dialect = <sqlalchemy.dialects.postgresql.asyncpg.PGDialect_asyncpg object at 0x00000201DF9E6610>
context = <sqlalchemy.dialects.postgresql.asyncpg.PGExecutionContext_asyncpg object at 0x00000201E0BEF750>
statement = <sqlalchemy.dialects.postgresql.asyncpg.PGCompiler_asyncpg object at 0x00000201E0BEF910>
parameters = [(UUID('299cc633-4a8b-42dd-a0ea-5f49841c6523'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)]

    def _exec_single_context(
        self,
        dialect: Dialect,
        context: ExecutionContext,
        statement: Union[str, Compiled],
        parameters: Optional[_AnyMultiExecuteParams],
    ) -> CursorResult[Any]:
        """continue the _execute_context() method for a single DBAPI
        cursor.execute() or cursor.executemany() call.

        """
        if dialect.bind_typing is BindTyping.SETINPUTSIZES:
            generic_setinputsizes = context._prepare_set_input_sizes()

            if generic_setinputsizes:
                try:
                    dialect.do_set_input_sizes(
                        context.cursor, generic_setinputsizes, context
                    )
                except BaseException as e:
                    self._handle_dbapi_exception(
                        e, str(statement), parameters, None, context
                    )

        cursor, str_statement, parameters = (
            context.cursor,
            context.statement,
            context.parameters,
        )

        effective_parameters: Optional[_AnyExecuteParams]

        if not context.executemany:
            effective_parameters = parameters[0]
        else:
            effective_parameters = parameters

        if self._has_events or self.engine._has_events:
            for fn in self.dispatch.before_cursor_execute:
                str_statement, effective_parameters = fn(
                    self,
                    cursor,
                    str_statement,
                    effective_parameters,
                    context,
                    context.executemany,
                )

        if self._echo:
            self._log_info(str_statement)

            stats = context._get_cache_stats()

            if not self.engine.hide_parameters:
                self._log_info(
                    "[%s] %r",
                    stats,
                    sql_util._repr_params(
                        effective_parameters,
                        batches=10,
                        ismulti=context.executemany,
                    ),
                )
            else:
                self._log_info(
                    "[%s] [SQL parameters hidden due to hide_parameters=True]",
                    stats,
                )

        evt_handled: bool = False
        try:
            if context.execute_style is ExecuteStyle.EXECUTEMANY:
                effective_parameters = cast(
                    "_CoreMultiExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_executemany:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_executemany(
                        cursor,
                        str_statement,
                        effective_parameters,
                        context,
                    )
            elif not effective_parameters and context.no_parameters:
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute_no_params:
                        if fn(cursor, str_statement, context):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_execute_no_params(
                        cursor, str_statement, context
                    )
            else:
                effective_parameters = cast(
                    "_CoreSingleExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
>                   self.dialect.do_execute(
                        cursor, str_statement, effective_parameters, context
                    )

var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF7C2020>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError

The above exception was the direct cause of the following exception:

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x00000201DF9E7E80>, autoflush=False, expire_on_commit=False)

    async def test_running_job_recovers_and_stale_owner_cannot_write(factory):
>       job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_jobs_integration.py:163:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\jobs.py:112: in submit_job
    await session.flush()
var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:203: in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:94: in save_obj
    _emit_insert_statements(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:1234: in _emit_insert_statements
    result = connection.execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1421: in execute
    return meth(
var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py:526: in _execute_on_connection
    return connection._execute_clauseelement(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1643: in _execute_clauseelement
    ret = self._execute_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1848: in _execute_context
    return self._exec_single_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1988: in _exec_single_context
    self._handle_dbapi_exception(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:2365: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969: in _exec_single_context
    self.dialect.do_execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF7C2020>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
E                   [SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
E                   [parameters: (UUID('299cc633-4a8b-42dd-a0ea-5f49841c6523'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', 1, None, 'jpm.htm', b'<table style="border-collapse:collapse;display:inline-table;margin-bottom:5pt;vertical-align:text-bottom;width:100.000%"><tr><td style="width:1.0%"/ ... (7050 characters truncated) ... 00%">&#160;</span></td><td style="border-bottom:1.5pt solid #000000;padding:2px 1pt 2px 0;text-align:right;vertical-align:bottom"/></td></tr></table>', False, 0, None, None, None)]
E                   (Background on this error at: https://sqlalche.me/e/20/f405)

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError
__________ test_missing_or_tampered_persisted_input_fails_explicitly __________

self = <sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_cursor object at 0x00000201DF71D960>
operation = 'INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, e...R, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at'
parameters = (UUID('d0210211-58a6-4579-b9eb-be7cd3f1b0ed'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)

    async def _prepare_and_execute(self, operation, parameters):
        adapt_connection = self._adapt_connection

        async with adapt_connection._execute_mutex:
            if not adapt_connection._started:
                await adapt_connection._start_transaction()

            if parameters is None:
                parameters = ()

            try:
>               prepared_stmt, attributes = await adapt_connection._prepare(
                    operation, self._invalidate_schema_cache_asof
                )

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:526:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:773: in _prepare
    prepared_stmt = await self._connection.prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:638: in prepare
    return await self._prepare(
var\p1-full\Lib\site-packages\asyncpg\connection.py:657: in _prepare
    stmt = await self._get_statement(
var\p1-full\Lib\site-packages\asyncpg\connection.py:443: in _get_statement
    statement = await self._protocol.prepare(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

>   ???
E   asyncpg.exceptions.UndefinedColumnError: column "filename" of relation "ingest_jobs" does not exist

asyncpg/protocol/protocol.pyx:165: UndefinedColumnError

The above exception was the direct cause of the following exception:

self = <sqlalchemy.engine.base.Connection object at 0x00000201E15F6950>
dialect = <sqlalchemy.dialects.postgresql.asyncpg.PGDialect_asyncpg object at 0x00000201E15DD310>
context = <sqlalchemy.dialects.postgresql.asyncpg.PGExecutionContext_asyncpg object at 0x00000201E15F48D0>
statement = <sqlalchemy.dialects.postgresql.asyncpg.PGCompiler_asyncpg object at 0x00000201E15F4D90>
parameters = [(UUID('d0210211-58a6-4579-b9eb-be7cd3f1b0ed'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', ...)]

    def _exec_single_context(
        self,
        dialect: Dialect,
        context: ExecutionContext,
        statement: Union[str, Compiled],
        parameters: Optional[_AnyMultiExecuteParams],
    ) -> CursorResult[Any]:
        """continue the _execute_context() method for a single DBAPI
        cursor.execute() or cursor.executemany() call.

        """
        if dialect.bind_typing is BindTyping.SETINPUTSIZES:
            generic_setinputsizes = context._prepare_set_input_sizes()

            if generic_setinputsizes:
                try:
                    dialect.do_set_input_sizes(
                        context.cursor, generic_setinputsizes, context
                    )
                except BaseException as e:
                    self._handle_dbapi_exception(
                        e, str(statement), parameters, None, context
                    )

        cursor, str_statement, parameters = (
            context.cursor,
            context.statement,
            context.parameters,
        )

        effective_parameters: Optional[_AnyExecuteParams]

        if not context.executemany:
            effective_parameters = parameters[0]
        else:
            effective_parameters = parameters

        if self._has_events or self.engine._has_events:
            for fn in self.dispatch.before_cursor_execute:
                str_statement, effective_parameters = fn(
                    self,
                    cursor,
                    str_statement,
                    effective_parameters,
                    context,
                    context.executemany,
                )

        if self._echo:
            self._log_info(str_statement)

            stats = context._get_cache_stats()

            if not self.engine.hide_parameters:
                self._log_info(
                    "[%s] %r",
                    stats,
                    sql_util._repr_params(
                        effective_parameters,
                        batches=10,
                        ismulti=context.executemany,
                    ),
                )
            else:
                self._log_info(
                    "[%s] [SQL parameters hidden due to hide_parameters=True]",
                    stats,
                )

        evt_handled: bool = False
        try:
            if context.execute_style is ExecuteStyle.EXECUTEMANY:
                effective_parameters = cast(
                    "_CoreMultiExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_executemany:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_executemany(
                        cursor,
                        str_statement,
                        effective_parameters,
                        context,
                    )
            elif not effective_parameters and context.no_parameters:
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute_no_params:
                        if fn(cursor, str_statement, context):
                            evt_handled = True
                            break
                if not evt_handled:
                    self.dialect.do_execute_no_params(
                        cursor, str_statement, context
                    )
            else:
                effective_parameters = cast(
                    "_CoreSingleExecuteParams", effective_parameters
                )
                if self.dialect._has_events:
                    for fn in self.dialect.dispatch.do_execute:
                        if fn(
                            cursor,
                            str_statement,
                            effective_parameters,
                            context,
                        ):
                            evt_handled = True
                            break
                if not evt_handled:
>                   self.dialect.do_execute(
                        cursor, str_statement, effective_parameters, context
                    )

var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DF790>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.dialects.postgresql.asyncpg.AsyncAdapt_asyncpg_dbapi.ProgrammingError: <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError

The above exception was the direct cause of the following exception:

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x00000201E15DE2C0>, autoflush=False, expire_on_commit=False)

    async def test_missing_or_tampered_persisted_input_fails_explicitly(factory):
>       job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_ingest_jobs_integration.py:182:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
app\ingest\jobs.py:112: in submit_job
    await session.flush()
var\p1-full\Lib\site-packages\sqlalchemy\ext\asyncio\session.py:787: in flush
    await greenlet_spawn(self.sync_session.flush, objects=objects)
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:203: in greenlet_spawn
    result = context.switch(value)
             ^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4353: in flush
    self._flush(objects)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4488: in _flush
    with util.safe_reraise():
var\p1-full\Lib\site-packages\sqlalchemy\util\langhelpers.py:122: in __exit__
    raise exc_value.with_traceback(exc_tb)
var\p1-full\Lib\site-packages\sqlalchemy\orm\session.py:4449: in _flush
    flush_context.execute()
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:465: in execute
    rec.execute(self)
var\p1-full\Lib\site-packages\sqlalchemy\orm\unitofwork.py:641: in execute
    util.preloaded.orm_persistence.save_obj(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:94: in save_obj
    _emit_insert_statements(
var\p1-full\Lib\site-packages\sqlalchemy\orm\persistence.py:1234: in _emit_insert_statements
    result = connection.execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1421: in execute
    return meth(
var\p1-full\Lib\site-packages\sqlalchemy\sql\elements.py:526: in _execute_on_connection
    return connection._execute_clauseelement(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1643: in _execute_clauseelement
    ret = self._execute_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1848: in _execute_context
    return self._exec_single_context(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1988: in _exec_single_context
    self._handle_dbapi_exception(
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:2365: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
var\p1-full\Lib\site-packages\sqlalchemy\engine\base.py:1969: in _exec_single_context
    self.dialect.do_execute(
var\p1-full\Lib\site-packages\sqlalchemy\engine\default.py:952: in do_execute
    cursor.execute(statement, parameters)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:585: in execute
    self._adapt_connection.await_(
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:132: in await_only
    return current.parent.switch(awaitable)  # type: ignore[no-any-return,attr-defined] # noqa: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\util\_concurrency_py3k.py:196: in greenlet_spawn
    value = await result
            ^^^^^^^^^^^^
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:563: in _prepare_and_execute
    self._handle_exception(error)
var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:513: in _handle_exception
    self._adapt_connection._handle_exception(error)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <AdaptedConnection <asyncpg.connection.Connection object at 0x00000201DF1DF790>>
error = UndefinedColumnError('column "filename" of relation "ingest_jobs" does not exist')

    def _handle_exception(self, error):
        if self._connection.is_closed():
            self._transaction = None
            self._started = False

        if not isinstance(error, AsyncAdapt_asyncpg_dbapi.Error):
            exception_mapping = self.dbapi._asyncpg_error_translate

            for super_ in type(error).__mro__:
                if super_ in exception_mapping:
                    translated_error = exception_mapping[super_](
                        "%s: %s" % (type(error), error)
                    )
                    translated_error.pgcode = translated_error.sqlstate = (
                        getattr(error, "sqlstate", None)
                    )
>                   raise translated_error from error
E                   sqlalchemy.exc.ProgrammingError: (sqlalchemy.dialects.postgresql.asyncpg.ProgrammingError) <class 'asyncpg.exceptions.UndefinedColumnError'>: column "filename" of relation "ingest_jobs" does not exist
E                   [SQL: INSERT INTO ingest_jobs (job_id, file_hash, doc_id, status, stage, progress, attempt, error, filename, source_data, embed_requested, event_seq, trace_id, owner_token, finished_at) VALUES ($1::UUID, $2::VARCHAR, $3::UUID, $4, $5, $6::JSONB, $7::INTEGER, $8::VARCHAR, $9::VARCHAR, $10::BYTEA, $11::BOOLEAN, $12::INTEGER, $13::VARCHAR, $14::VARCHAR, $15::TIMESTAMP WITH TIME ZONE) RETURNING ingest_jobs.created_at, ingest_jobs.updated_at]
E                   [parameters: (UUID('d0210211-58a6-4579-b9eb-be7cd3f1b0ed'), 'a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823', None, 'pending', 'parse', '{}', 1, None, 'jpm.htm', b'<table style="border-collapse:collapse;display:inline-table;margin-bottom:5pt;vertical-align:text-bottom;width:100.000%"><tr><td style="width:1.0%"/ ... (7050 characters truncated) ... 00%">&#160;</span></td><td style="border-bottom:1.5pt solid #000000;padding:2px 1pt 2px 0;text-align:right;vertical-align:bottom"/></td></tr></table>', False, 0, None, None, None)]
E                   (Background on this error at: https://sqlalche.me/e/20/f405)

var\p1-full\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py:797: ProgrammingError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_ingest_jobs_integration.py::test_http_real_source_store_preview_sse_and_replay
FAILED tests/test_ingest_jobs_integration.py::test_active_file_identity_and_option_conflict
FAILED tests/test_ingest_jobs_integration.py::test_embedding_partial_commit_retry_uses_real_persisted_watermark
FAILED tests/test_ingest_jobs_integration.py::test_running_job_recovers_and_stale_owner_cannot_write
FAILED tests/test_ingest_jobs_integration.py::test_missing_or_tampered_persisted_input_fails_explicitly
======================== 5 failed, 1 warning in 4.74s =========================
```

<a id="run-014"></a>

## 实现回归：修正隔离 schema 的 public 可见性后重跑

- 开始时间（UTC）：`2026-09-30T07:56:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest -o addopts= --tb=short tests/test_ingest_jobs_integration.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `d96f4b8d9a8853c2bbed127c31d7d264a5da71955668168ad171c97053b4cbd2`。

```text
============================= test session starts =============================
platform win32 -- Python 3.11.16, pytest-9.1.1, pluggy-1.6.0
cachedir: var\p1-full-pytest-cache
rootdir: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend
configfile: pyproject.toml
plugins: anyio-4.15.1, platformdirs-4.12.2, asyncio-1.4.0, cov-7.1.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collected 5 items

tests\test_ingest_jobs_integration.py .....                              [100%]

============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 5 passed, 1 warning in 36.09s ========================
```

<a id="run-015"></a>

## 页级进度与现存向量水位：静态检查

- 开始时间（UTC）：`2026-09-30T08:10:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py lint`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `7630ccf53d54561470c91cc2206cd1858d213c4ba1998e9a4c690f2e28953f3a`。

```text
S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_holdout.py:35:13
   |
33 |         if path.exists() and sidecar.exists():
34 |             row = json.loads(sidecar.read_text(encoding="utf-8"))
35 |             assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
   |             ^^^^^^
36 |             rows.append(row)
37 |             continue
   |

BLE001 Do not catch blind exception: `Exception`
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_holdout.py:48:20
   |
46 |                 downloaded = (url, data)
47 |                 break
48 |             except Exception as exc:
   |                    ^^^^^^^^^
49 |                 print(json.dumps({"key": key, "source": url, "error": str(exc)}), flush=True)
50 |             time.sleep(0.5)
   |

E501 Line too long (110 > 100)
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_holdout.py:67:86
   |
65 |         print(json.dumps(row, ensure_ascii=False), flush=True)
66 |         time.sleep(0.5)
67 |     manifest = {"name": "p1-unseen-v1", "documents": rows, "policy": "不得用于本轮调参；失败保留，不能换样本"}
   |                                                                                                     ^^^^^^^^^^
68 |     target = ROOT / "backend/tests/fixtures/p1/holdout-v1.json"
69 |     target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
   |

Found 3 errors.
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
```

<a id="run-016"></a>

## 冻结未见文档来源，不调用生产解析器

- 开始时间（UTC）：`2026-09-30T08:10:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_freeze_holdout.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `bdfbc899ae783662def8cd6eea937d6a1cbc4bd7c8b61283cfc3adf683d6bdfa`。

```text
{"key": "meta-2024", "path": "backend/var/samples/p1-unseen/meta-2024.htm", "source_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm", "download_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "bytes": 2369878, "frozen_at": "2026-09-30T08:10:23+00:00", "split": "holdout", "production_parser_consumed": false, "expected_statements": ["balance_sheet", "income_statement", "cash_flow"]}
{"key": "wmt-2025", "path": "backend/var/samples/p1-unseen/wmt-2025.htm", "source_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm", "download_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "bytes": 2335187, "frozen_at": "2026-09-30T08:10:26+00:00", "split": "holdout", "production_parser_consumed": false, "expected_statements": ["balance_sheet", "income_statement", "cash_flow"]}
{"key": "cost-2025", "path": "backend/var/samples/p1-unseen/cost-2025.htm", "source_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm", "download_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "bytes": 1439071, "frozen_at": "2026-09-30T08:10:29+00:00", "split": "holdout", "production_parser_consumed": false, "expected_statements": ["balance_sheet", "income_statement", "cash_flow"]}
sealed_manifest=C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\tests\fixtures\p1\holdout-v1.json
```

<a id="run-017"></a>

## 准备原页派生输入与逐表人审候选包

- 开始时间（UTC）：`2026-09-30T08:15:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `bd9777fe1dc065f7b4d284cd1d8ab8181d80242fa578c87bb146d2a9c9cd90b3`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 139, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 78, in main
    raise ValueError("健康候选不足，保留现场并扩大原页选择")
ValueError: 健康候选不足，保留现场并扩大原页选择
```

<a id="run-018"></a>

## 页级进度代码：类型检查

- 开始时间（UTC）：`2026-09-30T08:15:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py typecheck`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `749adcd820dae01ef79a85a24babe12f0fbdea3e519bbd6c71498298df76ebb8`。

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 157 source files
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
```

<a id="run-019"></a>

## 按已验证的增量迁移升级开发库

- 开始时间（UTC）：`2026-09-30T08:16:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py migrate`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `9ee6bc0b89c5714433de649315758369b7d20c3d66a4d4fcdd23f0fc2a5089f2`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m alembic upgrade head
```

<a id="run-020"></a>

## 扩展财务附注原页以准备足额人审候选

- 开始时间（UTC）：`2026-09-30T08:15:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `9774ca990493b52f66528a72ead363a014f37a716bc213477e2908b50fc23e3c`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=0
600519: healthy_candidates=23
601318: healthy_candidates=0
{"review": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-review\\index.html", "healthy_candidates": 20, "fragment_candidates": 20, "derivatives": [{"path": "backend/var/p1-review/000001-text.pdf", "sha256": "477d5522c876ae9b0a8844ff31c0d2c9ce8ae1f3f4b6d10f841348b68c21f704", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "4c1a372fc981ec5658eefcbc732f438a19400b68ca86bed73757f7ca2229e0c9", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-text.pdf", "sha256": "1d794232eebafe208428ae3953a7a029d7ce026de856d2509e4e729c81b6f3f3", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "93ee390c7059eb14767a4bcb4879e18fdd7d3c47f681d42432a94f091647b0f1", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-text.pdf", "sha256": "853c0aa98b934ec3b9bd5d6a59fceac6551737c252bba8f9fb8b384a70231d9d", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "dd6ff6199b071d11769fc6cdf2e05a43b87ae3dca37591470d4de7d4513e7166", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}]}
```

<a id="run-021"></a>

## 视觉核对排除误识别正文：重新准备财务表候选

- 开始时间（UTC）：`2026-09-30T08:17:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `f6aa32ba3973995e93bf5a83ed5f8078616e89340b9dd9823672eab1e6672af3`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=0
600519: healthy_candidates=16
601318: healthy_candidates=0
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 143, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 82, in main
    raise ValueError("健康候选不足，保留现场并扩大原页选择")
ValueError: 健康候选不足，保留现场并扩大原页选择
```

<a id="run-022"></a>

## 覆盖三份报告的完整表候选，标签仍待人审

- 开始时间（UTC）：`2026-09-30T08:21:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `9fb8cf6095f7a8e8fcc7dcf1e9587cadfc9dc03ed565f5140d24dc04877d76f3`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=4
600519: healthy_candidates=8
601318: healthy_candidates=6
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 144, in <module>
    for index, (label, path, source, table) in enumerate(healthy + broken[:20], 1):
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py", line 83, in main
    if mode == "text"
^^^^^^^^^^^^^^^^^^^^^^
ValueError: 健康候选不足，保留现场并扩大原页选择
```

<a id="run-023"></a>

## 完成三份真实报告的足额人审候选与扫描输入封存

- 开始时间（UTC）：`2026-09-30T08:23:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `ee82d38fc62f1a94dd80d78a250fbaf8a1e112597da51cf123c6a6dfc34d13a8`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=4
600519: healthy_candidates=12
601318: healthy_candidates=6
{"review": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-review\\index.html", "healthy_candidates": 20, "fragment_candidates": 20, "derivatives": [{"path": "backend/var/p1-review/000001-text.pdf", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-text.pdf", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-text.pdf", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}]}
```

<a id="run-024"></a>

## 真实 Uvicorn 上传三类文档、终止进程后恢复、SSE 与幂等

- 开始时间（UTC）：`2026-09-30T08:24:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `6c48db43a5d66f1cb80d70a3976a02ee475b5956ad51e9191b1c0e9c7cc1900d`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "3eb79dc8-f9f4-4811-bd18-bfd7a98fabfc", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "9330c958c08916225efd1c03752e9ea7", "embed_requested": false}, "recovered": {"job_id": "3eb79dc8-f9f4-4811-bd18-bfd7a98fabfc", "doc_id": "30dabb34-d4f5-4de2-9bc8-098b9b3d57f7", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "9330c958c08916225efd1c03752e9ea7", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_0591f44e7d194c409d8bddc3b7241b60", "completed_uploads": 0}
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_http_recovery_probe.py", line 327, in <module>
    raise SystemExit(probe())
                     ^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_http_recovery_probe.py", line 255, in probe
    select(Page.text).where(
           ^^^^^^^^^
AttributeError: type object 'Page' has no attribute 'text'
```

<a id="run-025"></a>

## 补齐续表各原页截图，保留已封存上传输入字节

- 开始时间（UTC）：`2026-09-30T08:27:05+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `ee82d38fc62f1a94dd80d78a250fbaf8a1e112597da51cf123c6a6dfc34d13a8`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=4
600519: healthy_candidates=12
601318: healthy_candidates=6
{"review": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-review\\index.html", "healthy_candidates": 20, "fragment_candidates": 20, "derivatives": [{"path": "backend/var/p1-review/000001-text.pdf", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-text.pdf", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-text.pdf", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}]}
```

<a id="run-026"></a>

## 原页词坐标核对候选切词形态，尚未作为人工 gold

- 开始时间（UTC）：`2026-09-30T08:29:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_pdf_word_audit.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `639fdda6356dc875a19536d6decec11fc77fe8e9ac11134114514a65698faa46`。

```text
{"case": "pdf-01", "candidate_label": "healthy", "numeric_ratio": 0.4528985507246377, "current_low_quality": false, "source_word_losses": 3, "examples": [{"page": 122, "word": "2024年12月31日", "bbox": [355.9200134277344, 136.11195373535156, 430.30902099609375, 149.67379760742188], "cells": [[0, 1, "附注四 2024年"], [0, 2, "12月31日 2023年"], [1, 1, ""], [1, 2, ""]]}, {"page": 122, "word": "2023年12月31日", "bbox": [453.7200012207031, 136.11195373535156, 528.1090087890625, 149.67379760742188], "cells": [[0, 2, "12月31日 2023年"], [0, 3, "12月31日"], [1, 2, ""], [1, 3, ""]]}, {"page": 123, "word": "会计机构", "bbox": [419.5199890136719, 713.2999877929688, 459.4685363769531, 723.25], "cells": [[67, 2, "会计机"], [67, 3, "构"]]}], "human_reviewed": false}
{"case": "pdf-02", "candidate_label": "healthy", "numeric_ratio": 0.332089552238806, "current_low_quality": false, "source_word_losses": 9, "examples": [{"page": 126, "word": "一、营业收入", "bbox": [68.04000091552734, 167.3000030517578, 128.14788818359375, 177.25], "cells": [[2, 0, "营业收入"]]}, {"page": 126, "word": "二、营业支出", "bbox": [68.04000091552734, 433.82000732421875, 128.14788818359375, 443.7699890136719], "cells": [[24, 0, "营业支出"]]}, {"page": 126, "word": "三、减值损失前营业利润", "bbox": [68.04000091552734, 504.6190185546875, 178.4260711669922, 514.5690307617188], "cells": [[29, 0, ""], [30, 0, "减值损失前营业利润"]]}], "human_reviewed": false}
{"case": "pdf-03", "candidate_label": "healthy", "numeric_ratio": 0.3231132075471698, "current_low_quality": false, "source_word_losses": 7, "examples": [{"page": 134, "word": "一、经营活动产生的现金流量", "bbox": [67.31999969482422, 167.3000030517578, 197.7450714111328, 177.25], "cells": [[2, 0, "经营活动产生的现金流量"]]}, {"page": 135, "word": "二、投资活动产生的现金流量", "bbox": [67.31999969482422, 167.3000030517578, 197.7451629638672, 177.25], "cells": [[29, 0, "投资活动产生的现金流量"]]}, {"page": 135, "word": "三、筹资活动产生的现金流量", "bbox": [67.31999969482422, 360.7400207519531, 197.7451629638672, 370.69000244140625], "cells": [[46, 0, "筹资活动产生的现金流量"]]}], "human_reviewed": false}
{"case": "pdf-04", "candidate_label": "healthy", "numeric_ratio": 0.3231132075471698, "current_low_quality": false, "source_word_losses": 9, "examples": [{"page": 137, "word": "一、经营活动产生的现金流量", "bbox": [67.31999969482422, 167.3000030517578, 197.7451629638672, 177.25], "cells": [[2, 0, "经营活动产生的现金流量"]]}, {"page": 138, "word": "二、投资活动产生的现金流量", "bbox": [67.31999969482422, 167.3000030517578, 197.7451629638672, 177.25], "cells": [[29, 0, "投资活动产生的现金流量"]]}, {"page": 138, "word": "三、筹资活动产生的现金流量", "bbox": [67.31999969482422, 360.7400207519531, 197.7451629638672, 370.69000244140625], "cells": [[46, 0, "筹资活动产生的现金流量"]]}], "human_reviewed": false}
{"case": "pdf-05", "candidate_label": "healthy", "numeric_ratio": 0.3496143958868895, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-06", "candidate_label": "healthy", "numeric_ratio": 0.23770491803278687, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-07", "candidate_label": "healthy", "numeric_ratio": 0.3333333333333333, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-08", "candidate_label": "healthy", "numeric_ratio": 0.3705179282868526, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-09", "candidate_label": "healthy", "numeric_ratio": 0.288135593220339, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-10", "candidate_label": "healthy", "numeric_ratio": 0.2946859903381642, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-11", "candidate_label": "healthy", "numeric_ratio": 0.5, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-12", "candidate_label": "healthy", "numeric_ratio": 0.3401360544217687, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-13", "candidate_label": "healthy", "numeric_ratio": 0.48, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-14", "candidate_label": "healthy", "numeric_ratio": 0.23809523809523808, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-15", "candidate_label": "healthy", "numeric_ratio": 0.42857142857142855, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-16", "candidate_label": "healthy", "numeric_ratio": 0.5333333333333333, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-17", "candidate_label": "healthy", "numeric_ratio": 0.23555555555555555, "current_low_quality": false, "source_word_losses": 8, "examples": [{"page": 155, "word": "2024年12月31日", "bbox": [42.51969909667969, 54.636505126953125, 109.2457046508789, 64.968505859375], "cells": [[0, 0, ""], [0, 1, "合并资产负债表"], [1, 0, "20"], [1, 1, "24年12月31日"], [2, 0, ""], [2, 1, ""]]}, {"page": 155, "word": "（除特别注明外，金额单位为人民币百万元）", "bbox": [38.01970291137695, 69.13552856445312, 223.05972290039062, 79.43152618408203], "cells": [[2, 0, ""], [2, 1, ""], [3, 0, "（除"], [3, 1, "特别注明外，金额单位为人民币百万元）"], [4, 0, ""], [4, 1, ""]]}, {"page": 155, "word": "资产", "bbox": [42.51969909667969, 162.33209228515625, 60.78969955444336, 172.8800811767578], "cells": [[6, 0, ""], [6, 1, ""], [7, 0, "资"], [7, 1, "产"], [8, 0, ""], [8, 1, ""]]}], "human_reviewed": false}
{"case": "pdf-18", "candidate_label": "healthy", "numeric_ratio": 0.23703703703703705, "current_low_quality": false, "source_word_losses": 32, "examples": [{"page": 158, "word": "一、营业收入", "bbox": [42.51969909667969, 162.33209228515625, 97.86968994140625, 172.8800811767578], "cells": [[1, 0, ""], [2, 0, "营业收入"], [3, 0, ""]]}, {"page": 158, "word": "(108,605)", "bbox": [512.659423828125, 229.3818359375, 550.9813842773438, 240.829833984375], "cells": [[9, 2, ""], [9, 3, ""], [10, 2, "(104,048) ("], [10, 3, "108,605"], [11, 2, ""], [11, 3, ""]]}, {"page": 158, "word": "(8,773)", "bbox": [521.9833984375, 281.18408203125, 550.9813842773438, 292.632080078125], "cells": [[15, 3, ""], [16, 3, "(8,773"], [17, 3, ""]]}], "human_reviewed": false}
{"case": "pdf-19", "candidate_label": "healthy", "numeric_ratio": 0.2, "current_low_quality": false, "source_word_losses": 37, "examples": [{"page": 162, "word": "一、经营活动产生的现金流量", "bbox": [42.51969909667969, 162.33209228515625, 162.7596893310547, 172.8800811767578], "cells": [[1, 0, ""], [2, 0, "经营活动产生的现金流量"], [3, 0, ""]]}, {"page": 162, "word": "(484,152)", "bbox": [512.6325073242188, 411.3172302246094, 550.9544677734375, 422.7652282714844], "cells": [[31, 3, ""], [32, 3, "(484,152"], [33, 3, ""]]}, {"page": 162, "word": "(6,277)", "bbox": [521.9564819335938, 427.5892333984375, 550.9544677734375, 439.0372314453125], "cells": [[33, 3, ""], [34, 3, "(6,277"], [35, 3, ""]]}], "human_reviewed": false}
{"case": "pdf-20", "candidate_label": "healthy", "numeric_ratio": 0.22727272727272727, "current_low_quality": false, "source_word_losses": 3, "examples": [{"page": 164, "word": "负债及股东权益", "bbox": [42.51969909667969, 400.84600830078125, 107.13968658447266, 411.3940124511719], "cells": [[31, 0, ""], [32, 0, "债及股东权益"], [33, 0, ""]]}, {"page": 164, "word": "股东权益", "bbox": [42.51969909667969, 605.3244018554688, 79.32969665527344, 615.8723754882812], "cells": [[57, 0, ""], [58, 0, "东权益"], [59, 0, ""]]}, {"page": 164, "word": "(5,001)", "bbox": [521.9585571289062, 650.0904541015625, 550.95654296875, 661.5384521484375], "cells": [[63, 3, ""], [64, 3, "(5,001"], [65, 3, ""]]}], "human_reviewed": false}
{"case": "pdf-21", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 164, "examples": [{"page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0, "Capital Return Progr"], [0, 1, "am"], [1, 0, ""], [1, 1, ""]]}, {"page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0, ""], [1, 1, ""], [2, 0, "In addition to its cont"], [2, 1, "ractual cash requirem"]]}, {"page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "ractual cash requirem"], [2, 2, "ents, the Comp"]]}], "human_reviewed": false}
{"case": "pdf-22", "candidate_label": "fragmented", "numeric_ratio": 0.017543859649122806, "current_low_quality": true, "source_word_losses": 169, "examples": [{"page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0, "Legal and Othe"], [0, 1, "r Contingenci"], [1, 0, ""], [1, 1, ""]]}, {"page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1, "r Contingenci"], [0, 2, "es"], [1, 1, ""], [1, 2, ""]]}, {"page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2, ""], [1, 3, ""], [1, 4, ""], [2, 2, "various legal p"], [2, 3, "roceed"], [2, 4, "ings and claim"]]}], "human_reviewed": false}
{"case": "pdf-23", "candidate_label": "fragmented", "numeric_ratio": 0.044897959183673466, "current_low_quality": true, "source_word_losses": 44, "examples": [{"page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0, "m 8. Fina"], [0, 1, "ncial State"], [1, 0, ""], [1, 1, ""]]}, {"page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1, "ncial State"], [0, 2, "m"], [0, 3, "ents and S"], [1, 1, ""], [1, 2, ""], [1, 3, ""]]}, {"page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3, "ents and S"], [0, 4, "upplementary"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-24", "candidate_label": "fragmented", "numeric_ratio": 0.11741682974559686, "current_low_quality": true, "source_word_losses": 22, "examples": [{"page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0, "(I"], [0, 1, "n million"], [1, 0, ""], [1, 1, ""]]}, {"page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1, "n million"], [0, 2, "s, except number of shares, which"], [1, 1, ""], [1, 2, ""]]}, {"page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3, "are refle"], [0, 4, "cted in thousands, and per-share a"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-25", "candidate_label": "fragmented", "numeric_ratio": 0.05555555555555555, "current_low_quality": true, "source_word_losses": 31, "examples": [{"page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2, "Septe"], [0, 3, "mber 27, Septe"], [1, 2, "2"], [1, 3, "025 20"]]}, {"page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2, "Septe"], [0, 3, "mber 27, Septe"], [1, 2, "2"], [1, 3, "025 20"], [2, 2, ""], [2, 3, ""]]}, {"page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3, "mber 27, Septe"], [0, 4, "mber 28, Septe"], [1, 3, "025 20"], [1, 4, "24 20"]]}], "human_reviewed": false}
{"case": "pdf-26", "candidate_label": "fragmented", "numeric_ratio": 0.07407407407407407, "current_low_quality": true, "source_word_losses": 9, "examples": [{"page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1, "for net"], [0, 2, ""], [1, 1, "(gains"], [1, 2, ")/"], [2, 1, "losses"], [2, 2, ""]]}, {"page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1, "losses"], [2, 2, ""], [3, 1, "realize"], [3, 2, "d"], [4, 1, "and"], [4, 2, ""]]}, {"page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1, "and"], [4, 2, ""], [5, 1, "includ"], [5, 2, "ed"], [6, 1, "in net"], [6, 2, ""]]}], "human_reviewed": false}
{"case": "pdf-27", "candidate_label": "fragmented", "numeric_ratio": 0.08814589665653495, "current_low_quality": true, "source_word_losses": 44, "examples": [{"page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1, "(In milli"], [0, 2, "ons, except numbe"], [1, 1, ""], [1, 2, ""]]}, {"page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2, "ons, except numbe"], [0, 3, "r of shares,"], [1, 2, ""], [1, 3, ""]]}, {"page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "Septem"], [2, 3, "ber 27,"], [3, 2, "20"], [3, 3, "25"]]}], "human_reviewed": false}
{"case": "pdf-28", "candidate_label": "fragmented", "numeric_ratio": 0.14130434782608695, "current_low_quality": true, "source_word_losses": 19, "examples": [{"page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0, "Septe"], [0, 1, "mber 27, Septe"], [1, 0, ""], [1, 1, "2025"]]}, {"page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1, "mber 27, Septe"], [0, 2, "mber 28, Septe"], [1, 1, "2025"], [1, 2, "2024"]]}, {"page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2, "mber 28, Septe"], [0, 3, "mber 30,"], [1, 2, "2024"], [1, 3, "2023"]]}], "human_reviewed": false}
{"case": "pdf-29", "candidate_label": "fragmented", "numeric_ratio": 0.125, "current_low_quality": true, "source_word_losses": 2, "examples": [{"page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1, ""], [5, 2, ""], [6, 1, "(7,172) ("], [6, 2, "11,452)"], [7, 1, ""], [7, 2, ""]]}, {"page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1, ""], [26, 2, ""], [27, 1, "See accompanying Notes to Consolidate"], [27, 2, "d Financial Statements."]]}], "human_reviewed": false}
{"case": "pdf-30", "candidate_label": "fragmented", "numeric_ratio": 0.12, "current_low_quality": true, "source_word_losses": 54, "examples": [{"page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2, "Year"], [0, 3, "s ended"], [1, 2, ""], [1, 3, ""]]}, {"page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "Septe"], [2, 2, "mber 27, Septe"], [3, 1, ""], [3, 2, "2025"]]}, {"page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "mber 27, Septe"], [2, 3, "mber 28, Septe"], [3, 2, "2025"], [3, 3, "2024"]]}], "human_reviewed": false}
{"case": "pdf-31", "candidate_label": "fragmented", "numeric_ratio": 0.15492957746478872, "current_low_quality": false, "source_word_losses": 4, "examples": [{"page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0, ""], [17, 0, "nancing activities:"], [18, 0, ""]]}, {"page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0, ""], [51, 0, "crease/"], [52, 0, "(Decrease) in"]]}, {"page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0, ""], [59, 0, "sh, cash"], [60, 0, "equivalents, and"]]}], "human_reviewed": false}
{"case": "pdf-32", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 124, "examples": [{"page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2, "N"], [0, 3, "otes to"], [1, 2, ""], [1, 3, ""]]}, {"page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4, "Consolidated F"], [0, 5, "inancial Stateme"], [1, 4, ""], [1, 5, ""]]}, {"page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5, "inancial Stateme"], [0, 6, "nts"], [1, 5, ""], [1, 6, ""]]}], "human_reviewed": false}
{"case": "pdf-33", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 227, "examples": [{"page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0, "Derivative Instr"], [0, 1, "uments"], [1, 0, ""], [1, 1, ""]]}, {"page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0, ""], [1, 1, ""], [2, 0, "The Company pr"], [2, 1, "esents deriva"], [3, 0, ""], [3, 1, ""]]}, {"page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "esents deriva"], [2, 2, "tive assets and l"], [3, 1, ""], [3, 2, ""]]}], "human_reviewed": false}
{"case": "pdf-34", "candidate_label": "fragmented", "numeric_ratio": 0.061076604554865424, "current_low_quality": true, "source_word_losses": 87, "examples": [{"page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1, "table shows d"], [0, 2, "is"], [0, 3, "ag"], [0, 4, "gregated ne"]]}, {"page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4, "gregated ne"], [0, 5, "t sales,"]]}, {"page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6, "as wel"], [0, 7, "l as"]]}], "human_reviewed": false}
{"case": "pdf-35", "candidate_label": "fragmented", "numeric_ratio": 0.08333333333333333, "current_low_quality": true, "source_word_losses": 55, "examples": [{"page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0, "U.S."], [0, 1, ""], [1, 0, "Treasur"], [1, 1, "y"], [2, 0, "securitie"], [2, 1, "s 16,150"]]}, {"page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0, "Treasur"], [1, 1, "y"], [2, 0, "securitie"], [2, 1, "s 16,150"], [3, 0, ""], [3, 1, ""]]}, {"page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0, "agency"], [5, 1, ""], [6, 0, "securitie"], [6, 1, "s 5,431"], [7, 0, ""], [7, 1, ""]]}], "human_reviewed": false}
{"case": "pdf-36", "candidate_label": "fragmented", "numeric_ratio": 0.001984126984126984, "current_low_quality": true, "source_word_losses": 177, "examples": [{"page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1, "27, 2025, 80% o"], [0, 2, "f the Company'"]]}, {"page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2, "f the Company'"], [0, 3, "s non-current"]]}, {"page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4, "marketable d"], [0, 5, "ebt securiti"]]}], "human_reviewed": false}
{"case": "pdf-37", "candidate_label": "fragmented", "numeric_ratio": 0.028985507246376812, "current_low_quality": true, "source_word_losses": 118, "examples": [{"page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0, "The notional amou"], [0, 1, "nts of the Co"]]}, {"page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1, "nts of the Co"], [0, 2, "mpany's outs"]]}, {"page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2, "mpany's outs"], [0, 3, "tanding de"]]}], "human_reviewed": false}
{"case": "pdf-38", "candidate_label": "fragmented", "numeric_ratio": 0.06222222222222222, "current_low_quality": true, "source_word_losses": 105, "examples": [{"page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0, "Note 6 - Con"], [0, 1, "solidated Finan"], [1, 0, ""], [1, 1, ""]]}, {"page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1, "solidated Finan"], [0, 2, "ci"], [0, 3, "al Statement De"], [1, 1, ""], [1, 2, ""], [1, 3, ""]]}, {"page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3, "al Statement De"], [0, 4, "tails"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-39", "candidate_label": "fragmented", "numeric_ratio": 0.0663265306122449, "current_low_quality": true, "source_word_losses": 14, "examples": [{"page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1, "princip"], [0, 2, "al payments for the Company's Notes as of"], [1, 1, ""], [1, 2, ""]]}, {"page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4, "27, 2025, are as follows (in mi"], [0, 5, "llions):"], [1, 4, ""], [1, 5, ""]]}, {"page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0, ""], [13, 1, ""], [14, 0, "Total t"], [14, 1, "erm d"], [15, 0, ""], [15, 1, ""]]}], "human_reviewed": false}
{"case": "pdf-40", "candidate_label": "fragmented", "numeric_ratio": 0.045454545454545456, "current_low_quality": true, "source_word_losses": 130, "examples": [{"page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0, "Shares of Co"], [0, 1, "mmon Stock"], [1, 0, ""], [1, 1, ""]]}, {"page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "table shows the chang"], [2, 2, "es in sh"], [3, 1, ""], [3, 2, ""]]}, {"page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "es in sh"], [2, 3, "ares of common st"], [3, 2, ""], [3, 3, ""]]}], "human_reviewed": false}
```

<a id="run-027"></a>

## 修正回读字段后复跑真实 HTTP 全链路

- 开始时间（UTC）：`2026-09-30T08:27:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `127a974822e46378267a663636cb94ccefbc8923a2d3c83671b6e996f53f41a3`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "185cc070-d877-4de9-9382-2c3b2005d618", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "140af455c5e5fc8e662301d381a60e21", "embed_requested": false}, "recovered": {"job_id": "185cc070-d877-4de9-9382-2c3b2005d618", "doc_id": "e304e11f-036e-4257-abbf-874e99a7c949", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "140af455c5e5fc8e662301d381a60e21", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"path": "backend\\var\\samples\\html\\aapl-10k.htm", "kind": "html", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "job": {"job_id": "374bd480-01c3-4180-8560-8f084d7d534b", "doc_id": "213ce08d-1f02-4209-be7c-e080ee852776", "file_hash": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "filename": "aapl-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 669, "processed": 669}, "embed": {"state": "skipped", "total": 669, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 62, "processed": 62}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "f791a568add7e6b0a5fbba1a8bf2c588", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\msft-10k.htm", "kind": "html", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "job": {"job_id": "c431d3c0-d18b-420c-8d7b-ad28229db703", "doc_id": "27a6b038-ad50-408b-a020-358b0b37e0c9", "file_hash": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "filename": "msft-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1087, "processed": 1087}, "embed": {"state": "skipped", "total": 1087, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 83, "processed": 83}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "c254af77aa0524eb130739b9d6077da2", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\jpm-10k.htm", "kind": "html", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "job": {"job_id": "b7a8cd70-b38d-4b92-aaf1-b32a47272dc2", "doc_id": "4337bfa5-4ac6-46ec-807b-219b7d0bdf93", "file_hash": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "filename": "jpm-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 5274, "processed": 5274}, "embed": {"state": "skipped", "total": 5274, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 679, "processed": 679}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "1a01ea39b8ddfb4931c9b1e103abaa78", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-text.pdf", "kind": "text", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "job": {"job_id": "52afafdd-e732-4c0c-8beb-cad4b4e76133", "doc_id": "e304e11f-036e-4257-abbf-874e99a7c949", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "795536c9aa6af7f257ba0870c0b6d4a4", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-scan.pdf", "kind": "scan", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "job": {"job_id": "cbfa47f8-8a89-4e20-973f-dc2228e1c12e", "doc_id": "1939e07a-fc58-4b2f-acd2-1ed335c2442f", "file_hash": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "filename": "000001-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "92804c22dfa150f694fda3b6a6d2b64f", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-text.pdf", "kind": "text", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "job": {"job_id": "a6f49ebd-302b-4dc3-a3c9-430bf01ced8c", "doc_id": "c999bc7b-34e7-4706-9462-d198e9ffa185", "file_hash": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "filename": "600519-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 3, "processed": 3}, "embed": {"state": "skipped", "total": 3, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "da359fd1e6331bcc8fa25d26927642ef", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-scan.pdf", "kind": "scan", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "job": {"job_id": "ead684e8-15b0-4bba-ba18-fe68b5b29b8a", "doc_id": "6967a4a1-fc77-4fbb-8ca2-380352a3726e", "file_hash": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "filename": "600519-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 2, "processed": 2}, "embed": {"state": "skipped", "total": 2, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "4f972a29b82411faa2fe4d74e51a03eb", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-text.pdf", "kind": "text", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "job": {"job_id": "17d3cf51-8a56-4b49-8b67-ccc4d15651dd", "doc_id": "51defb60-f6b3-44ec-affd-50211cad6f32", "file_hash": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "filename": "601318-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 28, "processed": 28}, "embed": {"state": "skipped", "total": 28, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "95b851d672e4695ac928da9d7cf3226c", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-scan.pdf", "kind": "scan", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "job": {"job_id": "f061e7bb-df37-497f-9264-c8114ed41591", "doc_id": "3d8c4207-f420-474f-965e-24c431e54e73", "file_hash": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "filename": "601318-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "65b522d8320c43602d541ef485ed0d9a", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_7ceabf88499d4c41aa43a337d9db5e82", "completed_uploads": 9}
```

<a id="run-028"></a>

## 按原页形态修正健康候选，加入原词碎裂证据

- 开始时间（UTC）：`2026-09-30T08:33:34+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_prepare_review.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `df12fb9a37a922932b176581c05753c127e216b46154e5e40471315119f6aaff`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001: healthy_candidates=0
600519: healthy_candidates=111
601318: healthy_candidates=0
{"review": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-review\\index.html", "healthy_candidates": 20, "fragment_candidates": 20, "derivatives": [{"path": "backend/var/p1-review/000001-text.pdf", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF", "source_page": 122, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-text.pdf", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF", "source_page": 58, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-text.pdf", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "text", "transformation": "原页提取", "expected_contains": ["资产", "负债"]}, {"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF", "source_page": 155, "mode": "scan", "transformation": "原页 144dpi 栅格化，无文本层", "expected_contains": ["资产", "负债"]}]}
```

<a id="run-029"></a>

## 更新后的候选原页切词核对

- 开始时间（UTC）：`2026-09-30T08:36:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_pdf_word_audit.py`
- 退出码：`0`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)；SHA-256 `f66aa129895bc363a751f79cd0d68f2c0d0c32320d4e21cd5d056f22502412a2`。

```text
{"case": "pdf-01", "candidate_label": "healthy", "numeric_ratio": 0.3496143958868895, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-02", "candidate_label": "healthy", "numeric_ratio": 0.24610591900311526, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-03", "candidate_label": "healthy", "numeric_ratio": 0.3705179282868526, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-04", "candidate_label": "healthy", "numeric_ratio": 0.288135593220339, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-05", "candidate_label": "healthy", "numeric_ratio": 0.2946859903381642, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-06", "candidate_label": "healthy", "numeric_ratio": 0.5, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-07", "candidate_label": "healthy", "numeric_ratio": 0.3401360544217687, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-08", "candidate_label": "healthy", "numeric_ratio": 0.48, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-09", "candidate_label": "healthy", "numeric_ratio": 0.23809523809523808, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-10", "candidate_label": "healthy", "numeric_ratio": 0.42857142857142855, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-11", "candidate_label": "healthy", "numeric_ratio": 0.5333333333333333, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-12", "candidate_label": "healthy", "numeric_ratio": 0.2857142857142857, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-13", "candidate_label": "healthy", "numeric_ratio": 0.2962962962962963, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-14", "candidate_label": "healthy", "numeric_ratio": 0.21212121212121213, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-15", "candidate_label": "healthy", "numeric_ratio": 0.47619047619047616, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-16", "candidate_label": "healthy", "numeric_ratio": 0.625, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-17", "candidate_label": "healthy", "numeric_ratio": 0.5714285714285714, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-18", "candidate_label": "healthy", "numeric_ratio": 0.26666666666666666, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-19", "candidate_label": "healthy", "numeric_ratio": 0.5925925925925926, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-20", "candidate_label": "healthy", "numeric_ratio": 0.5, "current_low_quality": false, "source_word_losses": 0, "examples": [], "human_reviewed": false}
{"case": "pdf-21", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 164, "examples": [{"page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0, "Capital Return Progr"], [0, 1, "am"], [1, 0, ""], [1, 1, ""]]}, {"page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0, ""], [1, 1, ""], [2, 0, "In addition to its cont"], [2, 1, "ractual cash requirem"]]}, {"page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "ractual cash requirem"], [2, 2, "ents, the Comp"]]}], "human_reviewed": false}
{"case": "pdf-22", "candidate_label": "fragmented", "numeric_ratio": 0.017543859649122806, "current_low_quality": true, "source_word_losses": 169, "examples": [{"page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0, "Legal and Othe"], [0, 1, "r Contingenci"], [1, 0, ""], [1, 1, ""]]}, {"page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1, "r Contingenci"], [0, 2, "es"], [1, 1, ""], [1, 2, ""]]}, {"page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2, ""], [1, 3, ""], [1, 4, ""], [2, 2, "various legal p"], [2, 3, "roceed"], [2, 4, "ings and claim"]]}], "human_reviewed": false}
{"case": "pdf-23", "candidate_label": "fragmented", "numeric_ratio": 0.044897959183673466, "current_low_quality": true, "source_word_losses": 44, "examples": [{"page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0, "m 8. Fina"], [0, 1, "ncial State"], [1, 0, ""], [1, 1, ""]]}, {"page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1, "ncial State"], [0, 2, "m"], [0, 3, "ents and S"], [1, 1, ""], [1, 2, ""], [1, 3, ""]]}, {"page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3, "ents and S"], [0, 4, "upplementary"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-24", "candidate_label": "fragmented", "numeric_ratio": 0.11741682974559686, "current_low_quality": true, "source_word_losses": 22, "examples": [{"page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0, "(I"], [0, 1, "n million"], [1, 0, ""], [1, 1, ""]]}, {"page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1, "n million"], [0, 2, "s, except number of shares, which"], [1, 1, ""], [1, 2, ""]]}, {"page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3, "are refle"], [0, 4, "cted in thousands, and per-share a"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-25", "candidate_label": "fragmented", "numeric_ratio": 0.05555555555555555, "current_low_quality": true, "source_word_losses": 31, "examples": [{"page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2, "Septe"], [0, 3, "mber 27, Septe"], [1, 2, "2"], [1, 3, "025 20"]]}, {"page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2, "Septe"], [0, 3, "mber 27, Septe"], [1, 2, "2"], [1, 3, "025 20"], [2, 2, ""], [2, 3, ""]]}, {"page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3, "mber 27, Septe"], [0, 4, "mber 28, Septe"], [1, 3, "025 20"], [1, 4, "24 20"]]}], "human_reviewed": false}
{"case": "pdf-26", "candidate_label": "fragmented", "numeric_ratio": 0.07407407407407407, "current_low_quality": true, "source_word_losses": 9, "examples": [{"page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1, "for net"], [0, 2, ""], [1, 1, "(gains"], [1, 2, ")/"], [2, 1, "losses"], [2, 2, ""]]}, {"page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1, "losses"], [2, 2, ""], [3, 1, "realize"], [3, 2, "d"], [4, 1, "and"], [4, 2, ""]]}, {"page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1, "and"], [4, 2, ""], [5, 1, "includ"], [5, 2, "ed"], [6, 1, "in net"], [6, 2, ""]]}], "human_reviewed": false}
{"case": "pdf-27", "candidate_label": "fragmented", "numeric_ratio": 0.08814589665653495, "current_low_quality": true, "source_word_losses": 44, "examples": [{"page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1, "(In milli"], [0, 2, "ons, except numbe"], [1, 1, ""], [1, 2, ""]]}, {"page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2, "ons, except numbe"], [0, 3, "r of shares,"], [1, 2, ""], [1, 3, ""]]}, {"page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "Septem"], [2, 3, "ber 27,"], [3, 2, "20"], [3, 3, "25"]]}], "human_reviewed": false}
{"case": "pdf-28", "candidate_label": "fragmented", "numeric_ratio": 0.14130434782608695, "current_low_quality": true, "source_word_losses": 19, "examples": [{"page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0, "Septe"], [0, 1, "mber 27, Septe"], [1, 0, ""], [1, 1, "2025"]]}, {"page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1, "mber 27, Septe"], [0, 2, "mber 28, Septe"], [1, 1, "2025"], [1, 2, "2024"]]}, {"page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2, "mber 28, Septe"], [0, 3, "mber 30,"], [1, 2, "2024"], [1, 3, "2023"]]}], "human_reviewed": false}
{"case": "pdf-29", "candidate_label": "fragmented", "numeric_ratio": 0.125, "current_low_quality": true, "source_word_losses": 2, "examples": [{"page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1, ""], [5, 2, ""], [6, 1, "(7,172) ("], [6, 2, "11,452)"], [7, 1, ""], [7, 2, ""]]}, {"page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1, ""], [26, 2, ""], [27, 1, "See accompanying Notes to Consolidate"], [27, 2, "d Financial Statements."]]}], "human_reviewed": false}
{"case": "pdf-30", "candidate_label": "fragmented", "numeric_ratio": 0.12, "current_low_quality": true, "source_word_losses": 54, "examples": [{"page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2, "Year"], [0, 3, "s ended"], [1, 2, ""], [1, 3, ""]]}, {"page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "Septe"], [2, 2, "mber 27, Septe"], [3, 1, ""], [3, 2, "2025"]]}, {"page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "mber 27, Septe"], [2, 3, "mber 28, Septe"], [3, 2, "2025"], [3, 3, "2024"]]}], "human_reviewed": false}
{"case": "pdf-31", "candidate_label": "fragmented", "numeric_ratio": 0.15492957746478872, "current_low_quality": false, "source_word_losses": 4, "examples": [{"page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0, ""], [17, 0, "nancing activities:"], [18, 0, ""]]}, {"page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0, ""], [51, 0, "crease/"], [52, 0, "(Decrease) in"]]}, {"page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0, ""], [59, 0, "sh, cash"], [60, 0, "equivalents, and"]]}], "human_reviewed": false}
{"case": "pdf-32", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 124, "examples": [{"page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2, "N"], [0, 3, "otes to"], [1, 2, ""], [1, 3, ""]]}, {"page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4, "Consolidated F"], [0, 5, "inancial Stateme"], [1, 4, ""], [1, 5, ""]]}, {"page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5, "inancial Stateme"], [0, 6, "nts"], [1, 5, ""], [1, 6, ""]]}], "human_reviewed": false}
{"case": "pdf-33", "candidate_label": "fragmented", "numeric_ratio": 0.0, "current_low_quality": true, "source_word_losses": 227, "examples": [{"page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0, "Derivative Instr"], [0, 1, "uments"], [1, 0, ""], [1, 1, ""]]}, {"page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0, ""], [1, 1, ""], [2, 0, "The Company pr"], [2, 1, "esents deriva"], [3, 0, ""], [3, 1, ""]]}, {"page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "esents deriva"], [2, 2, "tive assets and l"], [3, 1, ""], [3, 2, ""]]}], "human_reviewed": false}
{"case": "pdf-34", "candidate_label": "fragmented", "numeric_ratio": 0.061076604554865424, "current_low_quality": true, "source_word_losses": 87, "examples": [{"page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1, "table shows d"], [0, 2, "is"], [0, 3, "ag"], [0, 4, "gregated ne"]]}, {"page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4, "gregated ne"], [0, 5, "t sales,"]]}, {"page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6, "as wel"], [0, 7, "l as"]]}], "human_reviewed": false}
{"case": "pdf-35", "candidate_label": "fragmented", "numeric_ratio": 0.08333333333333333, "current_low_quality": true, "source_word_losses": 55, "examples": [{"page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0, "U.S."], [0, 1, ""], [1, 0, "Treasur"], [1, 1, "y"], [2, 0, "securitie"], [2, 1, "s 16,150"]]}, {"page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0, "Treasur"], [1, 1, "y"], [2, 0, "securitie"], [2, 1, "s 16,150"], [3, 0, ""], [3, 1, ""]]}, {"page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0, "agency"], [5, 1, ""], [6, 0, "securitie"], [6, 1, "s 5,431"], [7, 0, ""], [7, 1, ""]]}], "human_reviewed": false}
{"case": "pdf-36", "candidate_label": "fragmented", "numeric_ratio": 0.001984126984126984, "current_low_quality": true, "source_word_losses": 177, "examples": [{"page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1, "27, 2025, 80% o"], [0, 2, "f the Company'"]]}, {"page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2, "f the Company'"], [0, 3, "s non-current"]]}, {"page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4, "marketable d"], [0, 5, "ebt securiti"]]}], "human_reviewed": false}
{"case": "pdf-37", "candidate_label": "fragmented", "numeric_ratio": 0.028985507246376812, "current_low_quality": true, "source_word_losses": 118, "examples": [{"page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0, "The notional amou"], [0, 1, "nts of the Co"]]}, {"page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1, "nts of the Co"], [0, 2, "mpany's outs"]]}, {"page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2, "mpany's outs"], [0, 3, "tanding de"]]}], "human_reviewed": false}
{"case": "pdf-38", "candidate_label": "fragmented", "numeric_ratio": 0.06222222222222222, "current_low_quality": true, "source_word_losses": 105, "examples": [{"page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0, "Note 6 - Con"], [0, 1, "solidated Finan"], [1, 0, ""], [1, 1, ""]]}, {"page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1, "solidated Finan"], [0, 2, "ci"], [0, 3, "al Statement De"], [1, 1, ""], [1, 2, ""], [1, 3, ""]]}, {"page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3, "al Statement De"], [0, 4, "tails"], [1, 3, ""], [1, 4, ""]]}], "human_reviewed": false}
{"case": "pdf-39", "candidate_label": "fragmented", "numeric_ratio": 0.0663265306122449, "current_low_quality": true, "source_word_losses": 14, "examples": [{"page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1, "princip"], [0, 2, "al payments for the Company's Notes as of"], [1, 1, ""], [1, 2, ""]]}, {"page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4, "27, 2025, are as follows (in mi"], [0, 5, "llions):"], [1, 4, ""], [1, 5, ""]]}, {"page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0, ""], [13, 1, ""], [14, 0, "Total t"], [14, 1, "erm d"], [15, 0, ""], [15, 1, ""]]}], "human_reviewed": false}
{"case": "pdf-40", "candidate_label": "fragmented", "numeric_ratio": 0.045454545454545456, "current_low_quality": true, "source_word_losses": 130, "examples": [{"page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0, "Shares of Co"], [0, 1, "mmon Stock"], [1, 0, ""], [1, 1, ""]]}, {"page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1, ""], [1, 2, ""], [2, 1, "table shows the chang"], [2, 2, "es in sh"], [3, 1, ""], [3, 2, ""]]}, {"page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2, ""], [1, 3, ""], [2, 2, "es in sh"], [2, 3, "ares of common st"], [3, 2, ""], [3, 3, ""]]}], "human_reviewed": false}
```

<a id="run-030"></a>

## 上传、OCR、原词碎裂及原有 PDF/续表回归

- 开始时间（UTC）：`2026-09-30T08:36:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_pdf_tables.py tests/test_ingest_parser.py tests/test_ingest_unit_inherit.py tests/test_p1_source_regressions.py`
- 退出码：`1`


无损原始 stdout：[stdout-01.md](./p1-full-closure-raw/stdout-01.md)、[stdout-02.md](./p1-full-closure-raw/stdout-02.md)、[stdout-03.md](./p1-full-closure-raw/stdout-03.md)、[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `ea85b48a736d0c6daffdc3b0ce391c69c904c0604e8a169de876a65759fd0875`。

超长参数 ID 的完整输出见上述分卷；可按分卷清单解码还原。

<a id="run-031"></a>

## 修正 Windows pytest 超长参数 ID 后回归

- 开始时间（UTC）：`2026-09-30T08:38:15+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_pdf_tables.py tests/test_ingest_parser.py tests/test_ingest_unit_inherit.py tests/test_p1_source_regressions.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `e16f4d0e996bbeccb402fade1cb760e0fd8b4d502181a7b583f0b312d21d0d5d`。

```text
........................................................................ [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
72 passed, 1 warning in 0.41s
```

<a id="run-032"></a>

## 独立 DOM 来源标注并冻结 p1-core-v1，未使用生产分类器

- 开始时间（UTC）：`2026-09-30T08:42:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_freeze_core.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `c7f5ee1850ec123d6f7f03c825539febba80b08f58afbe15a773708673b7560b`。

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py", line 154, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py", line 119, in main
    "sha256": hashlib.sha256(data).hexdigest(), "source_url": archive_url(key, source),
                                                              ^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py", line 92, in archive_url
    raise ValueError(f"{key} 缺少可核实的 filing metadata")
ValueError: aapl 缺少可核实的 filing metadata
```

<a id="run-033"></a>

## 从原申报上下文确认报告期与官方来源 URL，冻结统一清单

- 开始时间（UTC）：`2026-09-30T08:42:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_freeze_core.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `695a0b3052f1a056e072a9a127e9dbe38be6f32385bf82c7a715f32b106fe013`。

```text
{
  "name": "p1-core-v1",
  "frozen_at": "2026-09-30T08:43:02.998946+00:00",
  "document_split_unit": "原报告；表、页、受控扫描变体跟随父文档，不另算独立 holdout 文档",
  "holdout_policy": "封存后不据 holdout 失败调参或换样本；失败保留，本轮不追认旧缓存为未见",
  "header_denominators": {
    "classified": "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path",
    "other_multi_numeric": "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path"
  },
  "pdf_quality_gold": "backend/tests/fixtures/p1/pdf-review-candidates-v1.json",
  "documents": [
    {
      "key": "aapl",
      "path": "backend/var/samples/html/aapl-10k.htm",
      "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f",
      "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 42,
          "source_text_excerpt": "September 27, 2025 September 28, 2024 ASSETS: Current assets: Cash and cash equivalents $ 35,934   $ 29,943   Marketable securities 18,763   35,228   Accounts receivable, net 39,777   33,410   Vendor non-trade receivables 33,180   32,833   Inventories 5,718   7,286   Other current assets 14,585   14,287   Total current assets 147,957   152,987   Non-current assets: Marketable securities 77,723   91,479   Property, plant and equipment, net 49,834   45,680   Other non-current assets 83,727   74,83",
          "preceding_context_excerpt": "TS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 29 Apple Inc. CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (In millions) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 22,
          "source_rows": 32,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Net sales:    Products $ 307,003   $ 294,866   $ 298,085      Services 109,158   96,169   85,200   Total net sales 416,161   391,035   383,285   Cost of sales:    Products 194,116   185,233   189,282      Services 26,844   25,119   24,855   Total cost of sales 220,960   210,352   214,137   Gross margin 195,201   180,683   169,148   Operating expenses: Research and development 34,550   31,370   29,915   Selling, general and admi",
          "preceding_context_excerpt": "ments and Supplementary Data All financial statement schedules have been omitted, since the required information is not applicable or is not present in amounts sufficient to require submission of the schedule, or because the information required is included in the consolidated financial statements and accompanying notes. Apple Inc. | 2025 Form 10-K | 28 Apple Inc. CONSOLIDATED STATEMENTS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 44,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Cash, cash equivalents, and restricted cash and cash equivalents, beginning balances $ 29,943   $ 30,737   $ 24,977   Operating activities: Net income 112,010   93,736   96,995   Adjustments to reconcile net income to cash generated by operating activities: Depreciation and amortization 11,698   11,445   11,519   Share-based compensation expense 12,863   11,688   10,833   Other ( 89 ) ( 2,266 ) ( 2,227 ) Changes in operating as",
          "preceding_context_excerpt": ". | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 31 Apple Inc. CONSOLIDATED STATEMENTS OF SHAREHOLDERS’ EQUITY (In millions, except per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 32 Apple Inc. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "baba",
      "path": "backend/var/samples/html/baba-20f.htm",
      "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1577552/000095017025090161/baba-20250331.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 39,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n        \n        \n      As of March 31, \n        \n     \n     \n        \n        \n        \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n   ",
          "preceding_context_excerpt": "  \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 5 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED STATEM ENTS OF COMPREHENSIVE INCOME   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 6 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED B ALANCE SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 36,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n    ",
          "preceding_context_excerpt": "on of reportable segments as discussed in Note 5 and Note 28 to the consolidated financial statements, as to which the date is May 23, 2024, and except for the change in the presentation of segment information as discussed in Note 2(ai) and Note 28 to the consolidated financial statements, as to which the date is June 26, 2025   We served as the Company’s auditor from 1999 to 2023. \n   F- 4 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 47,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n        \n        \n  ",
          "preceding_context_excerpt": "ERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 10 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STATEMENTS OF CHANGES IN SHAREHOLDERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 11 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STA TEMENTS OF CASH FLOWS       \n   "
        }
      ]
    },
    {
      "key": "jpm",
      "path": "backend/var/samples/html/jpm-10k.htm",
      "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d",
      "source_url": "https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 64,
          "source_rows": 51,
          "source_text_excerpt": "As of or for the year ended December 31, (in millions, except per share, ratio, employee data and where otherwise noted) 2025 2024 2023 Selected income statement data Total net revenue $ 182,447   $ 177,556  (g) $ 158,104  Total noninterest expense 95,640   91,797  (g) 87,172  Pre-provision profit (a) 86,807   85,759  70,932  Provision for credit losses 14,212   (e) 10,678  9,320  Income before income tax expense 72,595   75,081  61,612  Income tax expense 15,547   16,610  12,060  Net income $ 5",
          "preceding_context_excerpt": "r the years ended December 31, 2025, 2024 and 2023, (iii) the Consolidated balance sheets as of December 31, 2025 and 2024, (iv) the Consolidated statements of changes in stockholders’ equity for the years ended December 31, 2025, 2024 and 2023, (v) the Consolidated statements of cash flows for the years ended December 31, 2025, 2024 and 2023, and (vi) the Notes to Consolidated Financial Statements. Table of contents Financial  THREE-YEAR SUMMARY OF CONSOLIDATED FINANCIAL HIGHLIGHTS (unaudited) "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 64,
          "source_rows": 51,
          "source_text_excerpt": "As of or for the year ended December 31, (in millions, except per share, ratio, employee data and where otherwise noted) 2025 2024 2023 Selected income statement data Total net revenue $ 182,447   $ 177,556  (g) $ 158,104  Total noninterest expense 95,640   91,797  (g) 87,172  Pre-provision profit (a) 86,807   85,759  70,932  Provision for credit losses 14,212   (e) 10,678  9,320  Income before income tax expense 72,595   75,081  61,612  Income tax expense 15,547   16,610  12,060  Net income $ 5",
          "preceding_context_excerpt": "r the years ended December 31, 2025, 2024 and 2023, (iii) the Consolidated balance sheets as of December 31, 2025 and 2024, (iv) the Consolidated statements of changes in stockholders’ equity for the years ended December 31, 2025, 2024 and 2023, (v) the Consolidated statements of cash flows for the years ended December 31, 2025, 2024 and 2023, and (vi) the Notes to Consolidated Financial Statements. Table of contents Financial  THREE-YEAR SUMMARY OF CONSOLIDATED FINANCIAL HIGHLIGHTS (unaudited) "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 337,
          "source_rows": 57,
          "source_text_excerpt": "Year ended December 31, (in millions) 2025 2024 2023 Operating activities Net income $ 57,048   $ 58,471   $ 49,552   Adjustments to reconcile net income to net cash provided by operating activities: Provision for credit losses 14,212   10,678   9,320   Depreciation and amortization 8,821   7,938   7,512   Deferred tax (benefit)/expense 5,611   2,004   ( 4,534 ) Estimated bargain purchase gain associated with the First Republic acquisition —   ( 103 ) ( 2,775 ) Initial gain on the Visa share exc",
          "preceding_context_excerpt": "Investments in Tax Credit Structures Using the Proportional Amortization Method accounting guidance. Effective January 1, 2023, the Firm adopted the Financial Instruments – Credit Losses: Troubled Debt Restructurings, and Derivatives and Hedging: Fair Value Hedging – Portfolio Layer Method accounting guidance. Refer to Note 1 for further information. The Notes to Consolidated Financial Statements are an integral part of these statements. JPMorgan Chase & Co. Consolidated statements of cash flows"
        }
      ]
    },
    {
      "key": "msft",
      "path": "backend/var/samples/html/msft-10k.htm",
      "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
      "source_url": "https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 65,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n     \n     \n        \n        \n        \n     \n     \n      Assets \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n      Current assets: \n     ",
          "preceding_context_excerpt": "le sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 46,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions, except per share amounts) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n       ",
          "preceding_context_excerpt": "lative to broad-based indices to facilitate portfolio diversification.   Equity   Securities held in our equity investments portfolio are subject to price risk.   SENSITIVITY ANALYSIS The following table sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 62,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Operations \n   ",
          "preceding_context_excerpt": "s, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n      Refer to accompanying notes.   \n   52 \n   \n   PART II Item 8   \n   CASH FLOWS S TATEMENTS   \n   "
        }
      ]
    },
    {
      "key": "tsla",
      "path": "backend/var/samples/html/tsla-10k.htm",
      "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 22,
          "source_rows": 43,
          "source_text_excerpt": "December 31, 2024 December 31, 2023 Assets Current assets Cash and cash equivalents $ 16,139   $ 16,398   Short-term investments 20,424   12,696   Accounts receivable, net 4,418   3,508   Inventory 12,017   13,626   Prepaid expenses and other current assets 5,362   3,388   Total current assets 58,360   49,616   Operating lease vehicles, net 5,581   5,989   Solar energy systems, net 4,924   5,229   Property, plant and equipment, net 35,836   29,725   Operating lease right-of-use assets 5,160   4,",
          "preceding_context_excerpt": "reserve for certain Tesla vehicle models and (b) comparing the independent estimate to management’s estimate. Developing the independent estimate involved evaluating the appropriateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 40,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Revenues Automotive sales $ 72,480   $ 78,509   $ 67,210   Automotive regulatory credits 2,763   1,790   1,776   Automotive leasing 1,827   2,120   2,476   Total automotive revenues 77,070   82,419   71,462   Energy generation and storage 10,086   6,035   3,909   Services and other 10,534   8,319   6,091   Total revenues 97,690   96,773   81,462   Cost of revenues Automotive sales 61,870   65,121   49,599   Automotive leasing 1,003   1,268   1,509   Total a",
          "preceding_context_excerpt": "ateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 48 Tesla, Inc. Consolidated Statements of Operations (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 53,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Cash Flows from Operating Activities Net income $ 7,153   $ 14,974   $ 12,587   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation, amortization and impairment 5,368   4,667   3,747   Stock-based compensation 1,999   1,812   1,560   Inventory and purchase commitments write-downs 335   463   177   Foreign currency transaction net unrealized (gain) loss ( 73 ) ( 144 ) 81   Deferred income taxes 477   ( 6,349 ) ( 196",
          "preceding_context_excerpt": "anying notes are an integral part of these consolidated financial statements. 49 Tesla, Inc. Consolidated Statements of Comprehensive Income (in millions) The accompanying notes are an integral part of these consolidated financial statements. 50 Tesla, Inc. Consolidated Statements of Redeemable Noncontrolling Interests and Equity (in millions) The accompanying notes are an integral part of these consolidated financial statements. 51 Tesla, Inc. Consolidated Statements of Cash Flows (in millions)"
        }
      ]
    },
    {
      "key": "amzn",
      "path": "backend/var/samples/html-new/amzn-10k.htm",
      "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 37,
          "source_rows": 34,
          "source_text_excerpt": "December 31,   2024 2025 ASSETS Current assets: Cash and cash equivalents $ 78,779   $ 86,810   Marketable securities 22,423   36,219   Inventories 34,214   38,325   Accounts receivable, net and other 55,451   67,729   Total current assets 190,867   229,083   Property and equipment, net 252,665   357,025   Operating leases 76,141   86,054   Goodwill 23,074   23,273   Other assets 82,147   122,607   Total assets $ 624,894   $ 818,042   LIABILITIES AND STOCKHOLDERS’ EQUITY Current liabilities: Acc",
          "preceding_context_excerpt": "See accompanying notes to consolidated financial statements. 36 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF OPERATIONS (in millions, except per share data)  See accompanying notes to consolidated financial statements. 37 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME  (in millions) See accompanying notes to consolidated financial statements. 38 Table of Contents AMAZON.COM, INC. CONSOLIDATED BALANCE SHEETS (in millions, except per share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 35,
          "source_rows": 28,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 Net product sales $ 255,887   $ 272,311   $ 296,266   Net service sales 318,898   365,648   420,658   Total net sales 574,785   637,959   716,924   Operating expenses: Cost of sales 304,739   326,288   356,414   Fulfillment 90,619   98,505   109,074   Technology and infrastructure 85,622   88,544   108,521   Sales and marketing 44,370   43,907   47,129   General and administrative 11,816   11,359   11,172   Other operating expense (income), net 767   ",
          "preceding_context_excerpt": "a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions) See accompanying notes to consolidated financial statements. 36 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF OPERATIONS (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 34,
          "source_rows": 39,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 CASH, CASH EQUIVALENTS, AND RESTRICTED CASH, BEGINNING OF PERIOD $ 54,253   $ 73,890   $ 82,312   OPERATING ACTIVITIES: Net income 30,425   59,248   77,670   Adjustments to reconcile net income to net cash from operating activities: Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other 48,663   52,795   65,756   Stock-based compensation 24,023   22,011   19,467   Non-operating expense ",
          "preceding_context_excerpt": "does not alter in any way our opinion on the consolidated financial statements, taken as a whole, and we are not, by communicating the critical audit matter below, providing a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions)"
        }
      ]
    },
    {
      "key": "gs",
      "path": "backend/var/samples/html-new/gs-10k.htm",
      "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141",
      "source_url": "https://www.sec.gov/Archives/edgar/data/886982/000088698226000091/gs-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 235,
          "source_rows": 43,
          "source_text_excerpt": "As of December $ in millions 2025 2024 Assets Cash and cash equivalents $ 164,259   $ 182,092   Collateralized agreements: Securities purchased under agreements to resell (includes  $ 126,007   and $ 179,793  at fair value) 126,007   180,062   Securities borrowed (includes  $ 51,581  and $ 46,902  at fair value) 208,208   194,645   Customer and other receivables (includes  $ 315  and $ 23  at fair value) 185,842   133,717   Trading assets (at fair value and includes  $ 158,641  and $ 148,417  pl",
          "preceding_context_excerpt": " and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings  Consolidated Statements of Comprehensive Income  The accompanying notes are an integral part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 232,
          "source_rows": 41,
          "source_text_excerpt": "Year Ended December in millions, except per share amounts 2025 2024 2023 Revenues     Investment banking $ 9,348   $ 7,738   $ 6,218   Investment management 11,749   10,596   9,532   Commissions and fees 4,042   4,086   3,789   Market making 17,993   18,390   18,238   Other principal transactions 1,592   4,646   2,126   Total non-interest revenues 44,724   45,456   39,903   Interest income 80,373   81,397   68,515   Interest expense 66,814   73,341   62,164   Net interest income 13,559   8,056  ",
          "preceding_context_excerpt": "assist in evaluating the reasonableness of management’s estimate by (a) developing an independent range of prices for a sample of certain level 3 hybrid financial instruments using independently developed assumptions, and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 239,
          "source_rows": 63,
          "source_text_excerpt": "Year Ended December $ in millions 2025 2024 2023 Cash flows from operating activities     Net earnings $ 17,176   $ 14,276   $ 8,516   Adjustments to reconcile net earnings to net cash used for operating activities:     Depreciation and amortization 2,182   2,392   4,856   Deferred income taxes 204   ( 800 ) ( 1,360 ) Share-based compensation 3,445   2,663   2,085   Provision for credit losses ( 1,113 ) 1,348   1,028   Changes in operating assets and liabilities:     Customer and other receivabl",
          "preceding_context_excerpt": " part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets  The accompanying notes are an integral part of these consolidated financial statements.  THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Changes in Shareholders’ Equity  The accompanying notes are an integral part of these consolidated financial statements. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "meta-2024",
      "path": "backend/var/samples/p1-unseen/meta-2024.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff",
      "bytes": 2369878,
      "frozen_at": "2026-09-30T08:10:23+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 36,
          "source_text_excerpt": "December 31,   2024 2023 Assets     Current assets:     Cash and cash equivalents $ 43,889   $ 41,862   Marketable securities 33,926   23,541   Accounts receivable, net 16,994   16,169   Prepaid expenses and other current assets 5,236   3,793   Total current assets 100,045   85,365   Non-marketable equity securities 6,070   6,141   Property and equipment, net 121,346   96,587   Operating lease right-of-use assets 14,922   13,294   Goodwill 20,654   20,654   Other assets 13,017   7,582   Total as",
          "preceding_context_excerpt": "r financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 25,
          "source_rows": 21,
          "source_text_excerpt": "  Year Ended December 31,  2024 2023 2022 Revenue $ 164,501   $ 134,902   $ 116,609   Costs and expenses:     Cost of revenue 30,161   25,959   25,249   Research and development 43,873   38,483   35,338   Marketing and sales 11,347   12,301   15,262   General and administrative 9,740   11,408   11,816   Total costs and expenses 95,121   88,151   87,665   Income from operations 69,380   46,751   28,944   Interest and other income (expense), net 1,283   677   ( 125 ) Income before provision for in",
          "preceding_context_excerpt": "come inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value) See Accompanying Notes to Consolidated Financial Statements. 86 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF INCOME (In millions, except per share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 28,
          "source_rows": 48,
          "source_text_excerpt": "Year Ended December 31,   2024 2023 2022 Cash flows from operating activities Net income $ 62,360   $ 39,098   $ 23,200   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 15,498   11,178   8,686   Share-based compensation 16,690   14,027   11,992   Deferred income taxes ( 4,738 ) 131   ( 3,286 ) Impairment charges for facilities consolidation 383   2,432   2,218   Data center assets abandonment —   ( 224 ) 1,341   Other 87   635   64",
          "preceding_context_excerpt": ". CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME  (In millions) See Accompanying Notes to Consolidated Financial Statements. 88 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF STOCKHOLDERS' EQUITY  (In millions, except per share amounts) _______________________ (1) Our dividend program began in the  first  quarter of 2024. See Accompanying Notes to Consolidated Financial Statements. 89 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "wmt-2025",
      "path": "backend/var/samples/p1-unseen/wmt-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893",
      "bytes": 2335187,
      "frozen_at": "2026-09-30T08:10:26+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 51,
          "source_rows": 51,
          "source_text_excerpt": "As of January 31, (Amounts in millions) 2025 2024 ASSETS Current assets: Cash and cash equivalents $ 9,037   $ 9,867   Receivables, net 9,975   8,796   Inventories 56,435   54,892   Prepaid expenses and other 4,011   3,322   Total current assets 79,458   76,877   Property and equipment, net 119,993   110,810   Operating lease right-of-use assets 13,599   13,673   Finance lease right-of-use assets, net 6,112   5,855   Goodwill 28,792   28,113   Other long-term assets 12,869   17,071   Total asset",
          "preceding_context_excerpt": "ections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 49,
          "source_rows": 33,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions, except per share data) 2025 2024 2023 Revenues: Net sales $ 674,538   $ 642,637   $ 605,881   Membership and other income 6,447   5,488   5,408   Total revenues 680,985   648,125   611,289   Costs and expenses: Cost of sales 511,753   490,142   463,721   Operating, selling, general and administrative expenses 139,884   130,971   127,140   Operating income 29,348   27,012   20,428   Interest: Debt 2,249   2,259   1,787   Finance lease 479   424",
          "preceding_context_excerpt": "n the financial statements.  Because of its inherent limitations, internal control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 53,
          "source_rows": 53,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions) 2025 2024 2023 Cash flows from operating activities: Consolidated net income $ 20,157   $ 16,270   $ 11,292   Adjustments to reconcile consolidated net income to net cash provided by operating activities: Depreciation and amortization 12,973   11,853   10,945   Investment (gains) and losses, net 878   3,193   1,683   Deferred income taxes ( 635 ) ( 175 ) 449   Other operating activities 2,889   2,642   1,919   Changes in certain assets and lia",
          "preceding_context_excerpt": "gree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets  See accompanying notes.  55 Walmart Inc. Consolidated Statements of Shareholders' Equity  See accompanying notes. 56 Walmart Inc. Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "cost-2025",
      "path": "backend/var/samples/p1-unseen/cost-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00",
      "bytes": 1439071,
      "frozen_at": "2026-09-30T08:10:29+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 28,
          "source_rows": 40,
          "source_text_excerpt": "August 31, 2025 September 1, 2024 ASSETS CURRENT ASSETS Cash and cash equivalents $ 14,161   $ 9,906   Short-term investments 1,123   1,238   Receivables, net 3,203   2,721   Merchandise inventories 18,116   18,647   Other current assets 1,777   1,734   Total current assets 38,380   34,246   OTHER ASSETS Property and equipment, net 31,909   29,032   Operating lease right-of-use assets 2,725   2,617   Other long-term assets 4,085   3,936   TOTAL ASSETS $ 77,099   $ 69,831   LIABILITIES AND EQUITY",
          "preceding_context_excerpt": "ATED STATEMENTS OF INCOME (amounts in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 37 Table of Contents COSTCO WHOLESALE CORPORATION  CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 38 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 26,
          "source_rows": 25,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 REVENUE Net sales $ 269,912   $ 249,625   $ 237,710   Membership fees 5,323   4,828   4,580   Total revenue 275,235   254,453   242,290   OPERATING EXPENSES Merchandise costs 239,886   222,358   212,586   Selling, general and administrative 24,966   22,810   21,590   Operating income 10,383   9,285   8,114   OTHER INCOME (EXPENSE) Interest expense ( 154 ) ( 169 ) ( 160 ) Interest income and other, ne",
          "preceding_context_excerpt": "l control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ KPMG LLP Seattle, Washington October 7, 2025 36 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF INCOME (amounts in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 43,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 CASH FLOWS FROM OPERATING ACTIVITIES Net income $ 8,099   $ 7,367   $ 6,292   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 2,426   2,237   2,077   Non-cash lease expense 303   315   412   Stock-based compensation 860   818   774   Impairment of assets and other non-cash operating activities, net ( 117 ) ( 9 ) 495   Changes in operatin",
          "preceding_context_excerpt": "TCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data) The accompanying notes are an integral part of these consolidated financial statements. 39 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF EQUITY (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 40 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF CASH FLOWS (amounts in millions)"
        }
      ]
    },
    {
      "key": "000001",
      "path": "backend/var/samples/a-share/000001-annual.pdf",
      "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/000001-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/000001-text.pdf",
          "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/000001-scan.pdf",
          "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "600519",
      "path": "backend/var/samples/a-share/600519-annual.pdf",
      "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/600519-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/600519-text.pdf",
          "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/600519-scan.pdf",
          "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "601318",
      "path": "backend/var/samples/a-share/601318-annual.pdf",
      "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/601318-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/601318-text.pdf",
          "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/601318-scan.pdf",
          "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    }
  ]
}
```

<a id="run-034"></a>

## 统一冻结集：逐来源表定位、分层表头与 PDF 闸门候选验收

- 开始时间（UTC）：`2026-09-30T08:46:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `97ca9d2fd0ece046dd8110a8c163adc6e6f2aff00824cbad647d26da432ec2a2`。

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_core_eval.py", line 123, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_core_eval.py", line 49, in main
    usable = any(paths[index] for index in columns)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_core_eval.py", line 49, in <genexpr>
    usable = any(paths[index] for index in columns)
                 ~~~~~^^^^^^^
KeyError: 6
```

<a id="run-035"></a>

## 统一冻结集正式计分；缺失表头计入失败分母

- 开始时间（UTC）：`2026-09-30T08:47:40+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `4677e554c90ab6f59594662b2eb0fd3bd2bcdf54f600652e082c68109a7caf6a`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [36, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [40, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [2, 3], "locations": [{"expected": "balance_sheet", "ordinal": 64, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 64, "actual": "balance_sheet", "found": false}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [1, 5], "other_multi_header": [32, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [2, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "other", "found": false}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [200, 203], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"manifest_sha256": "c2d466fa4d353bebd8778207dc13e2aa7c97cc609b9587ea2db2574f8c05c06e", "metrics": {"statements": [28, 30], "classified_header": [77, 83], "other_multi_header": [783, 827]}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": ["statements 未达 0.98：28/30", "other_multi_header 未达 0.95：783/827"], "status": "failed"}
```

<a id="run-036"></a>

## 开发集 MSFT 表头失败原表定位；不据 holdout 调参

- 开始时间（UTC）：`2026-09-30T08:49:09+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_header_failures_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `2b70107ed5f4ec24ce055930e3a5a63514a6cb03878644a62440b14159265eb9`。

```text
{"ordinal": 18, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7], "rows": 16, "shape": [16, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", null, "", "", ""], ["", "", "", null, "", null, "", "", ""], ["", "", "", null, "", null, "", "", ""], ["Year Ended June 30,", "", "", "2025", "", "", "", "2024", ""], ["", "", null, null, null, "", null, null, null], ["Interest and dividends income", "", "$", "2,647", "", "", "$", "3,157", ""], ["Interest expense", "", "", "(2,385", ")", "", "", "(2,935", ")"]]}
{"ordinal": 23, "kind": "income_statement", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 46, "shape": [46, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions, except per share amounts)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Revenue:", "", "", "", "", "", "", "", "", "", "", "", ""], ["Product", "", "$", "63,946", "", "", "$", "64,773", "", "", "$", "64,699", ""]]}
{"ordinal": 24, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 20, "shape": [20, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Net income", "", "$", "101,832", "", "", "$", "88,136", "", "", "$", "72,361", ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 25, "kind": "balance_sheet", "header_rows": 2, "numeric_columns": [3, 7], "rows": 65, "shape": [65, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, ""], ["June 30,", "", "2025", null, "", "", "2024", null, ""], ["", "", null, null, null, "", null, null, null], ["Assets", "", "", "", "", "", "", "", ""], ["Current assets:", "", "", "", "", "", "", "", ""]]}
{"ordinal": 26, "kind": "cash_flow", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 62, "shape": [62, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Operations", "", "", "", "", "", "", "", "", "", "", "", ""], ["Net income", "", "$", "101,832", "", "", "$", "88,136", "", "", "$", "72,361", ""]]}
{"ordinal": 27, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 40, "shape": [40, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions, except per share amounts)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Common stock and paid-in capital", "", "", "", "", "", "", "", "", "", "", "", ""], ["Balance, beginning of period", "", "$", "100,923", "", "", "$", "93,718", "", "", "$", "86,939", ""]]}
{"ordinal": 28, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 21, "shape": [21, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions, except per share amounts)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, "", "", "", null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""], ["Net income available for common shareholders (A)", "", "$", "101,832", "", "", "$", "88,136", "", "", "$", "72,361", ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 29, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 16, "shape": [16, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Interest and dividends income", "", "$", "2,647", "", "", "$", "3,157", "", "", "$", "2,994", ""], ["Interest expense", "", "", "(2,385", ")", "", "", "(2,935", ")", "", "", "(1,968", ")"]]}
{"ordinal": 30, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 13, "shape": [13, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Realized gains from sales of available-for-sale securities", "", "$", "40", "", "", "$", "22", "", "", "$", "36", ""], ["Realized losses from sales of available-for-sale securities", "", "", "(65", ")", "", "", "(98", ")", "", "", "(124", ")"]]}
{"ordinal": 31, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 13, "shape": [13, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Net realized gains on investments sold", "", "$", "83", "", "", "$", "18", "", "", "$", "75", ""], ["Net unrealized gains on investments still held", "", "", "536", "", "", "", "146", "", "", "", "303", ""]]}
{"ordinal": 32, "kind": "other", "header_rows": 0, "numeric_columns": [7, 11, 15, 19, 23, 27, 31], "rows": 38, "shape": [38, 33], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "Fair ValueLevel", null, "", "", "AdjustedCost Basis", null, "", "", "UnrealizedGains", null, "", "", "UnrealizedLosses", null, "", "", "RecordedBasis", null, "", "", "Cashand CashEquivalents", null, "", null, "Short-termInvestments", null, "", "", "Equity and OtherInvestments", null, ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["June 30, 2025", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["Changes in Fair Value Recorded in Other Comprehensive Income", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 33, "kind": "other", "header_rows": 0, "numeric_columns": [7, 11, 15, 19, 23, 27, 31], "rows": 38, "shape": [38, 33], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "Fair ValueLevel", null, "", "", "AdjustedCost Basis", null, "", "", "UnrealizedGains", null, "", "", "UnrealizedLosses", null, "", "", "RecordedBasis", null, "", "", "Cashand CashEquivalents", null, "", null, "Short-termInvestments", null, "", "", "Equity and OtherInvestments", null, ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["June 30, 2024", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["Changes in Fair Value Recorded in Other Comprehensive Income", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 38, "kind": "other", "header_rows": 0, "numeric_columns": [3, 7, 11, 15], "rows": 39, "shape": [39, 17], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "Derivative", null, "", "Derivative", null, null, "", "Derivative", null, null, "", "Derivative", null, null, ""], ["(In millions)", "", "Assets", null, "", "Liabilities", null, null, "", "Assets", null, null, "", "Liabilities", null, null, ""], ["", "", null, null, "", "", null, null, "", "", null, null, "", "", null, null, ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "June 30,2025", null, null, null, null, null, "", "June 30,2024", null, null, null, null, null, null, ""], ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""], ["Designated as Hedging Instruments", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 45, "kind": "income_statement", "header_rows": 2, "numeric_columns": [3, 7], "rows": 10, "shape": [10, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions, except per share amounts)", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, ""], ["Year Ended June 30,", "", "", "2024", "", "", "", "2023", ""], ["", "", "", "", "", "", "", "", ""], ["Revenue", "", "$", "247,442", "", "", "$", "219,790", ""], ["Net income", "", "", "88,308", "", "", "", "71,383", ""]]}
{"ordinal": 55, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7], "rows": 48, "shape": [48, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, ""], ["June 30,", "", "2025", null, "", "", "2024", null, ""], ["", "", null, null, null, "", null, null, null], ["Deferred Income Tax Assets", "", "", "", "", "", "", "", ""], ["", "", null, null, null, "", null, null, null]]}
{"ordinal": 56, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 16, "shape": [16, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, "", "", "", null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Beginning unrecognized tax benefits", "", "$", "22,760", "", "", "$", "17,120", "", "", "$", "15,593", ""], ["Decreases related to settlements", "", "", "(240", ")", "", "", "(76", ")", "", "", "(329", ")"]]}
{"ordinal": 57, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7], "rows": 13, "shape": [13, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, ""], ["June 30,", "", "2025", null, "", "", "2024", null, ""], ["", "", null, null, null, "", null, null, null], ["Productivity and Business Processes", "", "$", "50,567", "", "", "$", "43,599", ""], ["Intelligent Cloud", "", "", "14,022", "", "", "", "13,683", ""]]}
{"ordinal": 59, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 16, "shape": [16, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", "", "", "", "", "", ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, "", "", "", "", "", "", "", "", ""], ["Year Ended June 30,", "", "2025", null, "", "", "", "2024", "", "", "", "2023", ""], ["", "", null, null, null, "", "", "", "", "", "", "", ""], ["Operating lease cost", "", "$", "5,524", "", "", "$", "3,555", "", "", "$", "2,875", ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 60, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 15, "shape": [15, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", "", "", "", "", "", ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, "", "", "", "", "", "", "", "", ""], ["Year Ended June 30,", "", "2025", null, "", "", "", "2024", "", "", "", "2023", ""], ["", "", null, null, null, "", "", "", "", "", "", "", ""], ["Cash paid for amounts included in the measurement of lease liabilities:", "", "", "", "", "", "", "", "", "", "", "", ""], ["Operating cash flows from operating leases", "", "$", "4,931", "", "", "$", "3,550", "", "", "$", "2,706", ""]]}
{"ordinal": 61, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7], "rows": 44, "shape": [44, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["(In millions, except lease term and discount rate)", "", "", null, "", "", "", null, ""], ["", "", "", null, "", "", "", null, ""], ["", "", null, null, null, "", null, null, null], ["June 30,", "", "2025", null, "", "", "2024", null, ""], ["", "", null, null, null, "", null, null, null], ["Operating Leases", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", ""]]}
{"ordinal": 63, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 13, "shape": [13, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Balance, beginning of year", "", "", "7,434", "", "", "", "7,432", "", "", "", "7,464", ""], ["Issued", "", "", "31", "", "", "", "34", "", "", "", "37", ""]]}
{"ordinal": 66, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 51, "shape": [51, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Derivatives", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", null, null, null, "", null, null, null, "", null, null, null]]}
{"ordinal": 67, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 9, "shape": [9, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Stock-based compensation expense", "", "$", "11,974", "", "", "$", "10,734", "", "", "$", "9,611", ""], ["Income tax benefits related to stock-based compensation", "", "", "2,027", "", "", "", "1,826", "", "", "", "1,651", ""]]}
{"ordinal": 69, "kind": "other", "header_rows": 0, "numeric_columns": [3, 7], "rows": 16, "shape": [16, 9], "first_rows": [["", "", "", "", "", "", "", "", ""], ["Shares", null, null, null, "", "", "Weighted AverageGrant-Date FairValue", null, ""], ["", null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, ""], ["(In millions)", null, null, null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null], ["Stock Awards", null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null]]}
{"ordinal": 70, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 9, "shape": [9, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(Shares in millions)", "", "", null, "", "", "", null, "", "", "", null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Shares purchased", "", "", "6", "", "", "", "6", "", "", "", "7", ""], ["Average price per share", "", "$", "385.10", "", "", "$", "339.46", "", "", "$", "245.59", ""]]}
{"ordinal": 71, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 45, "shape": [45, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", "", "", "", "", "", "", "", "", "", ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["Year Ended June 30,", "", "", "2025", "", "", "", "2024", "", "", "", "2023", ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""], ["Productivity and Business Processes", "", "", "", "", "", "", "", "", "", "", "", ""], ["", "", "", "", "", "", "", "", "", "", "", "", ""]]}
{"ordinal": 72, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 12, "shape": [12, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["United States (a)", "", "$", "144,546", "", "", "$", "124,704", "", "", "$", "106,744", ""], ["Other countries", "", "", "137,178", "", "", "", "120,418", "", "", "", "105,171", ""]]}
{"ordinal": 73, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 20, "shape": [20, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["Year Ended June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["Server products and cloud services", "", "$", "98,435", "", "", "$", "79,828", "", "", "$", "65,007", ""], ["Microsoft 365 Commercial products and cloud services", "", "", "87,767", "", "", "", "76,969", "", "", "", "66,949", ""]]}
{"ordinal": 74, "kind": "other", "header_rows": 2, "numeric_columns": [3, 7, 11], "rows": 12, "shape": [12, 13], "first_rows": [["", "", "", "", "", "", "", "", "", "", "", "", ""], ["(In millions)", "", "", null, null, null, null, null, null, null, null, null, ""], ["", null, null, null, null, null, null, null, null, null, null, null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, ""], ["June 30,", "", "2025", null, "", "", "2024", null, "", "", "2023", null, ""], ["", "", null, null, null, "", null, null, null, "", null, null, null], ["United States", "", "$", "230,069", "", "", "$", "186,106", "", "", "$", "114,380", ""], ["Other countries", "", "", "141,833", "", "", "", "115,263", "", "", "", "72,859", ""]]}
```

<a id="run-037"></a>

## 原始 manifest 保留：纠正 JPM 财务摘要被当主表的独立来源标注错误

- 开始时间（UTC）：`2026-09-30T08:51:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_freeze_core.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `6252e0c63a7888e4727690611031901a075513df9f1651c027dc66ab588f6425`。

```text
{
  "name": "p1-core-v1",
  "frozen_at": "2026-09-30T08:51:15.324623+00:00",
  "document_split_unit": "原报告；表、页、受控扫描变体跟随父文档，不另算独立 holdout 文档",
  "holdout_policy": "封存后不据 holdout 失败调参或换样本；失败保留，本轮不追认旧缓存为未见",
  "header_denominators": {
    "classified": "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path",
    "other_multi_numeric": "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path"
  },
  "pdf_quality_gold": "backend/tests/fixtures/p1/pdf-review-candidates-v1.json",
  "documents": [
    {
      "key": "aapl",
      "path": "backend/var/samples/html/aapl-10k.htm",
      "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f",
      "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 42,
          "source_text_excerpt": "September 27, 2025 September 28, 2024 ASSETS: Current assets: Cash and cash equivalents $ 35,934   $ 29,943   Marketable securities 18,763   35,228   Accounts receivable, net 39,777   33,410   Vendor non-trade receivables 33,180   32,833   Inventories 5,718   7,286   Other current assets 14,585   14,287   Total current assets 147,957   152,987   Non-current assets: Marketable securities 77,723   91,479   Property, plant and equipment, net 49,834   45,680   Other non-current assets 83,727   74,83",
          "preceding_context_excerpt": "TS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 29 Apple Inc. CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (In millions) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 22,
          "source_rows": 32,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Net sales:    Products $ 307,003   $ 294,866   $ 298,085      Services 109,158   96,169   85,200   Total net sales 416,161   391,035   383,285   Cost of sales:    Products 194,116   185,233   189,282      Services 26,844   25,119   24,855   Total cost of sales 220,960   210,352   214,137   Gross margin 195,201   180,683   169,148   Operating expenses: Research and development 34,550   31,370   29,915   Selling, general and admi",
          "preceding_context_excerpt": "ments and Supplementary Data All financial statement schedules have been omitted, since the required information is not applicable or is not present in amounts sufficient to require submission of the schedule, or because the information required is included in the consolidated financial statements and accompanying notes. Apple Inc. | 2025 Form 10-K | 28 Apple Inc. CONSOLIDATED STATEMENTS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 44,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Cash, cash equivalents, and restricted cash and cash equivalents, beginning balances $ 29,943   $ 30,737   $ 24,977   Operating activities: Net income 112,010   93,736   96,995   Adjustments to reconcile net income to cash generated by operating activities: Depreciation and amortization 11,698   11,445   11,519   Share-based compensation expense 12,863   11,688   10,833   Other ( 89 ) ( 2,266 ) ( 2,227 ) Changes in operating as",
          "preceding_context_excerpt": ". | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 31 Apple Inc. CONSOLIDATED STATEMENTS OF SHAREHOLDERS’ EQUITY (In millions, except per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 32 Apple Inc. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "baba",
      "path": "backend/var/samples/html/baba-20f.htm",
      "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1577552/000095017025090161/baba-20250331.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 39,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n        \n        \n      As of March 31, \n        \n     \n     \n        \n        \n        \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n   ",
          "preceding_context_excerpt": "  \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 5 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED STATEM ENTS OF COMPREHENSIVE INCOME   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 6 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED B ALANCE SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 36,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n    ",
          "preceding_context_excerpt": "on of reportable segments as discussed in Note 5 and Note 28 to the consolidated financial statements, as to which the date is May 23, 2024, and except for the change in the presentation of segment information as discussed in Note 2(ai) and Note 28 to the consolidated financial statements, as to which the date is June 26, 2025   We served as the Company’s auditor from 1999 to 2023. \n   F- 4 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 47,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n        \n        \n  ",
          "preceding_context_excerpt": "ERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 10 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STATEMENTS OF CHANGES IN SHAREHOLDERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 11 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STA TEMENTS OF CASH FLOWS       \n   "
        }
      ]
    },
    {
      "key": "jpm",
      "path": "backend/var/samples/html/jpm-10k.htm",
      "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d",
      "source_url": "https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 64,
          "source_rows": 51,
          "source_text_excerpt": "As of or for the year ended December 31, (in millions, except per share, ratio, employee data and where otherwise noted) 2025 2024 2023 Selected income statement data Total net revenue $ 182,447   $ 177,556  (g) $ 158,104  Total noninterest expense 95,640   91,797  (g) 87,172  Pre-provision profit (a) 86,807   85,759  70,932  Provision for credit losses 14,212   (e) 10,678  9,320  Income before income tax expense 72,595   75,081  61,612  Income tax expense 15,547   16,610  12,060  Net income $ 5",
          "preceding_context_excerpt": "r the years ended December 31, 2025, 2024 and 2023, (iii) the Consolidated balance sheets as of December 31, 2025 and 2024, (iv) the Consolidated statements of changes in stockholders’ equity for the years ended December 31, 2025, 2024 and 2023, (v) the Consolidated statements of cash flows for the years ended December 31, 2025, 2024 and 2023, and (vi) the Notes to Consolidated Financial Statements. Table of contents Financial  THREE-YEAR SUMMARY OF CONSOLIDATED FINANCIAL HIGHLIGHTS (unaudited) "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 328,
          "source_rows": 38,
          "source_text_excerpt": "Year ended December 31, (in millions, except per share data) 2025 2024 2023 Revenue Investment banking fees $ 9,615   $ 8,910   $ 6,519   Principal transactions 27,212   24,787   24,460   Lending- and deposit-related fees 9,093   7,606   7,413   Asset management fees 20,327   17,801   15,220   Commissions and other fees 8,539   7,530   6,836   Investment securities losses ( 57 ) ( 1,021 ) ( 3,180 ) Mortgage fees and related income 1,381   1,401   1,176   Card income 4,720   5,497   4,784   Other",
          "preceding_context_excerpt": "s with specialized skill and knowledge to assist in evaluating the reasonableness of management’s estimate by (a) developing an independent estimate of the fair value for a sample of certain level 3 financial instruments using independently developed unobservable inputs and (b) comparing the independent estimate of the fair value to management’s estimate. New York, New York February 13, 2026 We have served as the Firm’s auditor since 1965.   JPMorgan Chase & Co. Consolidated statements of income"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 650,
          "source_rows": 32,
          "source_text_excerpt": "Statements of cash flows Year ended December 31,  (in millions) 2025 2024 2023 Operating activities Net income $ 57,048   $ 58,471   $ 49,552   Less: Net income of subsidiaries and affiliates 71,163   72,781   62,868   Parent company net loss ( 14,115 ) ( 14,310 ) ( 13,316 ) Cash dividends from subsidiaries and affiliates 50,000   37,000   61,000   Other operating adjustments 8,583   ( 44,671 ) 9,412   Net cash provided by/(used in) operating activities 44,468   ( 21,981 ) 57,096   Investing act",
          "preceding_context_excerpt": "d in 2024 and effective for 2025. (g) Included the net gain related to Visa shares of $ 7.9  billion recorded in the second quarter of 2024. Refer to Note 6 for additional information. (h) Included a $ 1.0  billion contribution of Visa shares to the JPMorgan Chase Foundation recorded in the second quarter of 2024. Refer to Note 6 for additional information. Notes to consolidated financial statements Note 33 –  Parent Company The following tables present Parent Company-only financial statements. "
        }
      ]
    },
    {
      "key": "msft",
      "path": "backend/var/samples/html/msft-10k.htm",
      "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
      "source_url": "https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 65,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n     \n     \n        \n        \n        \n     \n     \n      Assets \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n      Current assets: \n     ",
          "preceding_context_excerpt": "le sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 46,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions, except per share amounts) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n       ",
          "preceding_context_excerpt": "lative to broad-based indices to facilitate portfolio diversification.   Equity   Securities held in our equity investments portfolio are subject to price risk.   SENSITIVITY ANALYSIS The following table sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 62,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Operations \n   ",
          "preceding_context_excerpt": "s, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n      Refer to accompanying notes.   \n   52 \n   \n   PART II Item 8   \n   CASH FLOWS S TATEMENTS   \n   "
        }
      ]
    },
    {
      "key": "tsla",
      "path": "backend/var/samples/html/tsla-10k.htm",
      "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 22,
          "source_rows": 43,
          "source_text_excerpt": "December 31, 2024 December 31, 2023 Assets Current assets Cash and cash equivalents $ 16,139   $ 16,398   Short-term investments 20,424   12,696   Accounts receivable, net 4,418   3,508   Inventory 12,017   13,626   Prepaid expenses and other current assets 5,362   3,388   Total current assets 58,360   49,616   Operating lease vehicles, net 5,581   5,989   Solar energy systems, net 4,924   5,229   Property, plant and equipment, net 35,836   29,725   Operating lease right-of-use assets 5,160   4,",
          "preceding_context_excerpt": "reserve for certain Tesla vehicle models and (b) comparing the independent estimate to management’s estimate. Developing the independent estimate involved evaluating the appropriateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 40,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Revenues Automotive sales $ 72,480   $ 78,509   $ 67,210   Automotive regulatory credits 2,763   1,790   1,776   Automotive leasing 1,827   2,120   2,476   Total automotive revenues 77,070   82,419   71,462   Energy generation and storage 10,086   6,035   3,909   Services and other 10,534   8,319   6,091   Total revenues 97,690   96,773   81,462   Cost of revenues Automotive sales 61,870   65,121   49,599   Automotive leasing 1,003   1,268   1,509   Total a",
          "preceding_context_excerpt": "ateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 48 Tesla, Inc. Consolidated Statements of Operations (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 53,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Cash Flows from Operating Activities Net income $ 7,153   $ 14,974   $ 12,587   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation, amortization and impairment 5,368   4,667   3,747   Stock-based compensation 1,999   1,812   1,560   Inventory and purchase commitments write-downs 335   463   177   Foreign currency transaction net unrealized (gain) loss ( 73 ) ( 144 ) 81   Deferred income taxes 477   ( 6,349 ) ( 196",
          "preceding_context_excerpt": "anying notes are an integral part of these consolidated financial statements. 49 Tesla, Inc. Consolidated Statements of Comprehensive Income (in millions) The accompanying notes are an integral part of these consolidated financial statements. 50 Tesla, Inc. Consolidated Statements of Redeemable Noncontrolling Interests and Equity (in millions) The accompanying notes are an integral part of these consolidated financial statements. 51 Tesla, Inc. Consolidated Statements of Cash Flows (in millions)"
        }
      ]
    },
    {
      "key": "amzn",
      "path": "backend/var/samples/html-new/amzn-10k.htm",
      "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 88,
          "source_rows": 11,
          "source_text_excerpt": "32.2 Certification of Brian T. Olsavsky, Senior Vice President and Chief Financial Officer of Amazon.com, Inc., pursuant to 18 U.S.C. Section 1350. 97.1 Amazon.com, Inc. Clawback Policy (incorporated by reference to the Company ’ s Annual Report on Form 10-K for the Year ended December 31, 2023). 101 The following financial statements from the Company’s Annual Report on Form 10-K for the year ended December 31, 2025, formatted in Inline XBRL: (i) Consolidated Statements of Cash Flows, (ii) Conso",
          "preceding_context_excerpt": "e three years ended December 31, 2025  Notes to Consolidated Financial Statements  Report of Ernst & Young LLP, Independent Registered Public Accounting Firm  (2)  Index to Financial Statement Schedules:  All schedules have been omitted because the required information is included in the consolidated financial statements or the notes thereto, or because it is not required.  (3)  Index to Exhibits  See exhibits listed under Part (b) below.  (b)  Exhibits: 76 Table of Contents 77 Table of Contents"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 35,
          "source_rows": 28,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 Net product sales $ 255,887   $ 272,311   $ 296,266   Net service sales 318,898   365,648   420,658   Total net sales 574,785   637,959   716,924   Operating expenses: Cost of sales 304,739   326,288   356,414   Fulfillment 90,619   98,505   109,074   Technology and infrastructure 85,622   88,544   108,521   Sales and marketing 44,370   43,907   47,129   General and administrative 11,816   11,359   11,172   Other operating expense (income), net 767   ",
          "preceding_context_excerpt": "a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions) See accompanying notes to consolidated financial statements. 36 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF OPERATIONS (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 34,
          "source_rows": 39,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 CASH, CASH EQUIVALENTS, AND RESTRICTED CASH, BEGINNING OF PERIOD $ 54,253   $ 73,890   $ 82,312   OPERATING ACTIVITIES: Net income 30,425   59,248   77,670   Adjustments to reconcile net income to net cash from operating activities: Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other 48,663   52,795   65,756   Stock-based compensation 24,023   22,011   19,467   Non-operating expense ",
          "preceding_context_excerpt": "does not alter in any way our opinion on the consolidated financial statements, taken as a whole, and we are not, by communicating the critical audit matter below, providing a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions)"
        }
      ]
    },
    {
      "key": "gs",
      "path": "backend/var/samples/html-new/gs-10k.htm",
      "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141",
      "source_url": "https://www.sec.gov/Archives/edgar/data/886982/000088698226000091/gs-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 235,
          "source_rows": 43,
          "source_text_excerpt": "As of December $ in millions 2025 2024 Assets Cash and cash equivalents $ 164,259   $ 182,092   Collateralized agreements: Securities purchased under agreements to resell (includes  $ 126,007   and $ 179,793  at fair value) 126,007   180,062   Securities borrowed (includes  $ 51,581  and $ 46,902  at fair value) 208,208   194,645   Customer and other receivables (includes  $ 315  and $ 23  at fair value) 185,842   133,717   Trading assets (at fair value and includes  $ 158,641  and $ 148,417  pl",
          "preceding_context_excerpt": " and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings  Consolidated Statements of Comprehensive Income  The accompanying notes are an integral part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 232,
          "source_rows": 41,
          "source_text_excerpt": "Year Ended December in millions, except per share amounts 2025 2024 2023 Revenues     Investment banking $ 9,348   $ 7,738   $ 6,218   Investment management 11,749   10,596   9,532   Commissions and fees 4,042   4,086   3,789   Market making 17,993   18,390   18,238   Other principal transactions 1,592   4,646   2,126   Total non-interest revenues 44,724   45,456   39,903   Interest income 80,373   81,397   68,515   Interest expense 66,814   73,341   62,164   Net interest income 13,559   8,056  ",
          "preceding_context_excerpt": "assist in evaluating the reasonableness of management’s estimate by (a) developing an independent range of prices for a sample of certain level 3 hybrid financial instruments using independently developed assumptions, and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 239,
          "source_rows": 63,
          "source_text_excerpt": "Year Ended December $ in millions 2025 2024 2023 Cash flows from operating activities     Net earnings $ 17,176   $ 14,276   $ 8,516   Adjustments to reconcile net earnings to net cash used for operating activities:     Depreciation and amortization 2,182   2,392   4,856   Deferred income taxes 204   ( 800 ) ( 1,360 ) Share-based compensation 3,445   2,663   2,085   Provision for credit losses ( 1,113 ) 1,348   1,028   Changes in operating assets and liabilities:     Customer and other receivabl",
          "preceding_context_excerpt": " part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets  The accompanying notes are an integral part of these consolidated financial statements.  THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Changes in Shareholders’ Equity  The accompanying notes are an integral part of these consolidated financial statements. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "meta-2024",
      "path": "backend/var/samples/p1-unseen/meta-2024.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff",
      "bytes": 2369878,
      "frozen_at": "2026-09-30T08:10:23+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 36,
          "source_text_excerpt": "December 31,   2024 2023 Assets     Current assets:     Cash and cash equivalents $ 43,889   $ 41,862   Marketable securities 33,926   23,541   Accounts receivable, net 16,994   16,169   Prepaid expenses and other current assets 5,236   3,793   Total current assets 100,045   85,365   Non-marketable equity securities 6,070   6,141   Property and equipment, net 121,346   96,587   Operating lease right-of-use assets 14,922   13,294   Goodwill 20,654   20,654   Other assets 13,017   7,582   Total as",
          "preceding_context_excerpt": "r financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 25,
          "source_rows": 21,
          "source_text_excerpt": "  Year Ended December 31,  2024 2023 2022 Revenue $ 164,501   $ 134,902   $ 116,609   Costs and expenses:     Cost of revenue 30,161   25,959   25,249   Research and development 43,873   38,483   35,338   Marketing and sales 11,347   12,301   15,262   General and administrative 9,740   11,408   11,816   Total costs and expenses 95,121   88,151   87,665   Income from operations 69,380   46,751   28,944   Interest and other income (expense), net 1,283   677   ( 125 ) Income before provision for in",
          "preceding_context_excerpt": "come inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value) See Accompanying Notes to Consolidated Financial Statements. 86 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF INCOME (In millions, except per share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 28,
          "source_rows": 48,
          "source_text_excerpt": "Year Ended December 31,   2024 2023 2022 Cash flows from operating activities Net income $ 62,360   $ 39,098   $ 23,200   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 15,498   11,178   8,686   Share-based compensation 16,690   14,027   11,992   Deferred income taxes ( 4,738 ) 131   ( 3,286 ) Impairment charges for facilities consolidation 383   2,432   2,218   Data center assets abandonment —   ( 224 ) 1,341   Other 87   635   64",
          "preceding_context_excerpt": ". CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME  (In millions) See Accompanying Notes to Consolidated Financial Statements. 88 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF STOCKHOLDERS' EQUITY  (In millions, except per share amounts) _______________________ (1) Our dividend program began in the  first  quarter of 2024. See Accompanying Notes to Consolidated Financial Statements. 89 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "wmt-2025",
      "path": "backend/var/samples/p1-unseen/wmt-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893",
      "bytes": 2335187,
      "frozen_at": "2026-09-30T08:10:26+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 51,
          "source_rows": 51,
          "source_text_excerpt": "As of January 31, (Amounts in millions) 2025 2024 ASSETS Current assets: Cash and cash equivalents $ 9,037   $ 9,867   Receivables, net 9,975   8,796   Inventories 56,435   54,892   Prepaid expenses and other 4,011   3,322   Total current assets 79,458   76,877   Property and equipment, net 119,993   110,810   Operating lease right-of-use assets 13,599   13,673   Finance lease right-of-use assets, net 6,112   5,855   Goodwill 28,792   28,113   Other long-term assets 12,869   17,071   Total asset",
          "preceding_context_excerpt": "ections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 49,
          "source_rows": 33,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions, except per share data) 2025 2024 2023 Revenues: Net sales $ 674,538   $ 642,637   $ 605,881   Membership and other income 6,447   5,488   5,408   Total revenues 680,985   648,125   611,289   Costs and expenses: Cost of sales 511,753   490,142   463,721   Operating, selling, general and administrative expenses 139,884   130,971   127,140   Operating income 29,348   27,012   20,428   Interest: Debt 2,249   2,259   1,787   Finance lease 479   424",
          "preceding_context_excerpt": "n the financial statements.  Because of its inherent limitations, internal control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 53,
          "source_rows": 53,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions) 2025 2024 2023 Cash flows from operating activities: Consolidated net income $ 20,157   $ 16,270   $ 11,292   Adjustments to reconcile consolidated net income to net cash provided by operating activities: Depreciation and amortization 12,973   11,853   10,945   Investment (gains) and losses, net 878   3,193   1,683   Deferred income taxes ( 635 ) ( 175 ) 449   Other operating activities 2,889   2,642   1,919   Changes in certain assets and lia",
          "preceding_context_excerpt": "gree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets  See accompanying notes.  55 Walmart Inc. Consolidated Statements of Shareholders' Equity  See accompanying notes. 56 Walmart Inc. Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "cost-2025",
      "path": "backend/var/samples/p1-unseen/cost-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00",
      "bytes": 1439071,
      "frozen_at": "2026-09-30T08:10:29+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 28,
          "source_rows": 40,
          "source_text_excerpt": "August 31, 2025 September 1, 2024 ASSETS CURRENT ASSETS Cash and cash equivalents $ 14,161   $ 9,906   Short-term investments 1,123   1,238   Receivables, net 3,203   2,721   Merchandise inventories 18,116   18,647   Other current assets 1,777   1,734   Total current assets 38,380   34,246   OTHER ASSETS Property and equipment, net 31,909   29,032   Operating lease right-of-use assets 2,725   2,617   Other long-term assets 4,085   3,936   TOTAL ASSETS $ 77,099   $ 69,831   LIABILITIES AND EQUITY",
          "preceding_context_excerpt": "ATED STATEMENTS OF INCOME (amounts in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 37 Table of Contents COSTCO WHOLESALE CORPORATION  CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 38 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 26,
          "source_rows": 25,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 REVENUE Net sales $ 269,912   $ 249,625   $ 237,710   Membership fees 5,323   4,828   4,580   Total revenue 275,235   254,453   242,290   OPERATING EXPENSES Merchandise costs 239,886   222,358   212,586   Selling, general and administrative 24,966   22,810   21,590   Operating income 10,383   9,285   8,114   OTHER INCOME (EXPENSE) Interest expense ( 154 ) ( 169 ) ( 160 ) Interest income and other, ne",
          "preceding_context_excerpt": "l control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ KPMG LLP Seattle, Washington October 7, 2025 36 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF INCOME (amounts in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 43,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 CASH FLOWS FROM OPERATING ACTIVITIES Net income $ 8,099   $ 7,367   $ 6,292   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 2,426   2,237   2,077   Non-cash lease expense 303   315   412   Stock-based compensation 860   818   774   Impairment of assets and other non-cash operating activities, net ( 117 ) ( 9 ) 495   Changes in operatin",
          "preceding_context_excerpt": "TCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data) The accompanying notes are an integral part of these consolidated financial statements. 39 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF EQUITY (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 40 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF CASH FLOWS (amounts in millions)"
        }
      ]
    },
    {
      "key": "000001",
      "path": "backend/var/samples/a-share/000001-annual.pdf",
      "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/000001-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/000001-text.pdf",
          "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/000001-scan.pdf",
          "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "600519",
      "path": "backend/var/samples/a-share/600519-annual.pdf",
      "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/600519-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/600519-text.pdf",
          "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/600519-scan.pdf",
          "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "601318",
      "path": "backend/var/samples/a-share/601318-annual.pdf",
      "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/601318-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/601318-text.pdf",
          "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/601318-scan.pdf",
          "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    }
  ]
}
```

<a id="run-038"></a>

## 将 MSFT 空行表头与 GS 利润表真实失败输入保存为离线回归 fixture

- 开始时间（UTC）：`2026-09-30T08:54:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_capture_regressions.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `a81b821fb786a364f799ab41e222f605d4a5710bf7f7754973fb9f8757a3252e`。

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_capture_regressions.py", line 58, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_capture_regressions.py", line 44, in main
    capture.feed(capture.source)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\html\parser.py", line 167, in feed
    self.goahead(0)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\html\parser.py", line 259, in goahead
    k = self.parse_starttag(i)
        ^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\html\parser.py", line 474, in parse_starttag
    self.handle_starttag(tag, attrs)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_capture_regressions.py", line 29, in handle_starttag
    self.stack.append((self.ordinal, self.offset()))
                                     ^^^^^^^^^^^^^
TypeError: 'int' object is not callable
```

<a id="run-039"></a>

## 真实源码截取：使用不冲突的定位方法重跑

- 开始时间（UTC）：`2026-09-30T08:54:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_capture_regressions.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `d85c44f161ab00c41681211db08d5035f4139c1c0fd66f169146561d5abac432`。

```text
{"fixture": "msft-10k-18.json", "source_sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "ordinal": 18, "html_sha256": "6d4af916c8898a0407133bf795fce523bc23d08c0ac41233c400d2f2f0b0b780"}
{"fixture": "msft-10k-23.json", "source_sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "ordinal": 23, "html_sha256": "4425fab0c476fabdbb4689027a295c6b58231311bc388b1362232ca1bd962c07"}
{"fixture": "msft-10k-25.json", "source_sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "ordinal": 25, "html_sha256": "84f77cb03b9b77f5f85e10690e881a01d22da4f2307511a9234e2dc7011bac97"}
{"fixture": "msft-10k-26.json", "source_sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "ordinal": 26, "html_sha256": "9223f31921025ff6463e70cd4cb108ad7cc73d1298acc5b12098107cafd822fc"}
{"fixture": "gs-10k-232.json", "source_sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "ordinal": 232, "html_sha256": "2a5bab9a0a54eb756db21310252d06765e9f3116f12f8edb3f242e3f7f774c9e"}
```

<a id="run-040"></a>

## 内部空行、GS 分类、自定义前缀超时边界回归

- 开始时间（UTC）：`2026-09-30T08:54:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_timeout.py tests/test_ingest_header.py tests/test_ingest_quality.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `c1cd0fb236bfeba9d4eced5270a999eebed3785b79b2c5cb63bff6b3b647f4b7`。

```text
...................F................................................     [100%]
================================== FAILURES ===================================
_ test_ingest_stream_timeout_exemption_tracks_actual_api_prefix[/custom/ingest-events-extra/job-504] _

path = '/custom/ingest-events-extra/job', expected = 504

    @pytest.mark.parametrize(
        "path,expected",
        [
            ("/custom/ingest-events/job", 200),
            ("/custom/ingest-jobs/job", 504),
            ("/custom/ingest-events-extra/job", 504),
        ],
    )
    async def test_ingest_stream_timeout_exemption_tracks_actual_api_prefix(path, expected):
        messages = []

        async def slow(scope, receive, send):
            await asyncio.sleep(0.04)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"done"})

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        middleware = RequestTimeoutMiddleware(
            slow,
            config=_manager(
                ConfigFile(
                    app=AppSection(api_prefix="/custom"),
                    http=HttpSection(request_timeout_s=0.01, request_timeout_skip_paths=[]),
                )
            ),
        )
        await middleware({"type": "http", "path": path, "method": "GET"}, receive, send)
>       assert messages[0]["status"] == expected
E       assert 200 == 504

tests\test_timeout.py:62: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_timeout.py::test_ingest_stream_timeout_exemption_tracks_actual_api_prefix[/custom/ingest-events-extra/job-504]
1 failed, 67 passed, 1 warning in 2.04s
```

<a id="run-041"></a>

## 仅开发集修复后复验同一 core 与已消费 holdout，保留首次失败

- 开始时间（UTC）：`2026-09-30T08:54:35+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `d18e68e71a2e572c03b411918a5338301443841633c84118f09c87d30860d24a`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [36, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [40, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 64, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 650, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [232, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [41, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [48, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 88, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [193, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"manifest_sha256": "d3376c527a42fc8775178f8018a3863e753df4bc1d1036686d03f0098ed24d24", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [772, 820]}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": ["other_multi_header 未达 0.95：772/820"], "status": "failed"}
```

<a id="run-042"></a>

## 来源核对排除 JPM 财务摘要与母公司报表；所有修订版本保留

- 开始时间（UTC）：`2026-09-30T08:57:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_freeze_core.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `06df102cf266effb20790947058554efcd9fd43cd0de97603df67ecdf910b8af`。

```text
{
  "name": "p1-core-v1",
  "frozen_at": "2026-09-30T08:57:21.245552+00:00",
  "document_split_unit": "原报告；表、页、受控扫描变体跟随父文档，不另算独立 holdout 文档",
  "holdout_policy": "封存后不据 holdout 失败调参或换样本；失败保留，本轮不追认旧缓存为未见",
  "header_denominators": {
    "classified": "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path",
    "other_multi_numeric": "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path"
  },
  "pdf_quality_gold": "backend/tests/fixtures/p1/pdf-review-candidates-v1.json",
  "documents": [
    {
      "key": "aapl",
      "path": "backend/var/samples/html/aapl-10k.htm",
      "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f",
      "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 42,
          "source_text_excerpt": "September 27, 2025 September 28, 2024 ASSETS: Current assets: Cash and cash equivalents $ 35,934   $ 29,943   Marketable securities 18,763   35,228   Accounts receivable, net 39,777   33,410   Vendor non-trade receivables 33,180   32,833   Inventories 5,718   7,286   Other current assets 14,585   14,287   Total current assets 147,957   152,987   Non-current assets: Marketable securities 77,723   91,479   Property, plant and equipment, net 49,834   45,680   Other non-current assets 83,727   74,83",
          "preceding_context_excerpt": "TS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 29 Apple Inc. CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (In millions) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 22,
          "source_rows": 32,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Net sales:    Products $ 307,003   $ 294,866   $ 298,085      Services 109,158   96,169   85,200   Total net sales 416,161   391,035   383,285   Cost of sales:    Products 194,116   185,233   189,282      Services 26,844   25,119   24,855   Total cost of sales 220,960   210,352   214,137   Gross margin 195,201   180,683   169,148   Operating expenses: Research and development 34,550   31,370   29,915   Selling, general and admi",
          "preceding_context_excerpt": "ments and Supplementary Data All financial statement schedules have been omitted, since the required information is not applicable or is not present in amounts sufficient to require submission of the schedule, or because the information required is included in the consolidated financial statements and accompanying notes. Apple Inc. | 2025 Form 10-K | 28 Apple Inc. CONSOLIDATED STATEMENTS OF OPERATIONS (In millions, except number of shares, which are reflected in thousands, and per-share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 44,
          "source_text_excerpt": "Years ended September 27, 2025 September 28, 2024 September 30, 2023 Cash, cash equivalents, and restricted cash and cash equivalents, beginning balances $ 29,943   $ 30,737   $ 24,977   Operating activities: Net income 112,010   93,736   96,995   Adjustments to reconcile net income to cash generated by operating activities: Depreciation and amortization 11,698   11,445   11,519   Share-based compensation expense 12,863   11,688   10,833   Other ( 89 ) ( 2,266 ) ( 2,227 ) Changes in operating as",
          "preceding_context_excerpt": ". | 2025 Form 10-K | 30 Apple Inc. CONSOLIDATED BALANCE SHEETS (In millions, except number of shares, which are reflected in thousands, and par value) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 31 Apple Inc. CONSOLIDATED STATEMENTS OF SHAREHOLDERS’ EQUITY (In millions, except per-share amounts) See accompanying Notes to Consolidated Financial Statements. Apple Inc. | 2025 Form 10-K | 32 Apple Inc. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "baba",
      "path": "backend/var/samples/html/baba-20f.htm",
      "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1577552/000095017025090161/baba-20250331.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 39,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n        \n        \n      As of March 31, \n        \n     \n     \n        \n        \n        \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n   ",
          "preceding_context_excerpt": "  \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 5 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED STATEM ENTS OF COMPREHENSIVE INCOME   \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 6 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED CONSOLIDATED B ALANCE SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 36,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n    ",
          "preceding_context_excerpt": "on of reportable segments as discussed in Note 5 and Note 28 to the consolidated financial statements, as to which the date is May 23, 2024, and except for the change in the presentation of segment information as discussed in Note 2(ai) and Note 28 to the consolidated financial statements, as to which the date is June 26, 2025   We served as the Company’s auditor from 1999 to 2023. \n   F- 4 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLI DATED INCOME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 47,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n        \n        \n      Year ended March 31, \n        \n     \n     \n        \n        \n      2023 \n        \n        \n      2024 \n        \n        \n      2025 \n        \n     \n     \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      RMB \n        \n        \n      US$ \n        \n     \n     \n        \n        \n        \n        \n        \n  ",
          "preceding_context_excerpt": "ERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 10 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STATEMENTS OF CHANGES IN SHAREHOLDERS’ EQUITY (CONTINUED)     \n      The accompanying notes form an integral part of these consolidated financial statements. \n   F- 11 \n   \n   Table of Contents \n     \n   ALIBABA GROUP HOLDING LIMITED   CONSOLIDATED STA TEMENTS OF CASH FLOWS       \n   "
        }
      ]
    },
    {
      "key": "jpm",
      "path": "backend/var/samples/html/jpm-10k.htm",
      "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d",
      "source_url": "https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 332,
          "source_rows": 38,
          "source_text_excerpt": "December 31, (in millions, except share data) 2025 2024 Assets Cash and due from banks $ 21,742   $ 23,372   Deposits with banks 321,596   445,945   Federal funds sold and securities purchased under resale agreements (included  $ 327,018  and $ 286,771  at fair value) 336,426   295,001   Securities borrowed (included  $ 98,111  and $ 83,962  at fair value) 286,191   219,546   Trading assets (included assets pledged of  $ 165,927  and $ 136,070 ) 802,873   637,784   Available-for-sale securities ",
          "preceding_context_excerpt": "ependent estimate of the fair value to management’s estimate. New York, New York February 13, 2026 We have served as the Firm’s auditor since 1965.   JPMorgan Chase & Co. Consolidated statements of income The Notes to Consolidated Financial Statements are an integral part of these statements. JPMorgan Chase & Co. Consolidated statements of comprehensive income The Notes to Consolidated Financial Statements are an integral part of these statements. JPMorgan Chase & Co. Consolidated balance sheets"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 328,
          "source_rows": 38,
          "source_text_excerpt": "Year ended December 31, (in millions, except per share data) 2025 2024 2023 Revenue Investment banking fees $ 9,615   $ 8,910   $ 6,519   Principal transactions 27,212   24,787   24,460   Lending- and deposit-related fees 9,093   7,606   7,413   Asset management fees 20,327   17,801   15,220   Commissions and other fees 8,539   7,530   6,836   Investment securities losses ( 57 ) ( 1,021 ) ( 3,180 ) Mortgage fees and related income 1,381   1,401   1,176   Card income 4,720   5,497   4,784   Other",
          "preceding_context_excerpt": "s with specialized skill and knowledge to assist in evaluating the reasonableness of management’s estimate by (a) developing an independent estimate of the fair value for a sample of certain level 3 financial instruments using independently developed unobservable inputs and (b) comparing the independent estimate of the fair value to management’s estimate. New York, New York February 13, 2026 We have served as the Firm’s auditor since 1965.   JPMorgan Chase & Co. Consolidated statements of income"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 337,
          "source_rows": 57,
          "source_text_excerpt": "Year ended December 31, (in millions) 2025 2024 2023 Operating activities Net income $ 57,048   $ 58,471   $ 49,552   Adjustments to reconcile net income to net cash provided by operating activities: Provision for credit losses 14,212   10,678   9,320   Depreciation and amortization 8,821   7,938   7,512   Deferred tax (benefit)/expense 5,611   2,004   ( 4,534 ) Estimated bargain purchase gain associated with the First Republic acquisition —   ( 103 ) ( 2,775 ) Initial gain on the Visa share exc",
          "preceding_context_excerpt": "Investments in Tax Credit Structures Using the Proportional Amortization Method accounting guidance. Effective January 1, 2023, the Firm adopted the Financial Instruments – Credit Losses: Troubled Debt Restructurings, and Derivatives and Hedging: Fair Value Hedging – Portfolio Layer Method accounting guidance. Refer to Note 1 for further information. The Notes to Consolidated Financial Statements are an integral part of these statements. JPMorgan Chase & Co. Consolidated statements of cash flows"
        }
      ]
    },
    {
      "key": "msft",
      "path": "backend/var/samples/html/msft-10k.htm",
      "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
      "source_url": "https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 25,
          "source_rows": 65,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n     \n     \n        \n        \n        \n     \n     \n      Assets \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n      Current assets: \n     ",
          "preceding_context_excerpt": "le sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n   "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 46,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions, except per share amounts) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n       ",
          "preceding_context_excerpt": "lative to broad-based indices to facilitate portfolio diversification.   Equity   Securities held in our equity investments portfolio are subject to price risk.   SENSITIVITY ANALYSIS The following table sets forth the potential loss in future earnings or fair values, including associated derivatives, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n   "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 62,
          "source_text_excerpt": "\n     \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n      \n     \n     \n      (In millions) \n        \n        \n        \n        \n        \n        \n        \n        \n        \n     \n     \n        \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Year Ended June 30, \n        \n      2025 \n        \n        \n      2024 \n        \n        \n      2023 \n        \n     \n     \n        \n        \n        \n        \n     \n     \n      Operations \n   ",
          "preceding_context_excerpt": "s, resulting from hypothetical changes in relevant market rates or prices:     \n      \n   49 \n   \n   PART II Item 8   \n   ITEM 8. FINANCIAL STATE MENTS AND SUPPLEMENTARY DATA INC OME STATEMENTS   \n      Refer to accompanying notes.   \n   50 \n   \n   PART II Item 8   \n   COMPREHENSIVE IN COME STATEMENTS   \n      Refer to accompanying notes.   \n   51 \n   \n   PART II Item 8   \n   BALANCE  SHEETS   \n      Refer to accompanying notes.   \n   52 \n   \n   PART II Item 8   \n   CASH FLOWS S TATEMENTS   \n   "
        }
      ]
    },
    {
      "key": "tsla",
      "path": "backend/var/samples/html/tsla-10k.htm",
      "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 22,
          "source_rows": 43,
          "source_text_excerpt": "December 31, 2024 December 31, 2023 Assets Current assets Cash and cash equivalents $ 16,139   $ 16,398   Short-term investments 20,424   12,696   Accounts receivable, net 4,418   3,508   Inventory 12,017   13,626   Prepaid expenses and other current assets 5,362   3,388   Total current assets 58,360   49,616   Operating lease vehicles, net 5,581   5,989   Solar energy systems, net 4,924   5,229   Property, plant and equipment, net 35,836   29,725   Operating lease right-of-use assets 5,160   4,",
          "preceding_context_excerpt": "reserve for certain Tesla vehicle models and (b) comparing the independent estimate to management’s estimate. Developing the independent estimate involved evaluating the appropriateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 23,
          "source_rows": 40,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Revenues Automotive sales $ 72,480   $ 78,509   $ 67,210   Automotive regulatory credits 2,763   1,790   1,776   Automotive leasing 1,827   2,120   2,476   Total automotive revenues 77,070   82,419   71,462   Energy generation and storage 10,086   6,035   3,909   Services and other 10,534   8,319   6,091   Total revenues 97,690   96,773   81,462   Cost of revenues Automotive sales 61,870   65,121   49,599   Automotive leasing 1,003   1,268   1,509   Total a",
          "preceding_context_excerpt": "ateness of certain aspects of management’s significant assumptions related to the nature and frequency of future claims. /s/  PricewaterhouseCoopers LLP San Jose, California January 29, 2025 We have served as the Company’s auditor since 2005. 47 Tesla, Inc. Consolidated Balance Sheets (in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 48 Tesla, Inc. Consolidated Statements of Operations (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 26,
          "source_rows": 53,
          "source_text_excerpt": "Year Ended December 31, 2024 2023 2022 Cash Flows from Operating Activities Net income $ 7,153   $ 14,974   $ 12,587   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation, amortization and impairment 5,368   4,667   3,747   Stock-based compensation 1,999   1,812   1,560   Inventory and purchase commitments write-downs 335   463   177   Foreign currency transaction net unrealized (gain) loss ( 73 ) ( 144 ) 81   Deferred income taxes 477   ( 6,349 ) ( 196",
          "preceding_context_excerpt": "anying notes are an integral part of these consolidated financial statements. 49 Tesla, Inc. Consolidated Statements of Comprehensive Income (in millions) The accompanying notes are an integral part of these consolidated financial statements. 50 Tesla, Inc. Consolidated Statements of Redeemable Noncontrolling Interests and Equity (in millions) The accompanying notes are an integral part of these consolidated financial statements. 51 Tesla, Inc. Consolidated Statements of Cash Flows (in millions)"
        }
      ]
    },
    {
      "key": "amzn",
      "path": "backend/var/samples/html-new/amzn-10k.htm",
      "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 37,
          "source_rows": 34,
          "source_text_excerpt": "December 31,   2024 2025 ASSETS Current assets: Cash and cash equivalents $ 78,779   $ 86,810   Marketable securities 22,423   36,219   Inventories 34,214   38,325   Accounts receivable, net and other 55,451   67,729   Total current assets 190,867   229,083   Property and equipment, net 252,665   357,025   Operating leases 76,141   86,054   Goodwill 23,074   23,273   Other assets 82,147   122,607   Total assets $ 624,894   $ 818,042   LIABILITIES AND STOCKHOLDERS’ EQUITY Current liabilities: Acc",
          "preceding_context_excerpt": "See accompanying notes to consolidated financial statements. 36 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF OPERATIONS (in millions, except per share data)  See accompanying notes to consolidated financial statements. 37 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME  (in millions) See accompanying notes to consolidated financial statements. 38 Table of Contents AMAZON.COM, INC. CONSOLIDATED BALANCE SHEETS (in millions, except per share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 35,
          "source_rows": 28,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 Net product sales $ 255,887   $ 272,311   $ 296,266   Net service sales 318,898   365,648   420,658   Total net sales 574,785   637,959   716,924   Operating expenses: Cost of sales 304,739   326,288   356,414   Fulfillment 90,619   98,505   109,074   Technology and infrastructure 85,622   88,544   108,521   Sales and marketing 44,370   43,907   47,129   General and administrative 11,816   11,359   11,172   Other operating expense (income), net 767   ",
          "preceding_context_excerpt": "a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions) See accompanying notes to consolidated financial statements. 36 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF OPERATIONS (in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 34,
          "source_rows": 39,
          "source_text_excerpt": "    Year Ended December 31,   2023 2024 2025 CASH, CASH EQUIVALENTS, AND RESTRICTED CASH, BEGINNING OF PERIOD $ 54,253   $ 73,890   $ 82,312   OPERATING ACTIVITIES: Net income 30,425   59,248   77,670   Adjustments to reconcile net income to net cash from operating activities: Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other 48,663   52,795   65,756   Stock-based compensation 24,023   22,011   19,467   Non-operating expense ",
          "preceding_context_excerpt": "does not alter in any way our opinion on the consolidated financial statements, taken as a whole, and we are not, by communicating the critical audit matter below, providing a separate opinion on the critical audit matter or on the accounts or disclosures to which it relates. 34 Table of Contents /s/ Ernst & Young LLP We have served as the Company’s auditor since 1996.  Seattle, Washington February 5, 2026  35 Table of Contents AMAZON.COM, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (in millions)"
        }
      ]
    },
    {
      "key": "gs",
      "path": "backend/var/samples/html-new/gs-10k.htm",
      "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141",
      "source_url": "https://www.sec.gov/Archives/edgar/data/886982/000088698226000091/gs-20251231.htm",
      "source_kind": "html_filing",
      "split": "development",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 235,
          "source_rows": 43,
          "source_text_excerpt": "As of December $ in millions 2025 2024 Assets Cash and cash equivalents $ 164,259   $ 182,092   Collateralized agreements: Securities purchased under agreements to resell (includes  $ 126,007   and $ 179,793  at fair value) 126,007   180,062   Securities borrowed (includes  $ 51,581  and $ 46,902  at fair value) 208,208   194,645   Customer and other receivables (includes  $ 315  and $ 23  at fair value) 185,842   133,717   Trading assets (at fair value and includes  $ 158,641  and $ 148,417  pl",
          "preceding_context_excerpt": " and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings  Consolidated Statements of Comprehensive Income  The accompanying notes are an integral part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets "
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 232,
          "source_rows": 41,
          "source_text_excerpt": "Year Ended December in millions, except per share amounts 2025 2024 2023 Revenues     Investment banking $ 9,348   $ 7,738   $ 6,218   Investment management 11,749   10,596   9,532   Commissions and fees 4,042   4,086   3,789   Market making 17,993   18,390   18,238   Other principal transactions 1,592   4,646   2,126   Total non-interest revenues 44,724   45,456   39,903   Interest income 80,373   81,397   68,515   Interest expense 66,814   73,341   62,164   Net interest income 13,559   8,056  ",
          "preceding_context_excerpt": "assist in evaluating the reasonableness of management’s estimate by (a) developing an independent range of prices for a sample of certain level 3 hybrid financial instruments using independently developed assumptions, and (b) comparing the independent range of prices to management’s estimate. /s/   PricewaterhouseCoopers LLP New York, New York February 25, 2026 We have served as the Company’s auditor since 1922. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Earnings "
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 239,
          "source_rows": 63,
          "source_text_excerpt": "Year Ended December $ in millions 2025 2024 2023 Cash flows from operating activities     Net earnings $ 17,176   $ 14,276   $ 8,516   Adjustments to reconcile net earnings to net cash used for operating activities:     Depreciation and amortization 2,182   2,392   4,856   Deferred income taxes 204   ( 800 ) ( 1,360 ) Share-based compensation 3,445   2,663   2,085   Provision for credit losses ( 1,113 ) 1,348   1,028   Changes in operating assets and liabilities:     Customer and other receivabl",
          "preceding_context_excerpt": " part of these consolidated financial statements.   THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES   Consolidated Balance Sheets  The accompanying notes are an integral part of these consolidated financial statements.  THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Changes in Shareholders’ Equity  The accompanying notes are an integral part of these consolidated financial statements. THE GOLDMAN SACHS GROUP, INC. AND SUBSIDIARIES  Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "meta-2024",
      "path": "backend/var/samples/p1-unseen/meta-2024.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
      "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff",
      "bytes": 2369878,
      "frozen_at": "2026-09-30T08:10:23+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 24,
          "source_rows": 36,
          "source_text_excerpt": "December 31,   2024 2023 Assets     Current assets:     Cash and cash equivalents $ 43,889   $ 41,862   Marketable securities 33,926   23,541   Accounts receivable, net 16,994   16,169   Prepaid expenses and other current assets 5,236   3,793   Total current assets 100,045   85,365   Non-marketable equity securities 6,070   6,141   Property and equipment, net 121,346   96,587   Operating lease right-of-use assets 14,922   13,294   Goodwill 20,654   20,654   Other assets 13,017   7,582   Total as",
          "preceding_context_excerpt": "r financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 25,
          "source_rows": 21,
          "source_text_excerpt": "  Year Ended December 31,  2024 2023 2022 Revenue $ 164,501   $ 134,902   $ 116,609   Costs and expenses:     Cost of revenue 30,161   25,959   25,249   Research and development 43,873   38,483   35,338   Marketing and sales 11,347   12,301   15,262   General and administrative 9,740   11,408   11,816   Total costs and expenses 95,121   88,151   87,665   Income from operations 69,380   46,751   28,944   Interest and other income (expense), net 1,283   677   ( 125 ) Income before provision for in",
          "preceding_context_excerpt": "come inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/  Ernst & Young LLP   San Jose, California   January 29, 2025 85 Table of  Contents META PLATFORMS, INC.  CONSOLIDATED BALANCE SHEETS  (In millions, except number of shares and par value) See Accompanying Notes to Consolidated Financial Statements. 86 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF INCOME (In millions, except per share amounts)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 28,
          "source_rows": 48,
          "source_text_excerpt": "Year Ended December 31,   2024 2023 2022 Cash flows from operating activities Net income $ 62,360   $ 39,098   $ 23,200   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 15,498   11,178   8,686   Share-based compensation 16,690   14,027   11,992   Deferred income taxes ( 4,738 ) 131   ( 3,286 ) Impairment charges for facilities consolidation 383   2,432   2,218   Data center assets abandonment —   ( 224 ) 1,341   Other 87   635   64",
          "preceding_context_excerpt": ". CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME  (In millions) See Accompanying Notes to Consolidated Financial Statements. 88 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF STOCKHOLDERS' EQUITY  (In millions, except per share amounts) _______________________ (1) Our dividend program began in the  first  quarter of 2024. See Accompanying Notes to Consolidated Financial Statements. 89 Table of  Contents META PLATFORMS, INC. CONSOLIDATED STATEMENTS OF CASH FLOWS (In millions)"
        }
      ]
    },
    {
      "key": "wmt-2025",
      "path": "backend/var/samples/p1-unseen/wmt-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
      "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893",
      "bytes": 2335187,
      "frozen_at": "2026-09-30T08:10:26+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 51,
          "source_rows": 51,
          "source_text_excerpt": "As of January 31, (Amounts in millions) 2025 2024 ASSETS Current assets: Cash and cash equivalents $ 9,037   $ 9,867   Receivables, net 9,975   8,796   Inventories 56,435   54,892   Prepaid expenses and other 4,011   3,322   Total current assets 79,458   76,877   Property and equipment, net 119,993   110,810   Operating lease right-of-use assets 13,599   13,673   Finance lease right-of-use assets, net 6,112   5,855   Goodwill 28,792   28,113   Other long-term assets 12,869   17,071   Total asset",
          "preceding_context_excerpt": "ections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 49,
          "source_rows": 33,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions, except per share data) 2025 2024 2023 Revenues: Net sales $ 674,538   $ 642,637   $ 605,881   Membership and other income 6,447   5,488   5,408   Total revenues 680,985   648,125   611,289   Costs and expenses: Cost of sales 511,753   490,142   463,721   Operating, selling, general and administrative expenses 139,884   130,971   127,140   Operating income 29,348   27,012   20,428   Interest: Debt 2,249   2,259   1,787   Finance lease 479   424",
          "preceding_context_excerpt": "n the financial statements.  Because of its inherent limitations, internal control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 53,
          "source_rows": 53,
          "source_text_excerpt": "Fiscal Years Ended January 31, (Amounts in millions) 2025 2024 2023 Cash flows from operating activities: Consolidated net income $ 20,157   $ 16,270   $ 11,292   Adjustments to reconcile consolidated net income to net cash provided by operating activities: Depreciation and amortization 12,973   11,853   10,945   Investment (gains) and losses, net 878   3,193   1,683   Deferred income taxes ( 635 ) ( 175 ) 449   Other operating activities 2,889   2,642   1,919   Changes in certain assets and lia",
          "preceding_context_excerpt": "gree of compliance with the policies or procedures may deteriorate. /s/ Ernst & Young LLP  Rogers, Arkansas March 14, 2025 52 Walmart Inc. Consolidated Statements of Income See accompanying notes.  53 Walmart Inc. Consolidated Statements of Comprehensive Income  See accompanying notes.  54 Walmart Inc. Consolidated Balance Sheets  See accompanying notes.  55 Walmart Inc. Consolidated Statements of Shareholders' Equity  See accompanying notes. 56 Walmart Inc. Consolidated Statements of Cash Flows"
        }
      ]
    },
    {
      "key": "cost-2025",
      "path": "backend/var/samples/p1-unseen/cost-2025.htm",
      "source_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "download_url": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
      "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00",
      "bytes": 1439071,
      "frozen_at": "2026-09-30T08:10:29+00:00",
      "split": "holdout",
      "production_parser_consumed": false,
      "expected_statements": [
        "balance_sheet",
        "income_statement",
        "cash_flow"
      ],
      "source_kind": "html_filing",
      "expected_tables": [
        {
          "statement_kind": "balance_sheet",
          "ordinal": 28,
          "source_rows": 40,
          "source_text_excerpt": "August 31, 2025 September 1, 2024 ASSETS CURRENT ASSETS Cash and cash equivalents $ 14,161   $ 9,906   Short-term investments 1,123   1,238   Receivables, net 3,203   2,721   Merchandise inventories 18,116   18,647   Other current assets 1,777   1,734   Total current assets 38,380   34,246   OTHER ASSETS Property and equipment, net 31,909   29,032   Operating lease right-of-use assets 2,725   2,617   Other long-term assets 4,085   3,936   TOTAL ASSETS $ 77,099   $ 69,831   LIABILITIES AND EQUITY",
          "preceding_context_excerpt": "ATED STATEMENTS OF INCOME (amounts in millions, except per share data) The accompanying notes are an integral part of these consolidated financial statements. 37 Table of Contents COSTCO WHOLESALE CORPORATION  CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 38 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data)"
        },
        {
          "statement_kind": "income_statement",
          "ordinal": 26,
          "source_rows": 25,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 REVENUE Net sales $ 269,912   $ 249,625   $ 237,710   Membership fees 5,323   4,828   4,580   Total revenue 275,235   254,453   242,290   OPERATING EXPENSES Merchandise costs 239,886   222,358   212,586   Selling, general and administrative 24,966   22,810   21,590   Operating income 10,383   9,285   8,114   OTHER INCOME (EXPENSE) Interest expense ( 154 ) ( 169 ) ( 160 ) Interest income and other, ne",
          "preceding_context_excerpt": "l control over financial reporting may not prevent or detect misstatements. Also, projections of any evaluation of effectiveness to future periods are subject to the risk that controls may become inadequate because of changes in conditions, or that the degree of compliance with the policies or procedures may deteriorate. /s/ KPMG LLP Seattle, Washington October 7, 2025 36 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF INCOME (amounts in millions, except per share data)"
        },
        {
          "statement_kind": "cash_flow",
          "ordinal": 30,
          "source_rows": 43,
          "source_text_excerpt": "52 Weeks Ended 52 Weeks Ended 53 Weeks Ended August 31, 2025 September 1, 2024 September 3, 2023 CASH FLOWS FROM OPERATING ACTIVITIES Net income $ 8,099   $ 7,367   $ 6,292   Adjustments to reconcile net income to net cash provided by operating activities: Depreciation and amortization 2,426   2,237   2,077   Non-cash lease expense 303   315   412   Stock-based compensation 860   818   774   Impairment of assets and other non-cash operating activities, net ( 117 ) ( 9 ) 495   Changes in operatin",
          "preceding_context_excerpt": "TCO WHOLESALE CORPORATION CONSOLIDATED BALANCE SHEETS (amounts in millions, except par value and share data) The accompanying notes are an integral part of these consolidated financial statements. 39 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF EQUITY (amounts in millions) The accompanying notes are an integral part of these consolidated financial statements. 40 Table of Contents COSTCO WHOLESALE CORPORATION CONSOLIDATED STATEMENTS OF CASH FLOWS (amounts in millions)"
        }
      ]
    },
    {
      "key": "000001",
      "path": "backend/var/samples/a-share/000001-annual.pdf",
      "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/000001-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/000001-text.pdf",
          "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/000001-scan.pdf",
          "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e",
          "source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF",
          "source_page": 122,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "600519",
      "path": "backend/var/samples/a-share/600519-annual.pdf",
      "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/600519-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/600519-text.pdf",
          "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/600519-scan.pdf",
          "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39",
          "source_sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
          "source_page": 58,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    },
    {
      "key": "601318",
      "path": "backend/var/samples/a-share/601318-annual.pdf",
      "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
      "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
      "source_kind": "native_pdf",
      "split": "development",
      "cell_gold": "backend/tests/fixtures/p2/601318-annual-financials.json",
      "variants": [
        {
          "path": "backend/var/p1-review/601318-text.pdf",
          "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "text",
          "transformation": "原页提取",
          "expected_contains": [
            "资产",
            "负债"
          ]
        },
        {
          "path": "backend/var/p1-review/601318-scan.pdf",
          "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca",
          "source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
          "source_url": "https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF",
          "source_page": 155,
          "mode": "scan",
          "transformation": "原页 144dpi 栅格化，无文本层",
          "expected_contains": [
            "资产",
            "负债"
          ]
        }
      ]
    }
  ]
}
```

<a id="run-043"></a>

## 空白不计语义表头层级，目录否决与超时边界继续生效

- 开始时间（UTC）：`2026-09-30T08:57:21+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_timeout.py tests/test_ingest_header.py tests/test_ingest_quality.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `85836cbe07f5e2a60a6e2077cd340347009a376de21c913536a65b1088fc794b`。

```text
....................................................................     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
68 passed, 1 warning in 1.83s
```

<a id="run-044"></a>

## 同源 core：严格主表位置与固定表头分母复验

- 开始时间（UTC）：`2026-09-30T08:57:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`2`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `54a295f30b40c8b58209c415e40c287447bc7cb7db609492ae54363ba7688ab0`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [37, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [47, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 332, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [195, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"manifest_sha256": "e3f763a50524bec05c4dd1f8edfec2c2bc8188a16f3729356fb82631455e6833", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": [], "status": "awaiting_human_review"}
```

<a id="run-045"></a>

## 最终候选 C-v1：完整质量门（锁、静态、单元、真库、覆盖率）

- 开始时间（UTC）：`2026-09-30T09:15:43+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `67e223b7fe72cbc14ac9817ec6faebea594a2db08e06e75e9c820cecae0ac038`。

```text
Resolved 104 packages in 10ms
E501 Line too long (106 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py:228:81
    |
226 |         "holdout_policy": "封存后不据 holdout 失败调参或换样本；失败保留，本轮不追认旧缓存为未见",
227 |         "header_denominators": {
228 |             "classified": "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path",
    |                                                                                                     ^^^^^^
229 |             "other_multi_numeric": "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path",
230 |         },
    |

E501 Line too long (117 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py:229:75
    |
227 |         "header_denominators": {
228 |             "classified": "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path",
229 |             "other_multi_numeric": "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path",
    |                                                                                                      ^^^^^^^^^^^^^^^^
230 |         },
231 |         "pdf_quality_gold": "backend/tests/fixtures/p1/pdf-review-candidates-v1.json",
    |

E501 Line too long (162 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_performance_baseline.py:148:66
    |
146 | …)
147 | …
148 | … ，内存含进程与原生库；不含 HTTP、PG 写入或供应商；HTML 无物理页，per_page=null；分位数线性插值",
    |                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
149 | …
150 | …ages/rapidocr/models"
    |

E501 Line too long (286 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py:179:97
    |
177 | …
178 | …
179 | …h2><p>未经人工确认。核对原页与抽取矩阵，特别是词、数字、行列边界。</p>{images}<details open><summary>抽取矩阵 {table.n_rows}×{table.n_cols}</summary><table>{rows}</table></details></article>'
    |       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
180 | …
181 | …
    |

E501 Line too long (521 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py:190:97
    |
188 | …
189 | …
190 | …t-family:system-ui;max-width:1500px;margin:auto;padding:24px}article{border-top:2px solid #555;margin-top:30px;padding-top:20px}img{max-width:100%;max-height:800px}td{border:1px solid #bbb;padding:4px;white-space:pre-wrap}table{border-collapse:collapse;font-size:13px}details{overflow:auto}</style><h1>P1 PDF 逐表人工核对包</h1><p>这 40 张表是候选，标签可更改；确认后才可计为人工真值。扫描输入是原报告页栅格化的受控样本。</p>'
    |       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^…^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
191 | …
192 | …
    |

Found 5 errors.

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
```

<a id="run-046"></a>

## 最终候选 C-v2：完整质量门（正确项目目录与100列配置）

- 开始时间（UTC）：`2026-09-30T09:17:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `a78080e12a5c278ec3f8edae9c369366306d791b6e1ce0b84e4d647ccc48a27d`。

```text
Resolved 104 packages in 1ms
All checks passed!
unformatted: File would be reformatted
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_freeze_core.py:234:53
    |
233 |             "classified": (
    -                 "结构化主路径 statement_kind != other 的每表；"
    -                 "至少一个数据数值列有 header_path"
234 +                 "结构化主路径 statement_kind != other 的每表；至少一个数据数值列有 header_path"
235 |             ),
236 |             "other_multi_numeric": (
    -                 "结构化主路径 other，至少两列各含 >=2 个可解析数值；"
    -                 "至少一个数值列有 header_path"
237 +                 "结构化主路径 other，至少两列各含 >=2 个可解析数值；至少一个数值列有 header_path"
238 |             ),
    |

unformatted: File would be reformatted
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_prepare_review.py:180:14
    |
179 |             f'<article id="{case}"><h2>{case} · 候选 {label} · '
    -             f'{path.name} 原页 {table.pages}</h2>'
    -             '<p>未经人工确认。核对原页与抽取矩阵，特别是词、数字、行列边界。</p>'
    -             f'{images}<details open><summary>抽取矩阵 {table.n_rows}×{table.n_cols}'
    -             f'</summary><table>{rows}</table></details></article>'
180 +             f"{path.name} 原页 {table.pages}</h2>"
181 +             "<p>未经人工确认。核对原页与抽取矩阵，特别是词、数字、行列边界。</p>"
182 +             f"{images}<details open><summary>抽取矩阵 {table.n_rows}×{table.n_cols}"
183 +             f"</summary><table>{rows}</table></details></article>"
184 |         )
--------------------------------------------------------------------------------
195 |         '<!doctype html><meta charset="utf-8"><title>P1 PDF 人审候选</title><style>'
    -         'body{font-family:system-ui;max-width:1500px;margin:auto;padding:24px}'
    -         'article{border-top:2px solid #555;margin-top:30px;padding-top:20px}'
    -         'img{max-width:100%;max-height:800px}'
    -         'td{border:1px solid #bbb;padding:4px;white-space:pre-wrap}'
    -         'table{border-collapse:collapse;font-size:13px}details{overflow:auto}</style>'
    -         '<h1>P1 PDF 逐表人工核对包</h1>'
    -         '<p>这 40 张表是候选，标签可更改；确认后才可计为人工真值。'
    -         '扫描输入是原报告页栅格化的受控样本。</p>'
196 +         "body{font-family:system-ui;max-width:1500px;margin:auto;padding:24px}"
197 +         "article{border-top:2px solid #555;margin-top:30px;padding-top:20px}"
198 +         "img{max-width:100%;max-height:800px}"
199 +         "td{border:1px solid #bbb;padding:4px;white-space:pre-wrap}"
200 +         "table{border-collapse:collapse;font-size:13px}details{overflow:auto}</style>"
201 +         "<h1>P1 PDF 逐表人工核对包</h1>"
202 +         "<p>这 40 张表是候选，标签可更改；确认后才可计为人工真值。"
203 +         "扫描输入是原报告页栅格化的受控样本。</p>"
204 |     )
    |

2 files would be reformatted, 220 files already formatted

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
```

<a id="run-047"></a>

## 最终候选 C-v3：完整质量门（锁、静态、单元、真库、覆盖率）

- 开始时间（UTC）：`2026-09-30T09:18:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `8473d61c866e5543c16ca131b79dc05e03b7758e0eebf0a3964604c950e56960`。

```text
Resolved 104 packages in 1ms
All checks passed!
222 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 159 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 40%]
........................................................................ [ 48%]
........................................................................ [ 56%]
........................................................................ [ 64%]
........................................................................ [ 72%]
........................................................................ [ 80%]
........................................................................ [ 88%]
........................................................................ [ 96%]
.............................                                            [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          100     51     32      1    44%   57-65, 70, 75-79, 89-135, 152-219
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-332, 335-343, 346-414
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              126     22     44      7    82%   47-53, 100, 175, 178-200, 231, 244, 253, 259, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6332    904   1980    214    83%
893 passed, 76 deselected, 1 warning in 118.23s (0:01:58)
........................................................................ [ 94%]
....                                                                     [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          100     15     32      5    77%   75-79, 103->104, 103->exit, 129-133, 154->156, 155, 167-168, 179-180
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     29     56     18    83%   42, 69, 125, 136, 140, 172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6332    464   1980    236    91%
76 passed, 893 deselected, 1 warning in 167.67s (0:02:47)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          100     15     32      5    77%   75-79, 103->104, 103->exit, 129-133, 154->156, 155, 167-168, 179-180
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     29     56     18    83%   42, 69, 125, 136, 140, 172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6332    464   1980    236    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过
```

<a id="run-048"></a>

## 最终候选 C-v3：真实 HTTP 九份上传、终止进程恢复、SSE、OCR与真实供应商向量落库

- 开始时间（UTC）：`2026-09-30T09:24:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py --with-provider`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `5bc85ea39c1331dff1f26aa00402b6c6c7ffd779aebc643badc906e2d4957940`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "048eca6e-f9d1-46c5-ac31-841617cc4e9f", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "096d9ed107f95873f5ccefe8eb8ed6d7", "embed_requested": false}, "recovered": {"job_id": "048eca6e-f9d1-46c5-ac31-841617cc4e9f", "doc_id": "2bae764d-ae5e-458e-875e-2b41b0c7a2c6", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "096d9ed107f95873f5ccefe8eb8ed6d7", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"path": "backend\\var\\samples\\html\\aapl-10k.htm", "kind": "html", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "job": {"job_id": "f3d1ca8c-7507-41c9-b7c2-82324ce27a50", "doc_id": "5fec5f4e-a997-49a6-bd68-d274a9954f85", "file_hash": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "filename": "aapl-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 664, "processed": 664}, "embed": {"state": "skipped", "total": 664, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 62, "processed": 62}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "7f257f244033fd0ebd89b0485833b7ef", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\msft-10k.htm", "kind": "html", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "job": {"job_id": "c9b736df-57c0-4504-ab0c-d25c23f7855d", "doc_id": "4734b361-e283-4a2e-abc8-4fa6f2511e4f", "file_hash": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "filename": "msft-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1046, "processed": 1046}, "embed": {"state": "skipped", "total": 1046, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 83, "processed": 83}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "294225eed9f8cdccad041e9f0cd758a9", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\jpm-10k.htm", "kind": "html", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "job": {"job_id": "03c71f23-0e57-47ec-b60f-4602b12484bc", "doc_id": "a24af53b-80f5-4681-a923-2deec6a31201", "file_hash": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "filename": "jpm-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 5268, "processed": 5268}, "embed": {"state": "skipped", "total": 5268, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 679, "processed": 679}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "c37fbcc966525f66f78ef0e10872ff22", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-text.pdf", "kind": "text", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "job": {"job_id": "8b5b39b2-4cb1-4cda-a77e-653b2bcfae23", "doc_id": "2bae764d-ae5e-458e-875e-2b41b0c7a2c6", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "309df59a9ea683bfe962a88259933792", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-scan.pdf", "kind": "scan", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "job": {"job_id": "195f3379-9109-436d-b518-0c6993d2bd19", "doc_id": "88b45591-1ac4-4d7e-be83-1e885c619901", "file_hash": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "filename": "000001-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "095a0a677f6a0cd7a77f469e8ea66b65", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-text.pdf", "kind": "text", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "job": {"job_id": "aa3b7308-7f23-4416-b5e7-290c17e24338", "doc_id": "2c37b874-e9ec-4923-820a-ffed1482594a", "file_hash": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "filename": "600519-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 3, "processed": 3}, "embed": {"state": "skipped", "total": 3, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "8a3faa81f3e4773ca5ffa4d91d6788d2", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-scan.pdf", "kind": "scan", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "job": {"job_id": "2c4639d9-f65b-4667-8962-d25bac0b6478", "doc_id": "ebc6ae29-dc75-4952-9c2a-58cd495fdf6a", "file_hash": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "filename": "600519-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 2, "processed": 2}, "embed": {"state": "skipped", "total": 2, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "ba435b3b3355d614e758696cd2f3c33f", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-text.pdf", "kind": "text", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "job": {"job_id": "5329ea54-ebef-474a-9d27-1c11567a6d28", "doc_id": "a1b028ff-1c5c-4083-8581-59d693c75e84", "file_hash": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "filename": "601318-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 28, "processed": 28}, "embed": {"state": "skipped", "total": 28, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "4bfeb0d0e396e56d08a7a6651974d419", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-scan.pdf", "kind": "scan", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "job": {"job_id": "cdc87fc7-2f55-4ea8-bee6-7fbf4f2f0816", "doc_id": "9ff4b525-b287-48b2-a4e2-676a67f66457", "file_hash": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "filename": "601318-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "3d95e36eede94f8f5b2c99215bdc4bde", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"real_embedding_provider": "PASS", "vectors": 6, "job": {"job_id": "d54b7367-16b8-4ed7-bf59-11accd3bff15", "doc_id": "9767b8a6-969b-4937-b5f1-7d8c9005eaaf", "file_hash": "a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823", "filename": "jpm-real-slice.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 6, "processed": 6}, "embed": {"state": "completed", "total": 6, "processed": 6}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 7, "trace_id": "a5639f35c310cb73be7333ed76cea2c7", "embed_requested": true}}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_5144851e52504278bdc16a70259ba230", "completed_uploads": 9}
```

<a id="run-049"></a>

## F-P1-08：真实 PG 复现 SSE 断连取消会话清理（修复前）

- 开始时间（UTC）：`2026-09-30T09:31:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_ingest_jobs_integration.py -m integration -k sse_disconnect`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `c2bb076d0e3d47eeb39c16e6dfea447de5966cd039f1c8d6dfbc3901b40bad86`。

```text
F                                                                        [100%]
================================== FAILURES ===================================
___________ test_sse_disconnect_during_read_keeps_database_cleanup ____________

factory = async_sessionmaker(class_='AsyncSession', bind=<sqlalchemy.ext.asyncio.engine.AsyncEngine object at 0x0000024FA261C6C0>, autoflush=False, expire_on_commit=False)
caplog = <_pytest.logging.LogCaptureFixture object at 0x0000024FA260CC10>

    async def test_sse_disconnect_during_read_keeps_database_cleanup(factory, caplog):
        job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
        client, _ = embedding_client()
        completed = False
        with CancelScope() as disconnect:

            class DisconnectSession(AsyncSession):
                async def get(self, *args, **kwargs):
                    result = await super().get(*args, **kwargs)
                    disconnect.cancel()
                    return result

            canceling = async_sessionmaker(
                factory.kw["bind"], class_=DisconnectSession, expire_on_commit=False, autoflush=False
            )
            runtime = IngestRuntime(canceling, IngestSection(), client)
            events, state = await _event_batch(runtime, job.job_id, 0)
            completed = state.job_id == job.job_id and [event.event_id for event in events] == [1]
        try:
>           assert completed, "disconnect must allow the read transaction to close before cancellation"
E           AssertionError: disconnect must allow the read transaction to close before cancellation
E           assert False

tests\test_ingest_jobs_integration.py:263: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_ingest_jobs_integration.py::test_sse_disconnect_during_read_keeps_database_cleanup
1 failed, 6 deselected, 1 warning in 1.77s
```

<a id="run-050"></a>

## F-P1-08：SSE 只读事务清理屏蔽断连取消（真实 PG 回归）

- 开始时间（UTC）：`2026-09-30T09:32:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_ingest_jobs_integration.py -m integration -k sse_disconnect`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `ad2c758e722b9d40b76c14696f9670563cb26a403dc8e79175af0daf814c0e35`。

```text
.                                                                        [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 passed, 6 deselected, 1 warning in 1.33s
```

<a id="run-051"></a>

## C-v4：声明 AnyIO 直接依赖，更新锁且不升级包

- 开始时间（UTC）：`2026-09-30T09:32:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe' lock --offline`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `a9735be98dca1f0d64935652fb6a6693ca850fded6e2724a3a1cd496d4a2cddc`。

```text
Resolved 104 packages in 136ms
```

<a id="run-052"></a>

## 最终候选 C-v4：完整质量门（锁、静态、单元、真库、覆盖率）

- 开始时间（UTC）：`2026-09-30T09:34:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `e5c0403c38f3401062baf5d93ca20c44fd5a2c83aa6de1578e65d48b8850ee0e`。

```text
Resolved 104 packages in 1ms
All checks passed!
223 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
app\api\routers\documents.py:57: error: Incompatible return value type (got "tuple[list[IngestEvent], IngestJob | None]", expected "tuple[list[IngestEvent], IngestJob]")  [return-value]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 1 error in 1 file (checked 159 source files)

任务 typecheck 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
```

<a id="run-053"></a>

## C-v4.b：冻结核心集与候选 PDF 标签复验（无人工确认返回2）

- 开始时间（UTC）：`2026-09-30T09:35:13+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`2`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `49876f9b07741a7fcecbfe5f0ab69e1423a0d55cb2934da051e827a297f24def`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [37, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [47, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 332, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [195, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"candidate_sha256": "6de992413b24b05c8dddad8746f19946dda859d84abb6e1a5e79734b6afc1a54", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "split_metrics": {"development": {"statements": [21, 21], "classified_header": [73, 75], "other_multi_header": [674, 680]}, "holdout": {"statements": [9, 9], "classified_header": [15, 15], "other_multi_header": [137, 140]}}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": [], "status": "awaiting_human_review"}
```

<a id="run-054"></a>

## 最终候选 C-v4.b：隔离迁移往返、OCR 来源 CHECK 与回滚

- 开始时间（UTC）：`2026-09-30T09:40:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_migration_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `2c8aa8175f5184ae05272378477108dea749564656a4df01442a390b16694811`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 20260930_1600_p1_ingest_events -> eaf5d156c274, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
P1 migration roundtrip: PASS；升级/降级/再升级与 OCR CHECK 通过。
ROLLBACK: PASS；临时 schema 不存在，未降级开发库。
```

<a id="run-055"></a>

## 最终候选 C-v4.b：真实数据库与 ORM 迁移一致性

- 开始时间（UTC）：`2026-09-30T09:40:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m alembic check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `f53f6df9f18f5f13c72948cce8e94ee70bb40b3a5025fb39517ba54e42e38052`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
No new upgrade operations detected.
```

<a id="run-056"></a>

## 最终候选 C-v4.b：完整质量门（锁、静态、单元、真库、覆盖率）

- 开始时间（UTC）：`2026-09-30T09:35:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `8b1d77ffed592715a15624bd63fae6c3567547aad7b5a7c108fa91087aed4cf2`。

```text
Resolved 104 packages in 1ms
All checks passed!
223 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 159 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 40%]
........................................................................ [ 48%]
........................................................................ [ 56%]
........................................................................ [ 64%]
........................................................................ [ 72%]
........................................................................ [ 80%]
........................................................................ [ 88%]
........................................................................ [ 96%]
.............................                                            [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-332, 335-343, 346-414
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              126     22     44      7    82%   47-53, 100, 175, 178-200, 231, 244, 253, 259, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6339    909   1982    214    83%
893 passed, 77 deselected, 1 warning in 150.06s (0:02:30)
........................................................................ [ 93%]
.....                                                                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     29     56     18    83%   42, 69, 125, 136, 140, 172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6339    465   1982    237    91%
77 passed, 893 deselected, 1 warning in 163.32s (0:02:43)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  134      2     66      2    98%   72, 137
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     29     56     18    83%   42, 69, 125, 136, 140, 172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6339    465   1982    237    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过
```

<a id="run-057"></a>

## 最终候选 C-v4.b：三份完整 PDF 全源格、全部 chunk、重复摄取及事实回归（事务回滚）

- 开始时间（UTC）：`2026-09-30T09:41:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_a_share_pdf_e2e.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `f4e436b0005cdaa59d95c8a739f40bb1baf3d97a409527aa33802a13d8de0d2a`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_a_share_pdf_e2e.py", line 656, in <module>
    raise SystemExit(asyncio.run(main()))
                     ^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\runners.py", line 190, in run
    return runner.run(main)
           ^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\runners.py", line 118, in run
    return self._loop.run_until_complete(task)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\base_events.py", line 654, in run_until_complete
    return future.result()
           ^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_a_share_pdf_e2e.py", line 541, in main
    samples, candidate_by_source = _load_samples()
                                   ^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_a_share_pdf_e2e.py", line 170, in _load_samples
    raise AssertionError(
AssertionError: 000001 deposits 2023-12-31 (37, 3): expected one parser candidate, found 0
```

<a id="run-058"></a>

## F-P1-09：完整平安银行 PDF 固定源格回归失败诊断（原分母不变）

- 开始时间（UTC）：`2026-09-30T09:45:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_pdf_regression_probe.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `1f8941450547d8f19615863367eb70526147d91377a0a7262441393cea02bcc9`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_pdf_regression_probe.py", line 51, in <module>
    main()
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_pdf_regression_probe.py", line 41, in main
    "gaps": [repr(g) for g in gaps if g.source_table_ordinal == table.ordinal],
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_pdf_regression_probe.py", line 41, in <listcomp>
    "gaps": [repr(g) for g in gaps if g.source_table_ordinal == table.ordinal],
                                      ^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'ExtractionGap' object has no attribute 'source_table_ordinal'
```

<a id="run-059"></a>

## 最终候选 C-v4.b：真实 HTTP 九份上传、进程恢复、全部 SSE 后缀、断连清理、OCR 与供应商

- 开始时间（UTC）：`2026-09-30T09:41:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py --with-provider`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `df75d923e80a4e95f79f78a70acce164382bdaaed4bcc69b2d3ab2eb7343a361`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "26c2ebac-0380-4c9b-aa0e-508952d79eda", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "c8650463855f12874e72c62ec0c09829", "embed_requested": false}, "recovered": {"job_id": "26c2ebac-0380-4c9b-aa0e-508952d79eda", "doc_id": "41de1973-cb4c-4a5c-beda-9256e02a8e66", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "c8650463855f12874e72c62ec0c09829", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"path": "backend\\var\\samples\\html\\aapl-10k.htm", "kind": "html", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "job": {"job_id": "31dfe135-877c-4a31-825a-0ee1301c528d", "doc_id": "8c0f0583-c3c1-4def-a683-2631e65a0433", "file_hash": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "filename": "aapl-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 664, "processed": 664}, "embed": {"state": "skipped", "total": 664, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 62, "processed": 62}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "393c47ffbdab924121e33999dc5fbc30", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\msft-10k.htm", "kind": "html", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "job": {"job_id": "115b2f1c-c3e7-4aa9-bba3-f09bc71009b3", "doc_id": "3840dcaa-90bb-4e6e-af15-c47667b333c0", "file_hash": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "filename": "msft-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1046, "processed": 1046}, "embed": {"state": "skipped", "total": 1046, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 83, "processed": 83}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "ca7f1564fc2cdda10529e52f3b6d5d8d", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\jpm-10k.htm", "kind": "html", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "job": {"job_id": "e49cf553-ee04-48aa-816d-dd2732e74645", "doc_id": "11b7aae6-c787-4394-aa5b-326a78aba3ea", "file_hash": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "filename": "jpm-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 5268, "processed": 5268}, "embed": {"state": "skipped", "total": 5268, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 679, "processed": 679}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "c81a38a181322135b5c92331e5ccc1f1", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-text.pdf", "kind": "text", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "job": {"job_id": "758b5236-a963-4602-8247-4582aa466178", "doc_id": "41de1973-cb4c-4a5c-beda-9256e02a8e66", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "b0e79b0ada9ef0eb09848ca005feed5f", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-scan.pdf", "kind": "scan", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "job": {"job_id": "94f82cdb-8f31-4772-8562-67fbb938f077", "doc_id": "70c1e063-c4fa-4331-a0e4-f5336075869f", "file_hash": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "filename": "000001-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "4a785bc3ad0759b685df54ec0db272ef", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-text.pdf", "kind": "text", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "job": {"job_id": "acf83854-25f9-44f4-9d10-016e3d3057a5", "doc_id": "b32cf3a6-ea60-45a1-9dc1-871783ed971b", "file_hash": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "filename": "600519-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 3, "processed": 3}, "embed": {"state": "skipped", "total": 3, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "dbf357ecac5a3664553fe3750fa4ce45", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-scan.pdf", "kind": "scan", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "job": {"job_id": "306b7406-3b54-4d2d-a47a-824ccb1aa0d6", "doc_id": "c574e5cc-bdd8-4ded-9a8c-da43c199b124", "file_hash": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "filename": "600519-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 2, "processed": 2}, "embed": {"state": "skipped", "total": 2, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "ac997281a4cb3bd1d75266bff77473bc", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-text.pdf", "kind": "text", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "job": {"job_id": "53ced8da-c54a-4f2b-86f6-4509d78496a5", "doc_id": "66b1e7dc-090a-491f-bbe4-017871a667ed", "file_hash": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "filename": "601318-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 28, "processed": 28}, "embed": {"state": "skipped", "total": 28, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "82e95e70353a30f8b61ca0ccf9cc8567", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-scan.pdf", "kind": "scan", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "job": {"job_id": "82979a0d-3f94-4801-83eb-a628006c1f63", "doc_id": "5d3e2a36-d903-4d62-8fb3-7c4589088db0", "file_hash": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "filename": "601318-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "98c6f4b1effe2831b18e1a0b51eef3ab", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"real_embedding_provider": "PASS", "vectors": 6, "job": {"job_id": "82195c45-0ea6-4028-8449-f4667919afe4", "doc_id": "a7a32cdf-c439-4922-9897-262209d0b0d7", "file_hash": "a17331f21cf6867f9703d56dfb361e2625fae0eaed3536d978216c67821d7823", "filename": "jpm-real-slice.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 6, "processed": 6}, "embed": {"state": "completed", "total": 6, "processed": 6}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 7, "trace_id": "933b6a629ee178e1542652eb4a46aa23", "embed_requested": true}}
{"sse_disconnect_database_cleanup": "PASS"}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_d4ccdef568dc4c3bac01aa90c451d1e2", "completed_uploads": 9}
```

<a id="run-060"></a>

## F-P1-09：PDF 原始表头边界回归（修复前）

- 开始时间（UTC）：`2026-09-30T09:47:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py -k native_pdf_spacer`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `b8c1973c8e2ea7a419583edefc9a6f73c3a8d6b24dd7a4d7a159b8023ea0471e`。

```text
F                                                                        [100%]
================================== FAILURES ===================================
_ test_real_native_pdf_spacer_preserves_header_boundary_and_continuation_source_rows _

    def test_real_native_pdf_spacer_preserves_header_boundary_and_continuation_source_rows():
        from app.ingest.header import detect_header_rows

        fixture = json.loads(
            (Path(__file__).parent / "fixtures/p2/000001-annual-financials.json").read_text(
                encoding="utf-8"
            )
        )[0]
        table = TableData(
            grid=fixture["grid"], extractor=Extractor.PDF_LINES,
            statement_kind=StatementKind.BALANCE_SHEET,
        )
        # 原生 PDF 的空行是表格 provider 给出的行边界；续表据此裁剪重复表头。
        # MSFT DOM 的内部空白规则不能改变此处原始格 (37, 3) 的寻址。
>       assert detect_header_rows(table) == 1
E       AssertionError: assert 4 == 1
E        +  where 4 = <function detect_header_rows at 0x0000026BFCBB8B80>(TableData(grid=[['', '附注四 2024年', '12月31日 2023年', '12月31日'], ['', '', '', ''], ['资产', '', '', ''], ['', '', '', ''], [...', cell_unit_refs={}, cell_context_refs={}, cell_periods={}, cell_currencies={}, cell_concepts={}, source_fragments=[]))

tests\test_p1_ingest_contracts.py:143: AssertionError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p1_ingest_contracts.py::test_real_native_pdf_spacer_preserves_header_boundary_and_continuation_source_rows
1 failed, 17 deselected, 1 warning in 0.24s
```

<a id="run-061"></a>

## F-P1-09：按实际 gap 字段回读完整 PDF 源格、表头和期间失败现场

- 开始时间（UTC）：`2026-09-30T09:48:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_pdf_regression_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `d0c646fbcf725ce51df96506165e3fef766bee098b3ea823cf54a58f6cec67ff`。

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"source_sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "ordinal": 264, "pages": [122, 123], "kind": "balance_sheet", "header_rows": 4, "header_path": {"0": ["资产"], "1": ["附注四 2024年"], "2": ["2024年12月31日"], "3": ["2023年12月31日"]}, "quality": {"is_rectangular": true, "numeric_ratio": 0.4735, "anchor_hits": ["合并资产负债表"], "is_low_quality": false, "padded": false, "needs_review": true, "rejection_reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 122, "word": "2024年12月31日", "bbox": [355.9200134277344, 136.11195373535156, 430.30902099609375, 149.67379760742188], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 122, "word": "2023年12月31日", "bbox": [453.7200012207031, 136.11195373535156, 528.1090087890625, 149.67379760742188], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 123, "word": "会计机构", "bbox": [419.5199890136719, 713.2999877929688, 459.4685363769531, 723.25], "cells": [[40, 2], [40, 3]]}]}, "grid_head": [["", "附注四 2024年", "12月31日 2023年", "12月31日"], ["", "", "", ""], ["资产", "", "", ""], ["", "", "", ""], ["现金及存放中央银行款项", "1", "268,973", "274,663"], ["存放同业款项", "2", "132,090", "93,597"], ["贵金属", "", "12,620", "9,680"], ["拆出资金", "3", "267,252", "220,707"], ["衍生金融资产", "4", "65,412", "40,521"], ["买入返售金融资产", "5", "32,719", "110,830"], ["发放贷款和垫款", "6", "3,294,053", "3,320,110"], ["金融投资：", "", "", ""]], "rows_around_failure": [["卖出回购金融资产款", "24", "131,181", "58,152"], ["吸收存款", "25", "3,592,313", "3,458,287"], ["应付职工薪酬", "26", "16,163", "17,189"], ["应交税费", "27", "14,172", "9,380"], ["已发行债务证券", "28", "695,200", "728,328"], ["租赁负债", "14", "5,410", "6,210"], ["预计负债", "29", "5,828", "13,498"], ["其他负债", "30", "22,624", "24,277"]], "candidates": ["FactCandidate(metric_code='property_plant_equipment', value=Decimal('8634'), source_table_ordinal=264, source_cell=(18, 2), label='固定资产', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='property_plant_equipment', value=Decimal('9814'), source_table_ordinal=264, source_cell=(18, 3), label='固定资产', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='intangible_assets', value=Decimal('6238'), source_table_ordinal=264, source_cell=(20, 2), label='无形资产', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='intangible_assets', value=Decimal('6622'), source_table_ordinal=264, source_cell=(20, 3), label='无形资产', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='goodwill', value=Decimal('7568'), source_table_ordinal=264, source_cell=(21, 2), label='商誉', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='goodwill', value=Decimal('7568'), source_table_ordinal=264, source_cell=(21, 3), label='商誉', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='deferred_tax_assets', value=Decimal('52329'), source_table_ordinal=264, source_cell=(22, 2), label='递延所得税资产', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='deferred_tax_assets', value=Decimal('45757'), source_table_ordinal=264, source_cell=(22, 3), label='递延所得税资产', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='other_assets', value=Decimal('18962'), source_table_ordinal=264, source_cell=(23, 2), label='其他资产', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='other_assets', value=Decimal('50231'), source_table_ordinal=264, source_cell=(23, 3), label='其他资产', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_assets', value=Decimal('5769270'), source_table_ordinal=264, source_cell=(25, 2), label='资产总计', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_assets', value=Decimal('5587116'), source_table_ordinal=264, source_cell=(25, 3), label='资产总计', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='deposits', value=Decimal('3592313'), source_table_ordinal=264, source_cell=(34, 2), label='吸收存款', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='deposits', value=Decimal('3458287'), source_table_ordinal=264, source_cell=(34, 3), label='吸收存款', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_liabilities', value=Decimal('5274428'), source_table_ordinal=264, source_cell=(42, 2), label='负债合计', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_liabilities', value=Decimal('5114788'), source_table_ordinal=264, source_cell=(42, 3), label='负债合计', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='additional_paid_in_capital', value=Decimal('80713'), source_table_ordinal=264, source_cell=(50, 2), label='资本公积', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='additional_paid_in_capital', value=Decimal('80761'), source_table_ordinal=264, source_cell=(50, 3), label='资本公积', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='accumulated_other_comprehensive', value=Decimal('2127'), source_table_ordinal=264, source_cell=(51, 2), label='其他综合收益', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='accumulated_other_comprehensive', value=Decimal('2264'), source_table_ordinal=264, source_cell=(51, 3), label='其他综合收益', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='retained_earnings', value=Decimal('243605'), source_table_ordinal=264, source_cell=(54, 2), label='未分配利润', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='retained_earnings', value=Decimal('221255'), source_table_ordinal=264, source_cell=(54, 3), label='未分配利润', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_equity', value=Decimal('494842'), source_table_ordinal=264, source_cell=(56, 2), label='股东权益合计', header_path=(), period_end=datetime.date(2024, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)", "FactCandidate(metric_code='total_equity', value=Decimal('472328'), source_table_ordinal=264, source_cell=(56, 3), label='股东权益合计', header_path=(), period_end=datetime.date(2023, 12, 31), period_start=None, period_type=<PeriodType.POINT_IN_TIME: 'point_in_time'>, scope=<Scope.CONSOLIDATED: 'consolidated'>, unit='百万', scale=1000000, currency='CNY', extractor=<ExtractorKind.RULE: 'rule'>, period_precision=<PeriodPrecision.EXACT: 'exact'>, unit_source=<UnitSource.TABLE: 'table'>, confidence=Decimal('0.9'), xbrl_agreement=<Agreement.NO_DATA: 'no_data'>, source_authority='statement', source_format='pdf_text', source_concept=None)"], "gaps": ["ExtractionGap(label='附注四 2024年12月31日 2023年12月31日', reason='行内没有可解析且能归属期间的数值', table_ordinal=264, row=0)", "ExtractionGap(label='现金及存放中央银行款项', reason='标签未匹配到指标', table_ordinal=264, row=4)", "ExtractionGap(label='存放同业款项', reason='标签未匹配到指标', table_ordinal=264, row=5)", "ExtractionGap(label='贵金属', reason='标签未匹配到指标', table_ordinal=264, row=6)", "ExtractionGap(label='拆出资金', reason='标签未匹配到指标', table_ordinal=264, row=7)", "ExtractionGap(label='衍生金融资产', reason='标签未匹配到指标', table_ordinal=264, row=8)", "ExtractionGap(label='买入返售金融资产', reason='标签未匹配到指标', table_ordinal=264, row=9)", "ExtractionGap(label='发放贷款和垫款', reason='标签未匹配到指标', table_ordinal=264, row=10)", "ExtractionGap(label='交易性金融资产', reason='标签未匹配到指标', table_ordinal=264, row=13)", "ExtractionGap(label='债权投资', reason='标签未匹配到指标', table_ordinal=264, row=14)", "ExtractionGap(label='其他债权投资', reason='标签未匹配到指标', table_ordinal=264, row=15)", "ExtractionGap(label='其他权益工具投资', reason='标签未匹配到指标', table_ordinal=264, row=16)", "ExtractionGap(label='投资性房地产', reason='标签未匹配到指标', table_ordinal=264, row=17)", "ExtractionGap(label='使用权资产', reason='标签未匹配到指标', table_ordinal=264, row=19)", "ExtractionGap(label='向中央银行借款', reason='标签未匹配到指标', table_ordinal=264, row=28)", "ExtractionGap(label='同业及其他金融机构存放款项', reason='标签未匹配到指标', table_ordinal=264, row=29)", "ExtractionGap(label='拆入资金', reason='标签未匹配到指标', table_ordinal=264, row=30)", "ExtractionGap(label='交易性金融负债', reason='标签未匹配到指标', table_ordinal=264, row=31)", "ExtractionGap(label='衍生金融负债', reason='标签未匹配到指标', table_ordinal=264, row=32)", "ExtractionGap(label='卖出回购金融资产款', reason='标签未匹配到指标', table_ordinal=264, row=33)", "ExtractionGap(label='应付职工薪酬', reason='标签未匹配到指标', table_ordinal=264, row=35)", "ExtractionGap(label='应交税费', reason='标签未匹配到指标', table_ordinal=264, row=36)", "ExtractionGap(label='已发行债务证券', reason='标签未匹配到指标', table_ordinal=264, row=37)", "ExtractionGap(label='租赁负债', reason='标签未匹配到指标', table_ordinal=264, row=38)", "ExtractionGap(label='预计负债', reason='标签未匹配到指标', table_ordinal=264, row=39)", "ExtractionGap(label='其他负债', reason='标签未匹配到指标', table_ordinal=264, row=40)", "ExtractionGap(label='股本', reason='标签未匹配到指标', table_ordinal=264, row=46)", "ExtractionGap(label='其他权益工具', reason='标签未匹配到指标', table_ordinal=264, row=47)", "ExtractionGap(label='其中：优先股', reason='标签未匹配到指标', table_ordinal=264, row=48)", "ExtractionGap(label='永续债', reason='标签未匹配到指标', table_ordinal=264, row=49)", "ExtractionGap(label='盈余公积', reason='标签未匹配到指标', table_ordinal=264, row=52)", "ExtractionGap(label='一般风险准备', reason='标签未匹配到指标', table_ordinal=264, row=53)", "ExtractionGap(label='负债及股东权益总计', reason='标签未匹配到指标', table_ordinal=264, row=58)", "ExtractionGap(label='副行长兼会计机构', reason='行内没有可解析且能归属期间的数值', table_ordinal=264, row=64)", "ExtractionGap(label='法定代表人 行长首席财务官负责人', reason='行内没有可解析且能归属期间的数值', table_ordinal=264, row=65)"]}
```

<a id="run-062"></a>

## F-P1-09：HTML 空白与原生 PDF 原行边界分开处理后回归

- 开始时间（UTC）：`2026-09-30T09:50:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_header.py tests/test_continuations.py`
- 退出码：`4`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `34558d41c4afa671e1ef4064853789c02fad75f87db73d90ce57bf84e3940455`。

```text
ERROR: file or directory not found: tests/test_continuations.py


============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 warning in 0.01s
```

<a id="run-063"></a>

## F-P1-09：定向表头与续表回归（按实际用例路径复跑）

- 开始时间（UTC）：`2026-09-30T09:50:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_header.py tests/test_ingest_continuations.py`
- 退出码：`4`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `b9971b2d53b1c90f74fd974e3508675222b19bce4c9f512dd8021139aee4bcce`。

```text
ERROR: file or directory not found: tests/test_ingest_continuations.py


============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 warning in 0.01s
```

<a id="run-064"></a>

## 最终候选 C-v5：冻结集定位、表头、候选 PDF 标签复验

- 开始时间（UTC）：`2026-09-30T09:51:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`2`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `06b609560623d434f1eda4c3a417067378c00eaa2f75a99bda04425911231e05`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [37, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [47, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 332, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [195, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"candidate_sha256": "c17a074b37087bd0819de1aff281d1a2ea713f0c3541f363bb156da738c6336e", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "split_metrics": {"development": {"statements": [21, 21], "classified_header": [73, 75], "other_multi_header": [674, 680]}, "holdout": {"statements": [9, 9], "classified_header": [15, 15], "other_multi_header": [137, 140]}}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": [], "status": "awaiting_human_review"}
```

<a id="run-065"></a>

## F-P1-09：真实 PDF 表头边界、MSFT 表头与目录守卫回归

- 开始时间（UTC）：`2026-09-30T09:51:37+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_header.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `17660f1260191e7f0101984e146abf86bf5eb0d8f70d50fdf22d04ca67c3199e`。

```text
........................................                                 [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
40 passed, 1 warning in 0.50s
```

<a id="run-066"></a>

## 最终候选 C-v5：三份完整 PDF 全源格、全部 chunk、幂等及事实回归（回滚）

- 开始时间（UTC）：`2026-09-30T09:50:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_a_share_pdf_e2e.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `feec2af0abc1902fa93ca47dad3ddf40274ed674262c00577a5b2ffa0349a30c`。

```text
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
PARSED 000001: sha256=77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 pages=296 tables=415 cells=53501 candidates=116 gaps=735 multi_page_tables=6 multi_page_rows=0 goldens=42/42
PARSED 600519: sha256=5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 pages=143 tables=367 cells=59202 candidates=165 gaps=527 multi_page_tables=6 multi_page_rows=0 goldens=70/70
PARSED 601318: sha256=6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 pages=346 tables=185 cells=46315 candidates=96 gaps=510 multi_page_tables=4 multi_page_rows=0 goldens=50/50
INDEPENDENT SOURCE CHECK: {'match': 162}; nonzero serialized deltas=2; max absolute delta=0.00003 CNY
BASELINE: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
METRICS SEEDED: 83
INGESTED 000001: created=True pages=296 tables=415 cells=53501 chunks=3427 写入 100 / 冲突拒收 0 / 同值重复 4 / 缺口 8 / 溯源失败 0 extraction_gaps=735
INGESTED 600519: created=True pages=143 tables=367 cells=59202 chunks=3424 写入 158 / 冲突拒收 4 / 同值重复 0 / 缺口 1 / 溯源失败 0 extraction_gaps=527
INGESTED 601318: created=True pages=346 tables=185 cells=46315 chunks=2840 写入 54 / 冲突拒收 2 / 同值重复 0 / 缺口 21 / 溯源失败 0 extraction_gaps=510
TABLE/CELL READBACK: tables=967, cells=159018/159018, numeric_cells=22503, matrix/source metadata mismatches=0
{"ticker": "000001", "chunks_resolved": [3427, 3427], "rows": 3024, "intros": 268, "texts": 135, "table_blocks_resolved": [423, 423], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"ticker": "600519", "chunks_resolved": [3424, 3424], "rows": 3031, "intros": 325, "texts": 68, "table_blocks_resolved": [377, 377], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"ticker": "601318", "chunks_resolved": [2840, 2840], "rows": 2419, "intros": 144, "texts": 277, "table_blocks_resolved": [190, 190], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
FACT READBACK: 160/160 unique golden identities; fixture_rows=162, duplicate_identity_groups=2
FACT PIPELINE TOTALS: {'tables': 967, 'cells': 159018, 'candidates': 377, 'facts_written': 312, 'conflicts': 6, 'duplicates': 4, 'committer_gaps': 30, 'unresolved': 0, 'extraction_gaps': 1772}
FACT_GAPS IN TRANSACTION: 1805
AFTER ROLLBACK: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
ROLLBACK BASELINE MATCH: True
P2 A-share PDF database e2e: PASS
```

<a id="run-067"></a>

## 最终候选 C-v5：锁定依赖下冻结同步 dev+OCR（离线）

- 开始时间（UTC）：`2026-09-30T09:55:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe' sync --frozen --extra dev --extra ocr --offline`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `996c3d4f11742c69e17e7d8163581bd56c2003bfd2c71d2e60df5d4713574217`。

```text
   Building fintrace-backend @ file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend
      Built fintrace-backend @ file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend
Prepared 1 package in 1.06s
Uninstalled 1 package in 6ms
Installed 1 package in 7ms
 ~ fintrace-backend==0.1.0 (from file:///C:/Users/wyh30/.zcode/workspace/default/fintrace/backend)
```

<a id="run-068"></a>

## 最终候选 C-v5：完整质量门（锁、静态、单元、强制真库、分支覆盖率）

- 开始时间（UTC）：`2026-09-30T09:55:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `d58bfa5994d801d1c9d3b2553a8f2b2db9f96cb188adc195a7ff8ed612e561fa`。

```text
Resolved 104 packages in 1ms
All checks passed!
224 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 159 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 40%]
........................................................................ [ 48%]
........................................................................ [ 56%]
........................................................................ [ 64%]
........................................................................ [ 72%]
........................................................................ [ 80%]
........................................................................ [ 88%]
........................................................................ [ 96%]
..............................                                           [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-332, 335-343, 346-414
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              126     22     44      7    82%   47-53, 100, 175, 178-200, 231, 244, 253, 259, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6340    908   1982    213    83%
894 passed, 77 deselected, 1 warning in 128.75s (0:02:08)
........................................................................ [ 93%]
.....                                                                    [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     28     56     18    83%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6340    463   1982    236    91%
77 passed, 894 deselected, 1 warning in 193.53s (0:03:13)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     28     56     18    83%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 270, 278, 282, 341-343, 381
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      47      1      8      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              126     17     44      5    86%   100, 178-200, 231, 244, 253, 286-293
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6340    463   1982    236    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过
```

<a id="run-069"></a>

## 最终候选 C-v5：真实 HTTP 九份上传、恢复、SSE、断连清理、OCR 与真实供应商

- 开始时间（UTC）：`2026-09-30T09:55:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py --with-provider`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `bbe8df552df22497945e3a7065524f9ea43d170372eeab6b2ab069d01170c481`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "e53106a3-11ad-4a08-8531-0a869548226a", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "bf4bd995e2891edf2837a7c5453e93c5", "embed_requested": false}, "recovered": {"job_id": "e53106a3-11ad-4a08-8531-0a869548226a", "doc_id": "d1ba746e-a68c-4de5-8922-3d23304ca906", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "bf4bd995e2891edf2837a7c5453e93c5", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"path": "backend\\var\\samples\\html\\aapl-10k.htm", "kind": "html", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "job": {"job_id": "f76c560d-df83-4a11-bb1e-2f107577e6cc", "doc_id": "de6ef144-aa9b-46ea-82a4-2596c29b26b7", "file_hash": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "filename": "aapl-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 664, "processed": 664}, "embed": {"state": "skipped", "total": 664, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 62, "processed": 62}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "5cc7820bd34d6e1b8297a586f38e1501", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\msft-10k.htm", "kind": "html", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "job": {"job_id": "56eccbc6-ea5a-45af-a2b9-cb589f58c337", "doc_id": "f70726b2-c32e-4cf3-8c16-9a7b383b95c4", "file_hash": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "filename": "msft-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1046, "processed": 1046}, "embed": {"state": "skipped", "total": 1046, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 83, "processed": 83}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "5f0672acb78b9c18a6189425d6897d70", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\jpm-10k.htm", "kind": "html", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "job": {"job_id": "1fc42241-159b-46bc-96a5-b5b35a821db3", "doc_id": "1593502c-1d01-472b-b979-d179552d9333", "file_hash": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "filename": "jpm-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 5268, "processed": 5268}, "embed": {"state": "skipped", "total": 5268, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 679, "processed": 679}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "677d327c4bbb234fbf5d457730bfd015", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-text.pdf", "kind": "text", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "job": {"job_id": "b1087daa-460f-467f-b68c-26ba6532cee5", "doc_id": "d1ba746e-a68c-4de5-8922-3d23304ca906", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "3571ff6b264cfc5e8e9871b127b0fb76", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-scan.pdf", "kind": "scan", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "job": {"job_id": "abb1705f-21f9-4e95-a693-8cc842282578", "doc_id": "d0649ab1-5cf1-4a24-90df-5625cb7c962e", "file_hash": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "filename": "000001-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "95388b3b2b4c78765aa8c8540981df73", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-text.pdf", "kind": "text", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "job": {"job_id": "a722b89c-cc21-479e-9d7e-e158664d4f6d", "doc_id": "7ba97cee-729b-4065-a48f-9c7dd71a80dd", "file_hash": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "filename": "600519-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 3, "processed": 3}, "embed": {"state": "skipped", "total": 3, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "91799be8b0b4375d9bb69742a8c7646f", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-scan.pdf", "kind": "scan", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "job": {"job_id": "80a39744-732b-49ea-a180-4d1e2ffb6138", "doc_id": "890c6a60-60c0-4202-88cf-b64f71d1b08b", "file_hash": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "filename": "600519-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 2, "processed": 2}, "embed": {"state": "skipped", "total": 2, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "07e3b2da99b650194deabb123cb58ab7", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-text.pdf", "kind": "text", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "job": {"job_id": "430757fa-b146-4de3-bcde-605c701ad691", "doc_id": "a45c2692-030b-4312-8dda-4b406da060a3", "file_hash": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "filename": "601318-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 28, "processed": 28}, "embed": {"state": "skipped", "total": 28, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "74ed66f86c9fe3d67fde5663d178e871", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-scan.pdf", "kind": "scan", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "job": {"job_id": "eafa9de9-36bf-459d-8a29-cfec6d2b722a", "doc_id": "4a3458b8-b35b-4b36-866e-afce8bac6b44", "file_hash": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "filename": "601318-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "6d00a447ce72d803949bbf30875e8b0e", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"real_embedding_provider": "PASS", "vectors": 6, "job": {"job_id": "c3677434-5c67-4df2-a04c-d424e99ba706", "doc_id": "760fc388-7294-4098-96e1-c5e9204483ea", "file_hash": "898eb36da683501e2ab97f234fa34338a7ea243f66066123c21ac1463696e227", "filename": "jpm-real-slice.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 6, "processed": 6}, "embed": {"state": "completed", "total": 6, "processed": 6}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 7, "trace_id": "ffe01d56ff644adb0bceca3af00eab87", "embed_requested": true}}
{"sse_disconnect_database_cleanup": "PASS"}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_7d4db1b9fa1c476c8a5a1f2a557e89c1", "completed_uploads": 9}
```

<a id="run-070"></a>

## 最终候选 C-v5：隔离迁移往返、OCR来源 CHECK 与回滚

- 开始时间（UTC）：`2026-09-30T10:02:49+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_migration_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `2c8aa8175f5184ae05272378477108dea749564656a4df01442a390b16694811`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 20260930_1600_p1_ingest_events -> eaf5d156c274, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
P1 migration roundtrip: PASS；升级/降级/再升级与 OCR CHECK 通过。
ROLLBACK: PASS；临时 schema 不存在，未降级开发库。
```

<a id="run-071"></a>

## 最终候选 C-v5：实际数据库与ORM迁移一致性

- 开始时间（UTC）：`2026-09-30T10:02:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m alembic check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `f53f6df9f18f5f13c72948cce8e94ee70bb40b3a5025fb39517ba54e42e38052`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
No new upgrade operations detected.
```

<a id="run-072"></a>

## 最终候选 C-v5：SEC十份完整HTML摄取与事实来源回归（回滚，历史库复用单列）

- 开始时间（UTC）：`2026-09-30T10:02:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_facts_e2e.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `21521e70122a44080fc7f8422f68e0f03ac482d5274f54c61927925395ecab97`。

```text
事务前持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
metric_dict 播种 83 条
aapl-10k     候选   68 → 写入 66 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  110 → 落库  110 条
baba-20f     文档新增 tables=84 cells=19313 chunks=1275
baba-20f     候选  144 → 写入 98 / 冲突拒收 25 / 同值重复 9 / 缺口 6 / 溯源失败 0
             抽取层缺口  273 → 落库  273 条
jpm-10k      文档新增 tables=679 cells=124761 chunks=5268
jpm-10k      候选  382 → 写入 111 / 冲突拒收 230 / 同值重复 33 / 缺口 4 / 溯源失败 0
             抽取层缺口 1086 → 落库 1086 条
msft-10k     文档新增 tables=83 cells=21811 chunks=1046
msft-10k     候选   77 → 写入 75 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  144 → 落库  144 条
tsla-10k     文档新增 tables=86 cells=28821 chunks=1123
tsla-10k     候选  120 → 写入 89 / 冲突拒收 22 / 同值重复 9 / 缺口 0 / 溯源失败 0
             抽取层缺口  158 → 落库  158 条
amzn-10k     候选  101 → 写入 93 / 冲突拒收 2 / 同值重复 6 / 缺口 0 / 溯源失败 0
             抽取层缺口  135 → 落库  135 条
gs-10k       候选  192 → 写入 90 / 冲突拒收 79 / 同值重复 23 / 缺口 0 / 溯源失败 0
             抽取层缺口  769 → 落库  769 条
jd-20f       候选  193 → 写入 109 / 冲突拒收 0 / 同值重复 68 / 缺口 6 / 溯源失败 0
             抽取层缺口  329 → 落库  329 条
ko-10k       候选  116 → 写入 73 / 冲突拒收 43 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  211 → 落库  211 条
nvda-10k     候选  140 → 写入 132 / 冲突拒收 8 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  115 → 落库  115 条

合计：{'written': 936, 'conflicts': 413, 'duplicates': 148, 'gaps': 16, 'unresolved': 0, 'extraction_gaps': 3330, 'documents_created': 4, 'document_tables': 932, 'document_cells': 194706, 'document_chunks': 8712}
事务内 facts 936 条 / fact_gaps 3534 条
fact_gaps 按 reason 聚合: {'other 表不抽：期间形态未验证': 1753, '标签未匹配到指标': 1139, '行内没有可解析且能归属期间的数值': 208, '同批异值冲突：按权威度保留候选，拒收此来源': 188, '指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet': 111, "同表同指标多行，合计行优先：保留 'Total operating expenses' 所在行": 28, '指标与报表类型不符：表是 income_statement，指标属于 balance_sheet': 23, '口径不全：缺 scope': 16, '指标与报表类型不符：表是 cash_flow，指标属于 income_statement': 13, '可计算指标不直接抽取': 10, '指标与报表类型不符：表是 balance_sheet，指标属于 income_statement': 10, "同表同指标多行，合计行优先：保留 'Total net revenues' 所在行": 7, "同表同指标多行，合计行优先：保留 'Total cost of revenues' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net income' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net revenue(a)' 所在行": 3, '指标与报表类型不符：表是 income_statement，指标属于 cash_flow': 3, "同表同指标多行，合计行优先：保留 'Total cost of revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total cost of sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total other income, net' 所在行": 2, '未识别出期间列': 2, "同表同指标多行，合计行优先：保留 'Total assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total current assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total Current Assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total liabilities' 所在行": 1}

=== 外部金标准复核（走 query_facts） ===
  OK aapl-10k   total_assets             2025-09-27 expected=359241 actual=359241 cell=(24, 17, 4) authority=statement cell_id=True chunk_id=13b488d3-6fe0-4b95-bc38-7f7968a0599f
  OK aapl-10k   net_income               2025-09-27 expected=112010 actual=112010 cell=(22, 23, 4) authority=statement cell_id=True chunk_id=ffa47a55-ccbb-4349-9c0a-d669c784de9c
  OK msft-10k   total_revenue            2025-06-30 expected=281724 actual=281724 cell=(23, 11, 3) authority=statement cell_id=True chunk_id=79082afe-bd97-4df9-a169-7be332569269
  OK baba-20f   total_assets             2025-03-31 expected=1804227 actual=1804227 cell=(25, 21, 11) authority=statement cell_id=True chunk_id=072721fa-62b2-47c4-a060-e0e488ed70c0
  OK jpm-10k    noninterest_revenue      2024-12-31 expected=84973 actual=84973 cell=(328, 12, 9) authority=statement cell_id=True chunk_id=7a15ffcb-3d6c-4b52-b9f9-900854d3613f
  OK jpm-10k    net_income               2025-12-31 expected=57048 actual=57048 cell=(328, 30, 4) authority=statement cell_id=True chunk_id=e72b7cda-432e-4ba1-bb8f-5c00e8543fbb
  OK jpm-10k    net_income               2024-12-31 expected=58471 actual=58471 cell=(328, 30, 10) authority=statement cell_id=True chunk_id=e72b7cda-432e-4ba1-bb8f-5c00e8543fbb
  OK jpm-10k    net_income               2023-12-31 expected=49552 actual=49552 cell=(328, 30, 16) authority=statement cell_id=True chunk_id=e72b7cda-432e-4ba1-bb8f-5c00e8543fbb
金标准查询：8/8 passed；failures=0
回滚后持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
（本脚本不改库：外层事务已 rollback）
P2 facts database e2e: PASS
```

<a id="run-073"></a>

## 最终候选 C-v5：固定环境串行三轮、每文档独立进程的CPU与原生峰值内存基线

- 开始时间（UTC）：`2026-09-30T10:11:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_performance_baseline.py`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `a465f2584da6848f54a5d441329e26b906e4dd857fc55854df906fe6938b1115`。

```text
{"hardware": {"platform": "Windows-10-10.0.26200-SP0", "processor": "Intel64 Family 6 Model 183 Stepping 1, GenuineIntel", "logical_cpus": 24, "python": "3.11.16", "processor_name": "Intel(R) Core(TM) i7-14650HX"}, "candidate_sha256": "c17a074b37087bd0819de1aff281d1a2ea713f0c3541f363bb156da738c6336e", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "uv_lock_sha256": "209e66358b21d73bc1b4ea41285a0db71c3100b49cf0bdd1ddb6d8b04143c03a", "packages": {"alembic": "1.20.0", "annotated-doc": "0.0.5", "annotated-types": "0.8.0", "antlr4-python3-runtime": "4.9.3", "anyio": "4.15.1", "ast_serialize": "0.11.2", "asyncpg": "0.31.0", "certifi": "2026.7.22", "cfgv": "3.5.0", "charset-normalizer": "3.5.1", "click": "8.5.0", "colorama": "0.4.6", "colorlog": "6.12.0", "coverage": "7.16.2", "distlib": "0.4.3", "fastapi": "0.142.1", "filelock": "4.0.7", "fintrace-backend": "0.1.0", "flatbuffers": "25.12.19", "greenlet": "3.5.6", "h11": "0.16.0", "httpcore": "1.0.9", "httptools": "0.8.0", "httpx": "0.28.1", "identify": "2.6.20", "idna": "3.20", "iniconfig": "2.3.0", "librt": "0.16.0", "Mako": "1.4.3", "MarkupSafe": "3.0.3", "mypy": "2.3.1", "mypy_extensions": "1.1.0", "nodeenv": "1.11.0", "numpy": "2.2.6", "omegaconf": "2.3.1", "onnxruntime": "1.30.0", "opencv-python": "5.0.0.93", "opentelemetry-api": "1.45.0", "packaging": "26.3", "pathspec": "1.1.1", "pgvector": "0.5.0", "pillow": "12.3.0", "platformdirs": "4.12.2", "pluggy": "1.6.0", "pre_commit": "4.6.2", "protobuf": "7.36.2", "psycopg": "3.3.6", "psycopg-binary": "3.3.6", "pyclipper": "1.4.0", "pydantic": "2.13.5", "pydantic_core": "2.46.5", "pydantic-settings": "2.15.0", "Pygments": "2.21.0", "pymupdf": "1.28.2", "pytest": "9.1.1", "pytest-asyncio": "1.4.0", "pytest-cov": "7.1.0", "python-discovery": "1.6.1", "python-dotenv": "1.2.3", "python-multipart": "0.0.32", "PyYAML": "6.0.3", "rapidocr": "3.9.2", "redis": "8.1.0", "requests": "2.34.2", "ruff": "0.16.9", "shapely": "2.1.2", "six": "1.17.0", "SQLAlchemy": "2.0.54", "starlette": "1.7.0", "tqdm": "4.70.1", "types-PyYAML": "6.0.12.20260906", "typing_extensions": "4.16.0", "typing-inspection": "0.4.4", "tzdata": "2026.4", "urllib3": "2.8.0", "uv": "0.12.21", "uvicorn": "0.54.0", "virtualenv": "21.14.1", "watchfiles": "1.3.0", "websockets": "17.1"}, "method": "每文档单独新进程，串行三轮；计时含解析/OCR/切片，内存含进程与原生库；不含 HTTP、PG 写入或供应商；HTML 无物理页，per_page=null；分位数线性插值", "ocr_weights": {"ch_ppocr_mobile_v2.0_cls_mobile.onnx": "e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c", "PP-OCRv6_det_small.onnx": "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f", "PP-OCRv6_rec_small.onnx": "6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884"}}
{"path": "backend/var/samples/html/aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "elapsed_s": 0.18241850000049453, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37642240, "tables": 62, "cells": 13536, "chunks": 664, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "elapsed_s": 0.7508421999991697, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 70844416, "tables": 84, "cells": 19313, "chunks": 1275, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "elapsed_s": 1.5165372999981628, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 113684480, "tables": 679, "cells": 124761, "chunks": 5268, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "elapsed_s": 0.5975182000001951, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 72732672, "tables": 83, "cells": 21811, "chunks": 1046, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "elapsed_s": 0.31416410000019823, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45543424, "tables": 86, "cells": 28821, "chunks": 1123, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "elapsed_s": 0.2481134999979986, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 40894464, "tables": 92, "cells": 15669, "chunks": 900, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "elapsed_s": 1.1024477999999363, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 90124288, "tables": 493, "cells": 68532, "chunks": 4971, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/meta-2024.htm", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "elapsed_s": 0.2907569999988482, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 46321664, "tables": 71, "cells": 16995, "chunks": 1077, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/wmt-2025.htm", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "elapsed_s": 0.28760110000075656, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 44830720, "tables": 110, "cells": 22938, "chunks": 1069, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/cost-2025.htm", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "elapsed_s": 0.17378649999955087, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37314560, "tables": 61, "cells": 13656, "chunks": 697, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/a-share/000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "elapsed_s": 24.182925799999794, "physical_pages": 296, "per_page_s": 0.08169907364864795, "peak_rss_bytes": 88559616, "tables": 415, "cells": 53501, "chunks": 3427, "run": 1, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/600519-annual.pdf", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "elapsed_s": 29.534623299998202, "physical_pages": 143, "per_page_s": 0.2065358272727147, "peak_rss_bytes": 121905152, "tables": 367, "cells": 59202, "chunks": 3424, "run": 1, "kind": "native_pdf"}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
pdf_quarter_report_period_ambiguous
[INFO] 2026-09-30 18:12:38,425 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:12:38,599 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:12:38,599 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:12:38,662 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:12:38,664 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:12:38,664 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:12:38,711 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:12:38,735 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
[INFO] 2026-09-30 18:12:38,735 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_performance_baseline.py", line 257, in <module>
    raise SystemExit(worker(args.worker, args.sha256) if args.worker else main())
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_performance_baseline.py", line 94, in worker
    parsed = parse_document(data, filename=path.name, ocr_enabled=True)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\ingest\parser.py", line 295, in parse_document
    parse_pdf(data, filename=filename, ocr_enabled=True)
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\ingest\parser.py", line 249, in parse_pdf
    extract_pages(
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\ingest\pdf_tables.py", line 180, in extract_pages
    recognized = recognize_page(page, page_no=page_no, start_order=len(result.blocks))
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\app\ingest\ocr.py", line 43, in recognize_page
    raise ValueError(f"扫描页 {page_no} OCR 未识别出可用文本")
ValueError: 扫描页 346 OCR 未识别出可用文本

```

<a id="run-074"></a>

## F-P1-10：无文字插图 OCR 空输出与低置信拒绝分开（定向回归）

- 开始时间（UTC）：`2026-09-30T10:26:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p1_ingest_contracts.py tests/test_ingest_pdf_tables.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `ef884c657f12a6ae1f992e4c82e2d2b72ec580fce6459c0de2a6bb8642ca5b91`。

```text
........................                                                 [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
24 passed, 1 warning in 0.40s
```

<a id="run-075"></a>

## F-P1-10：只有图像无可用文本时显式失败且不落空文档（真实 PG）

- 开始时间（UTC）：`2026-09-30T10:26:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_ingest_jobs_integration.py -m integration -k figure_only`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `64150cfbe0f64f506abf2f1a2fa968838fecf7c1ac39476a26ffd9b167b1401e`。

```text
.                                                                        [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 passed, 7 deselected, 1 warning in 1.22s
```

<a id="run-076"></a>

## F-P1-10：真实平安完整年报末页图像保留与OCR空输出提示

- 开始时间（UTC）：`2026-09-30T10:29:37+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_ocr_decoration_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `0e06febf48d8bf62ed972821c075b6cf07b1e3bb53dcb6a8316ebf1965ecb0c9`。

```text
[INFO] 2026-09-30 18:29:39,005 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:29:39,151 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:29:39,151 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:29:39,200 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:29:39,202 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:29:39,202 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:29:39,243 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:29:39,261 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
[INFO] 2026-09-30 18:29:39,261 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"source_sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "page": 346, "source_kind": "native_pdf", "blocks": ["figure"], "warnings": ["无文本图像页 346 OCR 无输出，保留原页和图像；未生成可检索文本", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"], "status": "PASS"}
```

<a id="run-077"></a>

## 最终候选 C-v6：完整质量门（锁、静态、单元、强制真库、分支覆盖率）

- 开始时间（UTC）：`2026-09-30T10:29:45+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`1`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `0cc0d20116c55344b2ff866f78441fa8a80271d5df2ec6fffae0dcca4b7678ce`。

```text
Resolved 104 packages in 1ms
S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_ocr_decoration_probe.py:17:1
   |
15 | data = path.read_bytes()
16 | parsed = parse_pdf(data, filename=path.name, page_numbers={346}, ocr_enabled=True)
17 | assert [page.page_no for page in parsed.pages] == [346]
   | ^^^^^^
18 | assert parsed.source_kind == SourceKind.NATIVE_PDF
19 | assert any(block.block_type == BlockKind.FIGURE for block in parsed.blocks)
   |

S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_ocr_decoration_probe.py:18:1
   |
16 | parsed = parse_pdf(data, filename=path.name, page_numbers={346}, ocr_enabled=True)
17 | assert [page.page_no for page in parsed.pages] == [346]
18 | assert parsed.source_kind == SourceKind.NATIVE_PDF
   | ^^^^^^
19 | assert any(block.block_type == BlockKind.FIGURE for block in parsed.blocks)
20 | assert not any(block.text for block in parsed.blocks)
   |

S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_ocr_decoration_probe.py:19:1
   |
17 | assert [page.page_no for page in parsed.pages] == [346]
18 | assert parsed.source_kind == SourceKind.NATIVE_PDF
19 | assert any(block.block_type == BlockKind.FIGURE for block in parsed.blocks)
   | ^^^^^^
20 | assert not any(block.text for block in parsed.blocks)
21 | assert any("OCR 无输出" in warning for warning in parsed.warnings)
   |

S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_ocr_decoration_probe.py:20:1
   |
18 | assert parsed.source_kind == SourceKind.NATIVE_PDF
19 | assert any(block.block_type == BlockKind.FIGURE for block in parsed.blocks)
20 | assert not any(block.text for block in parsed.blocks)
   | ^^^^^^
21 | assert any("OCR 无输出" in warning for warning in parsed.warnings)
22 | print(
   |

S101 Use of `assert` detected
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_ocr_decoration_probe.py:21:1
   |
19 | assert any(block.block_type == BlockKind.FIGURE for block in parsed.blocks)
20 | assert not any(block.text for block in parsed.blocks)
21 | assert any("OCR 无输出" in warning for warning in parsed.warnings)
   | ^^^^^^
22 | print(
23 |     json.dumps(
   |

Found 5 errors.

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
```

<a id="run-078"></a>

## 最终候选 C-v6：冻结定位、表头与待确认PDF标签同源复验

- 开始时间（UTC）：`2026-09-30T10:31:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`2`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `9938b3c45af149251a64e6bb60cdc368facfd646483491140dfa8264120f7f9f`。

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [37, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [47, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 332, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [195, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": false, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": false, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "split_metrics": {"development": {"statements": [21, 21], "classified_header": [73, 75], "other_multi_header": [674, 680]}, "holdout": {"statements": [9, 9], "classified_header": [15, 15], "other_multi_header": [137, 140]}}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "pending", "failures": [], "status": "awaiting_human_review"}
```

<a id="run-079"></a>

## 最终候选 C-v6：真实HTTP九份上传、恢复、SSE、断连清理、OCR与供应商

- 开始时间（UTC）：`2026-09-30T10:29:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_http_recovery_probe.py --with-provider`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `43e72cbee4b249ad8a3aa4ec704d679678f4e7e6260f890e0217872782a61ede`。

```text
{"crash_recovery": "PASS", "checkpoint": {"job_id": "153c7f11-a6f1-4261-86ff-a907fb240bcd", "doc_id": null, "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "running", "stage": "parse", "progress": {"pages": {"total": 1, "processed": 1}}, "attempt": 1, "error": null, "last_event_id": 3, "trace_id": "e6edb8447fac21368445eadc0cd9c663", "embed_requested": false}, "recovered": {"job_id": "153c7f11-a6f1-4261-86ff-a907fb240bcd", "doc_id": "4e2483b8-06ad-4b05-aa33-88fbf7f565d1", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 2, "error": null, "last_event_id": 8, "trace_id": "e6edb8447fac21368445eadc0cd9c663", "embed_requested": false}, "resume_cursor": 3, "replayed_ids": [4, 5, 6, 7, 8]}
{"path": "backend\\var\\samples\\html\\aapl-10k.htm", "kind": "html", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "job": {"job_id": "b1db14f4-bd1f-4b05-b07a-0868783e37f8", "doc_id": "9f9de085-95b6-48d1-bd84-b2b5861d5e7c", "file_hash": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "filename": "aapl-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 664, "processed": 664}, "embed": {"state": "skipped", "total": 664, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 62, "processed": 62}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "4dc139a2934004d61360a804d2f2c5e0", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\msft-10k.htm", "kind": "html", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "job": {"job_id": "c9350181-9353-46b1-b3ca-94bc6c988daf", "doc_id": "58bf662a-72e6-410f-8b90-783cc187e98d", "file_hash": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "filename": "msft-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1046, "processed": 1046}, "embed": {"state": "skipped", "total": 1046, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 83, "processed": 83}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "d9fddd0bb4a7357f4c06a1ddf8b693a1", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\samples\\html\\jpm-10k.htm", "kind": "html", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "job": {"job_id": "32e3267e-1208-40d7-b72e-b98172a1926a", "doc_id": "fd075b23-b51f-475f-988b-4f1f8ea0ef2b", "file_hash": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "filename": "jpm-10k.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 5268, "processed": 5268}, "embed": {"state": "skipped", "total": 5268, "processed": 0}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 679, "processed": 679}, "warnings": ["HTML 唯一 inline XBRL 报告币种：USD"]}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "18a336ef33d8d28cf6bb52259ae871d7", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-text.pdf", "kind": "text", "sha256": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "job": {"job_id": "c902eddd-3ba7-4199-acb6-e58764d66dbf", "doc_id": "4e2483b8-06ad-4b05-aa33-88fbf7f565d1", "file_hash": "12d7512aecaaa957167c891ef19f10971a72a0a41ea7d4c32f1a40d4bd97f198", "filename": "000001-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 21, "processed": 21}, "embed": {"state": "skipped", "total": 21, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 5, "trace_id": "b6e97a267bd96fb38a5e3e07f4d106c7", "embed_requested": false}, "events": [1, 2, 3, 4, 5], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\000001-scan.pdf", "kind": "scan", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "job": {"job_id": "f57067cb-ce81-491b-98e5-b8cbf6f7e140", "doc_id": "d2728fdc-6650-40dd-a7a2-47f912388fce", "file_hash": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "filename": "000001-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "3d59b7bed8843ceee7d3aed063961a87", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-text.pdf", "kind": "text", "sha256": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "job": {"job_id": "9fd25336-9613-46ef-93a9-358420e25a31", "doc_id": "cdf5d3bc-b214-4ca0-9b06-ffdda7adadc0", "file_hash": "7039e20fa5c38b3242d86541ba595083334059f8362e34c6a4d22a41ae5bbca4", "filename": "600519-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 3, "processed": 3}, "embed": {"state": "skipped", "total": 3, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "0f8f38592350e38f72a1d60baeac622d", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\600519-scan.pdf", "kind": "scan", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "job": {"job_id": "69bec717-0129-4b96-8bce-818dd070ecf6", "doc_id": "c93534f4-8e30-4cef-b58e-9d10fade9d37", "file_hash": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "filename": "600519-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 2, "processed": 2}, "embed": {"state": "skipped", "total": 2, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "3449f4a935b6d219a72fe3d1926d9241", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-text.pdf", "kind": "text", "sha256": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "job": {"job_id": "1ea868fa-ffbb-4eba-bc01-ec9c7a35e811", "doc_id": "14df3c19-0037-4a02-8895-53bf0d24ada7", "file_hash": "63643d07ad5e418219e91b0cbe561e3f3585250d9d075e3be6b10a03524336e3", "filename": "601318-text.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 28, "processed": 28}, "embed": {"state": "skipped", "total": 28, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "9159241557aa852ea35f576254d906ef", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"path": "backend\\var\\p1-review\\601318-scan.pdf", "kind": "scan", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "job": {"job_id": "0cab5d07-b2b3-43a1-896d-a5925b176135", "doc_id": "03c37a3b-c14c-4961-9bfb-e90b9df1ec47", "file_hash": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "filename": "601318-scan.pdf", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 1, "processed": 1}, "embed": {"state": "skipped", "total": 1, "processed": 0}, "pages": {"total": 1, "processed": 1}, "tables": {"total": 0, "processed": 0}, "warnings": ["扫描页 1 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；拒收低置信文本 0 行", "PDF 中未抽取到任何表格（可能是扫描件或无表格文档）"]}, "attempt": 1, "error": null, "last_event_id": 6, "trace_id": "172937a675d3340365c0afc6a815a76a", "embed_requested": false}, "events": [1, 2, 3, 4, 5, 6], "idempotent_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"real_embedding_provider": "PASS", "vectors": 6, "job": {"job_id": "d51e72d1-75c8-4981-baad-e37091fc4e9e", "doc_id": "95487f58-e8ec-4ad9-a1aa-aca65428c51e", "file_hash": "898eb36da683501e2ab97f234fa34338a7ea243f66066123c21ac1463696e227", "filename": "jpm-real-slice.htm", "status": "succeeded", "stage": "embed", "progress": {"chunk": {"total": 6, "processed": 6}, "embed": {"state": "completed", "total": 6, "processed": 6}, "pages": {"total": 0, "processed": 0}, "tables": {"total": 1, "processed": 1}, "warnings": []}, "attempt": 1, "error": null, "last_event_id": 7, "trace_id": "d7054b35684f69451579c066271f5c8c", "embed_requested": true}}
{"sse_disconnect_database_cleanup": "PASS"}
{"public_before": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "public_after": {"documents": 6, "pages": 0, "blocks": 11723, "tables": 930, "table_cells": 165108, "chunks": 11586}, "schema_removed": "p1_http_fac4ad7adaa0475d963bcadb01b2fbde", "completed_uploads": 9}
```

<a id="run-080"></a>

## 最终候选 C-v6：OCR开启下三份完整PDF全源格、全部chunk、幂等及事实回归

- 开始时间（UTC）：`2026-09-30T10:31:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_a_share_pdf_e2e.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `5272483c7d9352f910b5d4ba244a2cc2564fa7d69bd932a3f0ee3eab873c6022`。

```text
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
[INFO] 2026-09-30 18:33:25,545 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:33:25,942 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:33:25,942 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-09-30 18:33:26,049 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:33:26,092 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:33:26,093 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-09-30 18:33:26,195 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-09-30 18:33:26,267 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
[INFO] 2026-09-30 18:33:26,267 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
PARSED 000001: sha256=77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 pages=296 tables=415 cells=53501 candidates=116 gaps=735 multi_page_tables=6 multi_page_rows=0 goldens=42/42
PARSED 600519: sha256=5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 pages=143 tables=367 cells=59202 candidates=165 gaps=527 multi_page_tables=6 multi_page_rows=0 goldens=70/70
PARSED 601318: sha256=6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 pages=346 tables=185 cells=46315 candidates=96 gaps=510 multi_page_tables=4 multi_page_rows=0 goldens=50/50
INDEPENDENT SOURCE CHECK: {'match': 162}; nonzero serialized deltas=2; max absolute delta=0.00003 CNY
BASELINE: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
METRICS SEEDED: 83
INGESTED 000001: created=True pages=296 tables=415 cells=53501 chunks=3427 写入 100 / 冲突拒收 0 / 同值重复 4 / 缺口 8 / 溯源失败 0 extraction_gaps=735
INGESTED 600519: created=True pages=143 tables=367 cells=59202 chunks=3424 写入 158 / 冲突拒收 4 / 同值重复 0 / 缺口 1 / 溯源失败 0 extraction_gaps=527
INGESTED 601318: created=True pages=346 tables=185 cells=46315 chunks=2840 写入 54 / 冲突拒收 2 / 同值重复 0 / 缺口 21 / 溯源失败 0 extraction_gaps=510
TABLE/CELL READBACK: tables=967, cells=159018/159018, numeric_cells=22503, matrix/source metadata mismatches=0
{"ticker": "000001", "chunks_resolved": [3427, 3427], "rows": 3024, "intros": 268, "texts": 135, "table_blocks_resolved": [423, 423], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"ticker": "600519", "chunks_resolved": [3424, 3424], "rows": 3031, "intros": 325, "texts": 68, "table_blocks_resolved": [377, 377], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
{"ticker": "601318", "chunks_resolved": [2840, 2840], "rows": 2419, "intros": 144, "texts": 277, "table_blocks_resolved": [190, 190], "replay_business_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0}}
FACT READBACK: 160/160 unique golden identities; fixture_rows=162, duplicate_identity_groups=2
FACT PIPELINE TOTALS: {'tables': 967, 'cells': 159018, 'candidates': 377, 'facts_written': 312, 'conflicts': 6, 'duplicates': 4, 'committer_gaps': 30, 'unresolved': 0, 'extraction_gaps': 1772}
FACT_GAPS IN TRANSACTION: 1805
AFTER ROLLBACK: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
ROLLBACK BASELINE MATCH: True
P2 A-share PDF database e2e: PASS
```

<a id="run-081"></a>

## 最终候选 C-v6：完整质量门（诊断断言不随-O优化消失，重跑）

- 开始时间（UTC）：`2026-09-30T10:30:56+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/dev.py check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `32bf64b0756fed455c017265e97fb68a0583bed8c9e06c458f15b31e5e31e6f6`。

```text
Resolved 104 packages in 1ms
All checks passed!
225 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 159 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 40%]
........................................................................ [ 48%]
........................................................................ [ 56%]
........................................................................ [ 64%]
........................................................................ [ 72%]
........................................................................ [ 80%]
........................................................................ [ 88%]
........................................................................ [ 96%]
................................                                         [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     56     34      1    43%   42-57, 81-89, 94, 99-103, 113-145, 162-229
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225    173     56      1    19%   40-45, 49, 66-70, 75-76, 95-130, 134-141, 171-183, 189, 193-222, 225-334, 337-345, 348-416
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      4     52      2    96%   240, 292-294
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      2     14      2    91%   41, 60
app\ingest\pdf_tables.py              128     24     46      7    80%   47-53, 100, 175, 178-204, 237, 250, 259, 265, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6346    910   1988    213    83%
896 passed, 78 deselected, 1 warning in 176.23s (0:02:56)
........................................................................ [ 92%]
......                                                                   [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6346    464   1988    235    91%
78 passed, 896 deselected, 1 warning in 295.52s (0:04:55)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          49      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\documents.py          107     16     34      6    77%   56, 99-103, 127->128, 127->exit, 139-143, 164->166, 165, 177-178, 189-190
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199      8     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351
app\config\models.py                   65      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  48      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199      9     60      5    95%   73, 121, 125, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           121     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 158, 160, 164, 168, 171
app\ingest\header.py                  135      1     66      1    99%   140
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      1    98%   24->19
app\ingest\jobs.py                    225     27     56     17    84%   42, 69, 125, 136, 140, 171->172, 174, 181, 189, 196, 202, 207, 210, 215->222, 228, 251-260, 280, 284, 343-345, 383
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  183      3     28      2    98%   131, 352->351, 357, 412
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\ocr.py                      51      1     12      0    98%   29
app\ingest\parser.py                  132      2     52      2    98%   240, 293
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_quality.py              31      1     14      1    96%   41
app\ingest\pdf_tables.py              128     19     46      5    84%   100, 178-204, 237, 250, 259, 292-299
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   159->162
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           138     12     30      7    89%   113, 136-137, 142, 183, 185, 213->215, 263-265, 341->343, 375-376, 409
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                6346    464   1988    235    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe -m coverage report --show-missing

全部检查通过
```

<a id="run-082"></a>

## 最终候选 C-v6：隔离迁移往返、OCR来源 CHECK 与回滚

- 开始时间（UTC）：`2026-09-30T10:45:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_migration_probe.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `2c8aa8175f5184ae05272378477108dea749564656a4df01442a390b16694811`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20250917_1200_p0_baseline, P0 基线：启用扩展 + 建立 dynamic_config 表。
INFO  [alembic.runtime.migration] Running upgrade 20250917_1200_p0_baseline -> 20260919_1930_p1_l1_tables, P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_1930_p1_l1_tables -> 20260919_2100_p1_ingest_jobs, P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2100_p1_ingest_jobs -> 20260919_2230_p1_l2_chunks, P1：L2 检索层 `chunks` 表（切片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260919_2230_p1_l2_chunks -> 20260920_1000_p1_chunk_type_text, P1：chunks.chunk_type 枚举扩 text（text 片落库）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1000_p1_chunk_type_text -> 20260920_1200_chunk_embeddings, P1：L2 检索层 `chunk_embeddings` 表（切片向量 + HNSW 索引）。
INFO  [alembic.runtime.migration] Running upgrade 20260920_1200_chunk_embeddings -> 20260921_1900_chunk_block_span, P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_1900_chunk_block_span -> 20260921_2000_chunks_cursor, P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。
INFO  [alembic.runtime.migration] Running upgrade 20260921_2000_chunks_cursor -> feb081462c5b, p2_l3_facts
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique
INFO  [alembic.runtime.migration] Running upgrade a3f1c0de5b27 -> b7d2a023f941, 事实权威度与原始格式；旧行保持 unknown，不猜历史来源。
INFO  [alembic.runtime.migration] Running upgrade b7d2a023f941 -> c8e3b034a052, 当前事实身份纳入发生额起点、期间类型及币种。
INFO  [alembic.runtime.migration] Running upgrade c8e3b034a052 -> d9f4c045b163, XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。
INFO  [alembic.runtime.migration] Running upgrade d9f4c045b163 -> eaf5d156c274, 来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 20260930_1600_p1_ingest_events -> eaf5d156c274, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade eaf5d156c274 -> 20260930_1600_p1_ingest_events, P1：持久上传输入、摄取进度事件和显式 OCR 来源。
P1 migration roundtrip: PASS；升级/降级/再升级与 OCR CHECK 通过。
ROLLBACK: PASS；临时 schema 不存在，未降级开发库。
```

<a id="run-083"></a>

## 最终候选 C-v6：实际数据库与ORM迁移一致性

- 开始时间（UTC）：`2026-09-30T10:45:56+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m alembic check`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `f53f6df9f18f5f13c72948cce8e94ee70bb40b3a5025fb39517ba54e42e38052`。

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
No new upgrade operations detected.
```

<a id="run-084"></a>

## 最终候选 C-v6：SEC十份完整HTML摄取与事实来源回归（回滚，历史库复用单列）

- 开始时间（UTC）：`2026-09-30T10:45:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_facts_e2e.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `d6f74d46a1149d63174919dcb82fc6c333e0891d8bd24bd1891ffacfd860d329`。

```text
事务前持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
metric_dict 播种 83 条
aapl-10k     候选   68 → 写入 66 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  110 → 落库  110 条
baba-20f     文档新增 tables=84 cells=19313 chunks=1275
baba-20f     候选  144 → 写入 98 / 冲突拒收 25 / 同值重复 9 / 缺口 6 / 溯源失败 0
             抽取层缺口  273 → 落库  273 条
jpm-10k      文档新增 tables=679 cells=124761 chunks=5268
jpm-10k      候选  382 → 写入 111 / 冲突拒收 230 / 同值重复 33 / 缺口 4 / 溯源失败 0
             抽取层缺口 1086 → 落库 1086 条
msft-10k     文档新增 tables=83 cells=21811 chunks=1046
msft-10k     候选   77 → 写入 75 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  144 → 落库  144 条
tsla-10k     文档新增 tables=86 cells=28821 chunks=1123
tsla-10k     候选  120 → 写入 89 / 冲突拒收 22 / 同值重复 9 / 缺口 0 / 溯源失败 0
             抽取层缺口  158 → 落库  158 条
amzn-10k     候选  101 → 写入 93 / 冲突拒收 2 / 同值重复 6 / 缺口 0 / 溯源失败 0
             抽取层缺口  135 → 落库  135 条
gs-10k       候选  192 → 写入 90 / 冲突拒收 79 / 同值重复 23 / 缺口 0 / 溯源失败 0
             抽取层缺口  769 → 落库  769 条
jd-20f       候选  193 → 写入 109 / 冲突拒收 0 / 同值重复 68 / 缺口 6 / 溯源失败 0
             抽取层缺口  329 → 落库  329 条
ko-10k       候选  116 → 写入 73 / 冲突拒收 43 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  211 → 落库  211 条
nvda-10k     候选  140 → 写入 132 / 冲突拒收 8 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  115 → 落库  115 条

合计：{'written': 936, 'conflicts': 413, 'duplicates': 148, 'gaps': 16, 'unresolved': 0, 'extraction_gaps': 3330, 'documents_created': 4, 'document_tables': 932, 'document_cells': 194706, 'document_chunks': 8712}
事务内 facts 936 条 / fact_gaps 3534 条
fact_gaps 按 reason 聚合: {'other 表不抽：期间形态未验证': 1753, '标签未匹配到指标': 1139, '行内没有可解析且能归属期间的数值': 208, '同批异值冲突：按权威度保留候选，拒收此来源': 188, '指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet': 111, "同表同指标多行，合计行优先：保留 'Total operating expenses' 所在行": 28, '指标与报表类型不符：表是 income_statement，指标属于 balance_sheet': 23, '口径不全：缺 scope': 16, '指标与报表类型不符：表是 cash_flow，指标属于 income_statement': 13, '可计算指标不直接抽取': 10, '指标与报表类型不符：表是 balance_sheet，指标属于 income_statement': 10, "同表同指标多行，合计行优先：保留 'Total net revenues' 所在行": 7, "同表同指标多行，合计行优先：保留 'Total cost of revenues' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net income' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net revenue(a)' 所在行": 3, '指标与报表类型不符：表是 income_statement，指标属于 cash_flow': 3, "同表同指标多行，合计行优先：保留 'Total cost of revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total cost of sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total other income, net' 所在行": 2, '未识别出期间列': 2, "同表同指标多行，合计行优先：保留 'Total assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total current assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total Current Assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total liabilities' 所在行": 1}

=== 外部金标准复核（走 query_facts） ===
  OK aapl-10k   total_assets             2025-09-27 expected=359241 actual=359241 cell=(24, 17, 4) authority=statement cell_id=True chunk_id=13b488d3-6fe0-4b95-bc38-7f7968a0599f
  OK aapl-10k   net_income               2025-09-27 expected=112010 actual=112010 cell=(22, 23, 4) authority=statement cell_id=True chunk_id=ffa47a55-ccbb-4349-9c0a-d669c784de9c
  OK msft-10k   total_revenue            2025-06-30 expected=281724 actual=281724 cell=(23, 11, 3) authority=statement cell_id=True chunk_id=2c10c138-172a-4062-b947-558e6fafd365
  OK baba-20f   total_assets             2025-03-31 expected=1804227 actual=1804227 cell=(25, 21, 11) authority=statement cell_id=True chunk_id=4aa83f21-a0cd-4736-b263-c018039a778e
  OK jpm-10k    noninterest_revenue      2024-12-31 expected=84973 actual=84973 cell=(328, 12, 9) authority=statement cell_id=True chunk_id=db54ea2b-5c60-4816-985f-2761b2056299
  OK jpm-10k    net_income               2025-12-31 expected=57048 actual=57048 cell=(328, 30, 4) authority=statement cell_id=True chunk_id=0e4e8eaa-7120-4447-aead-f385624cfd7d
  OK jpm-10k    net_income               2024-12-31 expected=58471 actual=58471 cell=(328, 30, 10) authority=statement cell_id=True chunk_id=0e4e8eaa-7120-4447-aead-f385624cfd7d
  OK jpm-10k    net_income               2023-12-31 expected=49552 actual=49552 cell=(328, 30, 16) authority=statement cell_id=True chunk_id=0e4e8eaa-7120-4447-aead-f385624cfd7d
金标准查询：8/8 passed；failures=0
回滚后持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
（本脚本不改库：外层事务已 rollback）
P2 facts database e2e: PASS
```

<a id="run-085"></a>

## 最终候选 C-v6：固定环境串行三轮、每文档独立进程的CPU与原生峰值内存基线

- 开始时间（UTC）：`2026-09-30T10:52:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_performance_baseline.py`
- 退出码：`0`


无损原始 stdout：[stdout-04.md](./p1-full-closure-raw/stdout-04.md)；SHA-256 `218a7ca8a1963fe4df58df188fed0bc10c98b0b0f441a93d3adaca185b06eca8`。

```text
{"hardware": {"platform": "Windows-10-10.0.26200-SP0", "processor": "Intel64 Family 6 Model 183 Stepping 1, GenuineIntel", "logical_cpus": 24, "python": "3.11.16", "processor_name": "Intel(R) Core(TM) i7-14650HX"}, "candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "uv_lock_sha256": "209e66358b21d73bc1b4ea41285a0db71c3100b49cf0bdd1ddb6d8b04143c03a", "packages": {"alembic": "1.20.0", "annotated-doc": "0.0.5", "annotated-types": "0.8.0", "antlr4-python3-runtime": "4.9.3", "anyio": "4.15.1", "ast_serialize": "0.11.2", "asyncpg": "0.31.0", "certifi": "2026.7.22", "cfgv": "3.5.0", "charset-normalizer": "3.5.1", "click": "8.5.0", "colorama": "0.4.6", "colorlog": "6.12.0", "coverage": "7.16.2", "distlib": "0.4.3", "fastapi": "0.142.1", "filelock": "4.0.7", "fintrace-backend": "0.1.0", "flatbuffers": "25.12.19", "greenlet": "3.5.6", "h11": "0.16.0", "httpcore": "1.0.9", "httptools": "0.8.0", "httpx": "0.28.1", "identify": "2.6.20", "idna": "3.20", "iniconfig": "2.3.0", "librt": "0.16.0", "Mako": "1.4.3", "MarkupSafe": "3.0.3", "mypy": "2.3.1", "mypy_extensions": "1.1.0", "nodeenv": "1.11.0", "numpy": "2.2.6", "omegaconf": "2.3.1", "onnxruntime": "1.30.0", "opencv-python": "5.0.0.93", "opentelemetry-api": "1.45.0", "packaging": "26.3", "pathspec": "1.1.1", "pgvector": "0.5.0", "pillow": "12.3.0", "platformdirs": "4.12.2", "pluggy": "1.6.0", "pre_commit": "4.6.2", "protobuf": "7.36.2", "psycopg": "3.3.6", "psycopg-binary": "3.3.6", "pyclipper": "1.4.0", "pydantic": "2.13.5", "pydantic_core": "2.46.5", "pydantic-settings": "2.15.0", "Pygments": "2.21.0", "pymupdf": "1.28.2", "pytest": "9.1.1", "pytest-asyncio": "1.4.0", "pytest-cov": "7.1.0", "python-discovery": "1.6.1", "python-dotenv": "1.2.3", "python-multipart": "0.0.32", "PyYAML": "6.0.3", "rapidocr": "3.9.2", "redis": "8.1.0", "requests": "2.34.2", "ruff": "0.16.9", "shapely": "2.1.2", "six": "1.17.0", "SQLAlchemy": "2.0.54", "starlette": "1.7.0", "tqdm": "4.70.1", "types-PyYAML": "6.0.12.20260906", "typing_extensions": "4.16.0", "typing-inspection": "0.4.4", "tzdata": "2026.4", "urllib3": "2.8.0", "uv": "0.12.21", "uvicorn": "0.54.0", "virtualenv": "21.14.1", "watchfiles": "1.3.0", "websockets": "17.1"}, "method": "每文档单独新进程，串行三轮；计时含解析/OCR/切片，内存含进程与原生库；不含 HTTP、PG 写入或供应商；HTML 无物理页，per_page=null；分位数线性插值", "ocr_weights": {"ch_ppocr_mobile_v2.0_cls_mobile.onnx": "e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c", "PP-OCRv6_det_small.onnx": "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f", "PP-OCRv6_rec_small.onnx": "6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884"}}
{"path": "backend/var/samples/html/aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "elapsed_s": 0.190641000001051, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37822464, "tables": 62, "cells": 13536, "chunks": 664, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "elapsed_s": 0.6202540000012959, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 71147520, "tables": 84, "cells": 19313, "chunks": 1275, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "elapsed_s": 1.4910493000024871, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 112881664, "tables": 679, "cells": 124761, "chunks": 5268, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "elapsed_s": 0.598160800000187, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 73093120, "tables": 83, "cells": 21811, "chunks": 1046, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html/tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "elapsed_s": 0.32412859999749344, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45449216, "tables": 86, "cells": 28821, "chunks": 1123, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "elapsed_s": 0.22964950000095996, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 42000384, "tables": 92, "cells": 15669, "chunks": 900, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "elapsed_s": 1.094648700000107, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 89444352, "tables": 493, "cells": 68532, "chunks": 4971, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/meta-2024.htm", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "elapsed_s": 0.28337249999822234, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45694976, "tables": 71, "cells": 16995, "chunks": 1077, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/wmt-2025.htm", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "elapsed_s": 0.28723119999995106, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 43933696, "tables": 110, "cells": 22938, "chunks": 1069, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/cost-2025.htm", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "elapsed_s": 0.1784453999971447, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37318656, "tables": 61, "cells": 13656, "chunks": 697, "run": 1, "kind": "html_filing"}
{"path": "backend/var/samples/a-share/000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "elapsed_s": 24.475533699998778, "physical_pages": 296, "per_page_s": 0.08268761385134722, "peak_rss_bytes": 88317952, "tables": 415, "cells": 53501, "chunks": 3427, "run": 1, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/600519-annual.pdf", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "elapsed_s": 30.57269499999893, "physical_pages": 143, "per_page_s": 0.21379506993006245, "peak_rss_bytes": 122507264, "tables": 367, "cells": 59202, "chunks": 3424, "run": 1, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/601318-annual.pdf", "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "elapsed_s": 38.74027859999842, "physical_pages": 346, "per_page_s": 0.11196612312138271, "peak_rss_bytes": 773087232, "tables": 185, "cells": 46315, "chunks": 2840, "run": 1, "kind": "native_pdf"}
{"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "elapsed_s": 7.422761099998752, "physical_pages": 1, "per_page_s": 7.422761099998752, "peak_rss_bytes": 461950976, "tables": 0, "cells": 0, "chunks": 1, "run": 1, "kind": "scan"}
{"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "elapsed_s": 9.928043300002173, "physical_pages": 1, "per_page_s": 9.928043300002173, "peak_rss_bytes": 534671360, "tables": 0, "cells": 0, "chunks": 2, "run": 1, "kind": "scan"}
{"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "elapsed_s": 7.742745700001251, "physical_pages": 1, "per_page_s": 7.742745700001251, "peak_rss_bytes": 462450688, "tables": 0, "cells": 0, "chunks": 1, "run": 1, "kind": "scan"}
{"run": 1, "documents": 16, "elapsed_s": 124.1796383999972, "doc_p50_s": 0.8574513500007015, "doc_p95_s": 32.6145908999988, "max_peak_rss_bytes": 773087232, "pdf_pages": 788, "by_kind": {"html_filing": {"documents": 10, "doc_p50_s": 0.30567989999872225, "doc_p95_s": 1.3126690300014157, "max_peak_rss_bytes": 112881664, "per_page_p50_s": null, "per_page_p95_s": null}, "native_pdf": {"documents": 3, "doc_p50_s": 30.57269499999893, "doc_p95_s": 37.92352023999847, "max_peak_rss_bytes": 773087232, "per_page_p50_s": 0.11196612312138271, "per_page_p95_s": 0.20361217524919445}, "scan": {"documents": 3, "doc_p50_s": 7.742745700001251, "doc_p95_s": 9.709513540002082, "max_peak_rss_bytes": 534671360, "per_page_p50_s": 7.742745700001251, "per_page_p95_s": 9.709513540002082}}}
{"path": "backend/var/samples/html/aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "elapsed_s": 0.21120700000028592, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37797888, "tables": 62, "cells": 13536, "chunks": 664, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html/baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "elapsed_s": 0.7359070999991673, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 70963200, "tables": 84, "cells": 19313, "chunks": 1275, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html/jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "elapsed_s": 1.7364090000010037, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 113651712, "tables": 679, "cells": 124761, "chunks": 5268, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html/msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "elapsed_s": 0.6797455000014452, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 73048064, "tables": 83, "cells": 21811, "chunks": 1046, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html/tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "elapsed_s": 0.3587195000000065, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45121536, "tables": 86, "cells": 28821, "chunks": 1123, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "elapsed_s": 0.27434980000180076, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 41496576, "tables": 92, "cells": 15669, "chunks": 900, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "elapsed_s": 1.221173000001727, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 89866240, "tables": 493, "cells": 68532, "chunks": 4971, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/meta-2024.htm", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "elapsed_s": 0.341337999998359, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45895680, "tables": 71, "cells": 16995, "chunks": 1077, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/wmt-2025.htm", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "elapsed_s": 0.3257508000024245, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 43642880, "tables": 110, "cells": 22938, "chunks": 1069, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/cost-2025.htm", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "elapsed_s": 0.2021588999996311, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37257216, "tables": 61, "cells": 13656, "chunks": 697, "run": 2, "kind": "html_filing"}
{"path": "backend/var/samples/a-share/000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "elapsed_s": 28.034932400001708, "physical_pages": 296, "per_page_s": 0.09471260945946523, "peak_rss_bytes": 88330240, "tables": 415, "cells": 53501, "chunks": 3427, "run": 2, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/600519-annual.pdf", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "elapsed_s": 35.0005342000004, "physical_pages": 143, "per_page_s": 0.24475898041958324, "peak_rss_bytes": 121905152, "tables": 367, "cells": 59202, "chunks": 3424, "run": 2, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/601318-annual.pdf", "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "elapsed_s": 37.04132910000044, "physical_pages": 346, "per_page_s": 0.10705586445086832, "peak_rss_bytes": 772251648, "tables": 185, "cells": 46315, "chunks": 2840, "run": 2, "kind": "native_pdf"}
{"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "elapsed_s": 7.4227370000007795, "physical_pages": 1, "per_page_s": 7.4227370000007795, "peak_rss_bytes": 462921728, "tables": 0, "cells": 0, "chunks": 1, "run": 2, "kind": "scan"}
{"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "elapsed_s": 9.172724899999594, "physical_pages": 1, "per_page_s": 9.172724899999594, "peak_rss_bytes": 538824704, "tables": 0, "cells": 0, "chunks": 2, "run": 2, "kind": "scan"}
{"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "elapsed_s": 8.37270669999998, "physical_pages": 1, "per_page_s": 8.37270669999998, "peak_rss_bytes": 462843904, "tables": 0, "cells": 0, "chunks": 1, "run": 2, "kind": "scan"}
{"run": 2, "documents": 16, "elapsed_s": 131.13172290000875, "doc_p50_s": 0.9785400500004471, "doc_p95_s": 35.51073292500041, "max_peak_rss_bytes": 772251648, "pdf_pages": 788, "by_kind": {"html_filing": {"documents": 10, "doc_p50_s": 0.35002874999918276, "doc_p95_s": 1.5045528000013286, "max_peak_rss_bytes": 113651712, "per_page_p50_s": null, "per_page_p95_s": null}, "native_pdf": {"documents": 3, "doc_p50_s": 35.0005342000004, "doc_p95_s": 36.837249610000434, "max_peak_rss_bytes": 772251648, "per_page_p50_s": 0.10705586445086832, "per_page_p95_s": 0.23098866882271174}, "scan": {"documents": 3, "doc_p50_s": 8.37270669999998, "doc_p95_s": 9.092723079999633, "max_peak_rss_bytes": 538824704, "per_page_p50_s": 8.37270669999998, "per_page_p95_s": 9.092723079999633}}}
{"path": "backend/var/samples/html/aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "elapsed_s": 0.20655929999702494, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37593088, "tables": 62, "cells": 13536, "chunks": 664, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html/baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "elapsed_s": 0.7391238000018348, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 70889472, "tables": 84, "cells": 19313, "chunks": 1275, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html/jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "elapsed_s": 1.871190399997431, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 113709056, "tables": 679, "cells": 124761, "chunks": 5268, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html/msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "elapsed_s": 0.6767694000009215, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 72814592, "tables": 83, "cells": 21811, "chunks": 1046, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html/tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "elapsed_s": 0.35934879999695113, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 46026752, "tables": 86, "cells": 28821, "chunks": 1123, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "elapsed_s": 0.2723974000000453, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 41005056, "tables": 92, "cells": 15669, "chunks": 900, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/html-new/gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "elapsed_s": 1.212844400000904, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 89948160, "tables": 493, "cells": 68532, "chunks": 4971, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/meta-2024.htm", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "elapsed_s": 0.32785750000039116, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 45690880, "tables": 71, "cells": 16995, "chunks": 1077, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/wmt-2025.htm", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "elapsed_s": 0.32263030000103754, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 44720128, "tables": 110, "cells": 22938, "chunks": 1069, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/p1-unseen/cost-2025.htm", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "elapsed_s": 0.1949568999989424, "physical_pages": null, "per_page_s": null, "peak_rss_bytes": 37216256, "tables": 61, "cells": 13656, "chunks": 697, "run": 3, "kind": "html_filing"}
{"path": "backend/var/samples/a-share/000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "elapsed_s": 27.126713699999527, "physical_pages": 296, "per_page_s": 0.09164430304053894, "peak_rss_bytes": 88485888, "tables": 415, "cells": 53501, "chunks": 3427, "run": 3, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/600519-annual.pdf", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "elapsed_s": 35.526290800000424, "physical_pages": 143, "per_page_s": 0.24843560000000298, "peak_rss_bytes": 122982400, "tables": 367, "cells": 59202, "chunks": 3424, "run": 3, "kind": "native_pdf"}
{"path": "backend/var/samples/a-share/601318-annual.pdf", "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "elapsed_s": 37.229608499997994, "physical_pages": 346, "per_page_s": 0.1076000245664682, "peak_rss_bytes": 772734976, "tables": 185, "cells": 46315, "chunks": 2840, "run": 3, "kind": "native_pdf"}
{"path": "backend/var/p1-review/000001-scan.pdf", "sha256": "f9f36c1f64bc3e793a2bb70d9f3c29c5e25149e82672204b8b9497c5e5633e0e", "elapsed_s": 7.202604400001292, "physical_pages": 1, "per_page_s": 7.202604400001292, "peak_rss_bytes": 463233024, "tables": 0, "cells": 0, "chunks": 1, "run": 3, "kind": "scan"}
{"path": "backend/var/p1-review/600519-scan.pdf", "sha256": "e97780fe2c12e8f2fe8dbe8ef66d8487ea4e4c1c3c24bf485444faf56d9cdd39", "elapsed_s": 9.808312000001024, "physical_pages": 1, "per_page_s": 9.808312000001024, "peak_rss_bytes": 535470080, "tables": 0, "cells": 0, "chunks": 2, "run": 3, "kind": "scan"}
{"path": "backend/var/p1-review/601318-scan.pdf", "sha256": "f4976a80859e7ddc7a31b9c3e800d9e69ea330022dddf6e8493bf193313cfbca", "elapsed_s": 8.162326700003177, "physical_pages": 1, "per_page_s": 8.162326700003177, "peak_rss_bytes": 461778944, "tables": 0, "cells": 0, "chunks": 1, "run": 3, "kind": "scan"}
{"run": 3, "documents": 16, "elapsed_s": 131.23953429999892, "doc_p50_s": 0.9759841000013694, "doc_p95_s": 35.95212022499982, "max_peak_rss_bytes": 772734976, "pdf_pages": 788, "by_kind": {"html_filing": {"documents": 10, "doc_p50_s": 0.34360314999867114, "doc_p95_s": 1.5749346999989933, "max_peak_rss_bytes": 113709056, "per_page_p50_s": null, "per_page_p95_s": null}, "native_pdf": {"documents": 3, "doc_p50_s": 35.526290800000424, "doc_p95_s": 37.05927672999824, "max_peak_rss_bytes": 772734976, "per_page_p50_s": 0.1076000245664682, "per_page_p95_s": 0.23435204245664948}, "scan": {"documents": 3, "doc_p50_s": 8.162326700003177, "doc_p95_s": 9.64371347000124, "max_peak_rss_bytes": 535470080, "per_page_p50_s": 8.162326700003177, "per_page_p95_s": 9.64371347000124}}}
```

<a id="run-086"></a>

## 最终候选 C-v6：运行台账整理、全部stdout无损分卷与还原校验

- 开始时间（UTC）：`2026-09-30T11:00:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/update_report.py`
- 退出码：`0`

```text
{"original_report_sha256": "87269f0f8936be797b2d5cc439c4dfcd3d215cb351f9e1cad2c93fcb7659d7e1", "raw_runs": 85, "stdout_parts": 4, "restored_stdout_hashes": "all matched", "report_bytes": 903631, "max_part_bytes": 1483693}

```

<a id="run-087"></a>

## 最终候选 C-v6：最终证据hash、JSON、P1链接、文件大小与diff自检

- 开始时间（UTC）：`2026-09-30T11:00:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_closure_artifacts.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "archived_runs": 85, "all_stdout_sha256": "matched", "original_backup": "matched", "added_files_under_2MiB": "PASS", "new_json_decode": "PASS", "p1_local_links": "PASS", "git_diff_check": "PASS", "phase_status": "awaiting_human_review"}

```

<a id="run-088"></a>

## 最终候选 C-v6：索引与分卷解码说明更新后的文档交付自检

- 开始时间（UTC）：`2026-09-30T11:03:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_closure_artifacts.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "archived_runs": 85, "all_stdout_sha256": "matched", "original_backup": "matched", "added_files_under_2MiB": "PASS", "new_json_decode": "PASS", "p1_local_links": "PASS", "git_diff_check": "PASS", "phase_status": "awaiting_human_review"}

```

<a id="run-089"></a>

## 最终候选 C-v6：用户确认40表人工标签，绑定冻结候选hash并保留确认前状态

- 开始时间（UTC）：`2026-09-30T12:59:15+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/record_human_approval.py`
- 退出码：`0`

```text
{"approval_path": "backend/tests/fixtures/p1/pdf-review-approval-v1.json", "approval_sha256": "e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3", "candidate_sha256": "040c5592d34d5ceb5a261c962b6efc088d97aa84f6486b86dda01d551d9c7023", "production_candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "confirmed_at": "2026-09-30T12:59:16+00:00", "label_counts": {"healthy": 20, "fragmented": 20}, "candidate_unchanged": true, "confirmation_text": "确认 完成p1整体的关闭"}

```

<a id="run-090"></a>

## 最终候选 C-v6：人工确认后全部核心退出门复验（固定原分母）

- 开始时间（UTC）：`2026-09-30T12:59:17+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p1_core_eval.py`
- 退出码：`0`

```text
{"key": "aapl", "split": "development", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 22, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [3, 3], "other_multi_header": [37, 40], "tables": 62}
{"key": "baba", "split": "development", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [15, 15], "other_multi_header": [47, 47], "tables": 84}
{"key": "jpm", "split": "development", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 332, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 328, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 337, "actual": "cash_flow", "found": true}], "classified_header": [27, 28], "other_multi_header": [236, 237], "tables": 679}
{"key": "msft", "split": "development", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 25, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 57], "tables": 83}
{"key": "tsla", "split": "development", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 22, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 23, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 26, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [57, 58], "tables": 86}
{"key": "amzn", "split": "development", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 37, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 35, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 34, "actual": "cash_flow", "found": true}], "classified_header": [5, 6], "other_multi_header": [45, 45], "tables": 92}
{"key": "gs", "split": "development", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 235, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 232, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 239, "actual": "cash_flow", "found": true}], "classified_header": [13, 13], "other_multi_header": [195, 196], "tables": 493}
{"key": "meta-2024", "split": "holdout", "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 24, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 25, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 28, "actual": "cash_flow", "found": true}], "classified_header": [6, 6], "other_multi_header": [45, 47], "tables": 71}
{"key": "wmt-2025", "split": "holdout", "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 51, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 49, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 53, "actual": "cash_flow", "found": true}], "classified_header": [5, 5], "other_multi_header": [55, 55], "tables": 110}
{"key": "cost-2025", "split": "holdout", "sha256": "9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00", "statements": [3, 3], "locations": [{"expected": "balance_sheet", "ordinal": 28, "actual": "balance_sheet", "found": true}, {"expected": "income_statement", "ordinal": 26, "actual": "income_statement", "found": true}, {"expected": "cash_flow", "ordinal": 30, "actual": "cash_flow", "found": true}], "classified_header": [4, 4], "other_multi_header": [37, 38], "tables": 61}
{"case": "pdf-01", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-02", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-03", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-04", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-05", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-06", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-07", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-08", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-09", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-10", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-11", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-12", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-13", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-14", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-15", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-16", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-17", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-18", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-19", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-20", "label": "healthy", "human_reviewed": true, "rejected": false, "reasons": [], "source_fragments": []}
{"case": "pdf-21", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 32, "word": "Program", "bbox": [105.02099609375, 63.27000045776367, 139.52699279785156, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "contractual", "bbox": [110.82598114013672, 80.0250015258789, 154.844970703125, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 32, "word": "requirements,", "bbox": [179.0009765625, 80.0250015258789, 234.0179443359375, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2]]}]}
{"case": "pdf-22", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 33, "word": "Other", "bbox": [87.02999877929688, 63.27000045776367, 109.53899383544922, 75.45600128173828], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 33, "word": "Contingencies", "bbox": [112.0409927368164, 63.27000045776367, 169.0649871826172, 75.45600128173828], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 33, "word": "proceedings", "bbox": [213.99298095703125, 80.0250015258789, 263.0159606933594, 92.39100646972656], "cells": [[1, 2], [1, 3], [1, 4], [2, 2], [2, 3], [2, 4]]}]}
{"case": "pdf-23", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 34, "word": "Financial", "bbox": [83.5199966430664, 45.269996643066406, 122.53498840332031, 57.66299819946289], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 34, "word": "Statements", "bbox": [125.0369873046875, 45.269996643066406, 173.54696655273438, 57.66299819946289], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 34, "word": "Supplementary", "bbox": [194.55294799804688, 45.269996643066406, 259.5689392089844, 57.66299819946289], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-24", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 35, "word": "(In", "bbox": [114.92097473144531, 75.82498931884766, 125.4239730834961, 88.19099426269531], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 35, "word": "millions,", "bbox": [127.92597198486328, 75.82498931884766, 160.4249725341797, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 35, "word": "reﬂected", "bbox": [307.98895263671875, 75.82498931884766, 342.50396728515625, 88.19099426269531], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-25", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [146.0660400390625, 114.04000854492188, 187.4100341796875, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "2025", "bbox": [164.5140380859375, 122.84001159667969, 182.3060302734375, 133.8560028076172], "cells": [[0, 2], [0, 3], [1, 2], [1, 3], [2, 2], [2, 3]]}, {"reason": "source_word_fragment", "page": 37, "word": "September", "bbox": [319.11053466796875, 114.04000854492188, 360.45452880859375, 125.0560073852539], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-26", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 38, "word": "(gains)/", "bbox": [91.0, 55.77499771118164, 121.00599670410156, 68.14099884033203], "cells": [[0, 1], [0, 2], [1, 1], [1, 2], [2, 1], [2, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "realized", "bbox": [91.0, 75.57499694824219, 122.50899505615234, 87.94100189208984], "cells": [[2, 1], [2, 2], [3, 1], [3, 2], [4, 1], [4, 2]]}, {"reason": "source_word_fragment", "page": 38, "word": "included", "bbox": [91.0, 95.375, 124.5159912109375, 107.74100494384766], "cells": [[4, 1], [4, 2], [5, 1], [5, 2], [6, 1], [6, 2]]}]}
{"case": "pdf-27", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 39, "word": "millions,", "bbox": [147.1814727783203, 75.82498931884766, 179.6804656982422, 88.19099426269531], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 39, "word": "number", "bbox": [211.19845581054688, 75.82498931884766, 241.70843505859375, 88.19099426269531], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 39, "word": "September", "bbox": [208.80087280273438, 100.24000549316406, 250.14486694335938, 111.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}, {"reason": "source_word_fragment", "page": 40, "word": "additional", "bbox": [73.0, 45.875003814697266, 111.51998901367188, 58.241004943847656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "$0.00001", "bbox": [104.01399230957031, 55.77500534057617, 141.54397583007812, 68.14100646972656], "cells": [[68, 0], [68, 1], [69, 0], [69, 1], [70, 0], [70, 1]]}, {"reason": "source_word_fragment", "page": 40, "word": "50,400,000", "bbox": [99.51399230957031, 65.67500305175781, 144.5499725341797, 78.04100799560547], "cells": [[69, 0], [69, 1], [70, 0], [70, 1], [71, 0], [71, 1]]}]}
{"case": "pdf-28", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [144.8150634765625, 114.04000854492188, 186.1590576171875, 125.0560073852539], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [317.02557373046875, 114.04000854492188, 358.36956787109375, 125.0560073852539], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 41, "word": "September", "bbox": [489.2361145019531, 114.04000854492188, 530.5801391601562, 125.0560073852539], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}]}
{"case": "pdf-29", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 42, "word": "(11,452)", "bbox": [337.4962158203125, 104.47500610351562, 371.0122375488281, 116.84101104736328], "cells": [[5, 1], [5, 2], [6, 1], [6, 2], [7, 1], [7, 2]]}, {"reason": "source_word_fragment", "page": 42, "word": "Consolidated", "bbox": [292.7475280761719, 326.324951171875, 345.271484375, 338.6909484863281], "cells": [[26, 1], [26, 2], [27, 1], [27, 2]]}]}
{"case": "pdf-30", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 43, "word": "Years", "bbox": [321.0332946777344, 95.44000244140625, 342.8252868652344, 106.45600128173828], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [145.2667999267578, 109.24000549316406, 186.6107940673828, 120.2560043334961], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 43, "word": "September", "bbox": [317.477294921875, 109.24000549316406, 358.8212890625, 120.2560043334961], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"case": "pdf-31", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 44, "word": "Financing", "bbox": [46.0, 189.6375274658203, 82.84750366210938, 201.3165283203125], "cells": [[16, 0], [17, 0], [18, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Increase/", "bbox": [46.0, 475.3876647949219, 80.96049499511719, 487.0666809082031], "cells": [[50, 0], [51, 0], [52, 0]]}, {"reason": "source_word_fragment", "page": 44, "word": "Cash,", "bbox": [46.0, 545.8375854492188, 68.2020034790039, 557.5166015625], "cells": [[58, 0], [59, 0], [60, 0]]}]}
{"case": "pdf-32", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 45, "word": "Notes", "bbox": [211.98150634765625, 65.06999969482422, 236.98348999023438, 77.46299743652344], "cells": [[0, 2], [0, 3], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 45, "word": "Financial", "bbox": [309.9914855957031, 65.06999969482422, 349.0065002441406, 77.46299743652344], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 45, "word": "Statements", "bbox": [351.5085144042969, 65.06999969482422, 400.0185241699219, 77.46299743652344], "cells": [[0, 5], [0, 6], [1, 5], [1, 6]]}]}
{"case": "pdf-33", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 46, "word": "Instruments", "bbox": [90.5219955444336, 63.27000045776367, 142.0289764404297, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "presents", "bbox": [104.0219955444336, 80.0250015258789, 138.5369873046875, 92.39100646972656], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 46, "word": "derivative", "bbox": [141.0389862060547, 80.0250015258789, 179.5499725341797, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}]}
{"case": "pdf-34", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 47, "word": "disaggregated", "bbox": [152.0189971923828, 57.22500228881836, 209.05197143554688, 69.59100341796875], "cells": [[0, 1], [0, 2], [0, 3], [0, 4]]}, {"reason": "source_word_fragment", "page": 47, "word": "net", "bbox": [211.9229736328125, 57.22500228881836, 224.43296813964844, 69.59100341796875], "cells": [[0, 4], [0, 5]]}, {"reason": "source_word_fragment", "page": 47, "word": "well", "bbox": [266.0579833984375, 57.22500228881836, 281.5559387207031, 69.59100341796875], "cells": [[0, 6], [0, 7]]}]}
{"case": "pdf-35", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 50, "word": "Treasury", "bbox": [52.0, 67.60000610351562, 83.55999755859375, 78.59200286865234], "cells": [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 76.40000915527344, 85.78399658203125, 87.39200592041016], "cells": [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0], [3, 1]]}, {"reason": "source_word_fragment", "page": 50, "word": "securities", "bbox": [52.0, 106.80001831054688, 85.78399658203125, 117.7920150756836], "cells": [[5, 0], [5, 1], [6, 0], [6, 1], [7, 0], [7, 1]]}]}
{"case": "pdf-36", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 51, "word": "of", "bbox": [176.87698364257812, 60.22500228881836, 184.3829803466797, 72.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 51, "word": "Company’s", "bbox": [202.61697387695312, 60.22500228881836, 247.62596130371094, 72.59100341796875], "cells": [[0, 2], [0, 3]]}, {"reason": "source_word_fragment", "page": 51, "word": "debt", "bbox": [346.7430114746094, 60.22500228881836, 364.25701904296875, 72.59100341796875], "cells": [[0, 4], [0, 5]]}]}
{"case": "pdf-37", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 52, "word": "amounts", "bbox": [98.864990234375, 63.22500228881836, 133.37998962402344, 75.59100341796875], "cells": [[0, 0], [0, 1]]}, {"reason": "source_word_fragment", "page": 52, "word": "Company’s", "bbox": [163.65597534179688, 63.22500228881836, 208.6649627685547, 75.59100341796875], "cells": [[0, 1], [0, 2]]}, {"reason": "source_word_fragment", "page": 52, "word": "outstanding", "bbox": [212.0849609375, 63.22500228881836, 258.6149597167969, 75.59100341796875], "cells": [[0, 2], [0, 3]]}]}
{"case": "pdf-38", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 53, "word": "Consolidated", "bbox": [82.51199340820312, 63.27000045776367, 139.51797485351562, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 53, "word": "Financial", "bbox": [142.0199737548828, 63.27000045776367, 181.03494262695312, 75.66300201416016], "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]]}, {"reason": "source_word_fragment", "page": 53, "word": "Details", "bbox": [229.544921875, 63.27000045776367, 259.055908203125, 75.66300201416016], "cells": [[0, 3], [0, 4], [1, 3], [1, 4]]}]}
{"case": "pdf-39", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 62, "word": "principal", "bbox": [88.52399444580078, 34.42499923706055, 122.03099060058594, 46.79100036621094], "cells": [[0, 1], [0, 2], [1, 1], [1, 2]]}, {"reason": "source_word_fragment", "page": 62, "word": "millions):", "bbox": [446.1750793457031, 34.42499923706055, 481.6710510253906, 46.79100036621094], "cells": [[0, 4], [0, 5], [1, 4], [1, 5]]}, {"reason": "source_word_fragment", "page": 62, "word": "term", "bbox": [86.50899505615234, 138.17498779296875, 104.50899505615234, 150.54098510742188], "cells": [[13, 0], [13, 1], [14, 0], [14, 1], [15, 0], [15, 1]]}]}
{"case": "pdf-40", "label": "fragmented", "human_reviewed": true, "rejected": true, "reasons": ["numeric_ratio_below_0.15", "source_word_fragment"], "source_fragments": [{"reason": "source_word_fragment", "page": 63, "word": "Common", "bbox": [88.51499938964844, 63.27000045776367, 127.51200103759766, 75.66300201416016], "cells": [[0, 0], [0, 1], [1, 0], [1, 1]]}, {"reason": "source_word_fragment", "page": 63, "word": "changes", "bbox": [165.5549774169922, 80.0250015258789, 199.57496643066406, 92.39100646972656], "cells": [[1, 1], [1, 2], [2, 1], [2, 2], [3, 1], [3, 2]]}, {"reason": "source_word_fragment", "page": 63, "word": "shares", "bbox": [211.58096313476562, 80.0250015258789, 238.58995056152344, 92.39100646972656], "cells": [[1, 2], [1, 3], [2, 2], [2, 3], [3, 2], [3, 3]]}]}
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "manifest_sha256": "e135f5053e15317c365eeb3d987ccd3d7993ec91ebb2ed4569f7495fada19058", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "split_metrics": {"development": {"statements": [21, 21], "classified_header": [73, 75], "other_multi_header": [674, 680]}, "holdout": {"statements": [9, 9], "classified_header": [15, 15], "other_multi_header": [137, 140]}}, "holdout_documents": [3, 13], "pdf_healthy_rejection": [0, 20], "pdf_fragment_recall": [20, 20], "human_review": "confirmed", "failures": [], "status": "passed"}

```

<a id="run-091"></a>

## 最终候选 C-v6：人工确认后整体关闭证据、冻结环境和阶段状态自检

- 开始时间（UTC）：`2026-09-30T13:06:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_p1_closed.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "approval_sha256": "e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3", "human_review": "confirmed", "core_status": "passed", "phase_status": "closed", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "pdf_fragment_recall": [20, 20], "pdf_healthy_rejection": [0, 20], "frozen_environment": "matched", "performance_signatures": "matched across 3 runs", "archived_stdout_hashes": "all matched", "document_statuses": "all closed", "ledger_records_checked": 90, "json_links_file_sizes_diff": "PASS"}

```

<a id="run-092"></a>

## 最终候选 C-v6：架构现状与全部关闭文档同步后的最终自检

- 开始时间（UTC）：`2026-09-30T13:08:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p1-review/verify_p1_closed.py`
- 退出码：`0`

```text
{"candidate_sha256": "00624191713e4cf5bb6adca2a4c336edf7c68670af1e994da9c8a906cbda64c1", "approval_sha256": "e7a54bede8eb43c55a382cd63b99d064ec93c82394f27a8760c76f7ebe1ecde3", "human_review": "confirmed", "core_status": "passed", "phase_status": "closed", "metrics": {"statements": [30, 30], "classified_header": [88, 90], "other_multi_header": [811, 820]}, "pdf_fragment_recall": [20, 20], "pdf_healthy_rejection": [0, 20], "frozen_environment": "matched", "performance_signatures": "matched across 3 runs", "archived_stdout_hashes": "all matched", "document_statuses": "all closed", "ledger_records_checked": 91, "json_links_file_sizes_diff": "PASS"}

```
