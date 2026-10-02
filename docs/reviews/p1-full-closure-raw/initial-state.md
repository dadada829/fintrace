# 2026-09-30 P1 整体关闭续做

承接[代码验收记录](./2026-09-30-p1-code-acceptance.md)。用户已授权补齐 P1 整体退出标准，允许实现和修复；尚未授权 commit/push。初始候选为 `8ca3257` 加上一轮未提交的四项代码修复，本轮不改写上一轮现场记录。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-30 | `8ca3257` + P1 已验收代码修复 | 按 ROADMAP P1/ADR-0015/ADR-0027 继续整体关闭 | 进行中；人工真值与未见 holdout 不从自动输出冒充 |

## 关闭清单

| 门 | 状态 | 本轮工作 |
|---|---|---|
| `p1-core-v1` / 文档级 holdout | 待完成 | 固定来源/hash/标注，独立未见文档仅用于冻结后的最终验收 |
| 三大表定位 / 两类表头 | 待完成 | 按 manifest 预期分母输出逐文档结果，不复用历史百分比 |
| 完整 PDF / 来源 / 幂等 | 待本轮候选复验 | 同源完整质量门和全量数据库回读 |
| 健康/碎裂 PDF 真值各至少 20 表 | 待人审确认 | 原页渲染和候选标注；未经人审确认不得标人工真值已通过 |
| HTTP / OCR / 恢复 / SSE | 待实现 | 按已有 ADR-0015 落地最小摄取编排，不扩展为 P4 的动态 DAG |
| 性能 | 待完成 | 固定环境连续三轮，记录每页耗时与峰值内存 |

## 实施依据与边界

- 恢复遵循已采纳 ADR-0015：解析整份重跑，L1 与 chunks 同事务；embedding 以已落库记录为水位。
- 进度在 PostgreSQL 同事务保存，SSE 从数据库按事件 ID 重放；Redis 通知不作为唯一恢复状态。
- OCR 用 CPU RapidOCR 可选安装，不给原生文本 PDF 默认加 OCR；扫描页保留识别来源、坐标和显式降级提示。官方接口依据：[RapidOCR 安装](https://rapidai.github.io/RapidOCRDocs/main/install_usage/rapidocr/install/)、[使用与输出](https://rapidai.github.io/RapidOCRDocs/main/install_usage/rapidocr/usage/)。
- 新增功能首先做真实路径回归；人工 gold、holdout 和外部服务结果不以 mock 冒充。

## 原始命令与输出

以下由 `scripts/record_check.py` 追加，失败过程保留。最后按本轮最终候选统一收敛退出结论与复跑命令。

