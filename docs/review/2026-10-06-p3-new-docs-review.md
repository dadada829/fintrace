# P3 新增文档审查与修正（2026-10-06）

本轮覆盖新出现的 [D2/D3 拍板清单](../implementation/2026-10-06-p3-d2-d3-decision-checklist.md)、
[独立实例 G1 执行记录](../implementation/2026-10-06-p3-eval-instance-bootstrap.md)、
[Task 0 协议草案](../implementation/2026-10-06-p3-task0-protocol-gates-draft.md)，并同步
ADR-0031、冻结启动检查单及三个索引。确认 10 项文档问题并完成范围内修正。

代码基线 `8886601f5c7b7add7d0ed11f014b8dfd2944859f`；工作树原有修改先记录
hash。D2/D3 的采纳状态依据两份文档已有拍板记载，本轮不新增用户决策；实验门与新
策略仍待采纳。历史执行记录原文及原始日志保持，校正在其末尾另列。

## 发现与修复

位置指本轮 [原稿快照](2026-10-06-p3-new-docs-review-evidence/baseline.json) 中的章节；
精确原行号、内容差异与逐项回归见 [verification.json](2026-10-06-p3-new-docs-review-evidence/verification.json)。

| 编号 | 优先级 / 原位置 | 证据与影响 | 修正 | 验证 |
|---|---|---|---|---|
| ND-01 | P1 / `2026-10-06-p3-task0-protocol-gates-draft.md:3` | A/B 上游明确是提议，草案却把 Ceiling、Dev 晋升、Primary/BM25 等标成继承；“没有任何门生效”又否定既有采纳门 | 分清继承、沿用提议与新增提议；D2/D3 采纳不扩展到实验门 | 采纳边界与提议字段回归 |
| ND-02 | P1 / `2026-10-06-p3-task0-protocol-gates-draft.md:69` | config 三类模型 timeout 均 60 s；草案的 2/3/5 s 来自健康检查；默认值被误称冻结值 | 分开默认、生效与候选冻结配置，登记重试/退避/剩余 deadline | 从 YAML 读取真实值对照正文 |
| ND-03 | P1 / `2026-10-06-p3-task0-protocol-gates-draft.md:146` | JSON 缺实际切片/适用分母、nDCG、统计方法、校准方法/目标/通过线、负例及 producer 容差；批准草案就闭合会静默漏门 | 增加必填配置；策略与后续数据 hash 分阶段验证；null/draft 明确阻断 | JSON 解析、必填覆盖与草案不可运行判定 |
| ND-04 | P1 / `2026-10-06-p3-task0-protocol-gates-draft.md:68` | 只有 300 s 请求 deadline，没有 lexical/whole-retrieval p95 绝对上限及负载/分位算法；无法执行 E 门 | 两项 p95 和负载/算法显式待填，冻结前不得裁决；三轮逐轮判断，失败保留分母 | 不以 deadline 替代 p95；缺项阻断 |
| ND-05 | P1 / `2026-10-06-p3-eval-instance-bootstrap.md:86` | “消费前所有摄入/标注不得启动”阻止制作 Gold；runner 首读 Gold 又未与准备和评分区分；工程取得 hash 可能读取正文 | 独立准备、正式候选、隔离评分三阶段；消费先持久化，Gold 仅用于后评分；hash 由独立入口提供 | 分阶段访问/消费规则与历史追加校正 |
| ND-06 | P2 / `2026-10-06-p3-task0-protocol-gates-draft.md:93` | `git show 695b5c3` 为 v3 806 条旧退出记录；v5 810 条退出归档实际是 `66537ed` | 绑定 v5 归档提交、manifest hash，仍要求 approval/integrity/消费与实际生产快照 | Git 对照与 P2 v5 manifest hash 核验 |
| ND-07 | P2 / `2026-10-06-p3-freeze-bootstrap.md:3` | 已拍板/未采纳、G1 已做/执行未开始、草案已起草/起草人未定、11/12 脚本并存；“G0～G2 未开始”含已完成 G1 | 同步当前状态并区分历史时点；新三份文档加入实现索引 | 当前状态、库存与本地链接检查 |
| ND-08 | P2 / `2026-10-06-p3-eval-instance-bootstrap.md:47` | blocks 索引实际由 FTS 日志证明，实例门未检查它；READ ONLY 实测唯一登记角色为超级用户，G1 不证明只读/封存权限 | 校正证据引用，明确 schema、数据、权限三类就绪边界；角色仍列未完成 | 原日志项目对照、实时元数据与角色核验 |
| ND-09 | P2 / `2026-10-06-p3-d2-d3-decision-checklist.md:40` | 固定六份只适用于 30 份目标；增加到 31 份时 6/31 <20% | 明确 ceil(20% × 去重 roster 总文档数)，分母含已见 P2；扩容重新核算 | 30→6、31→7 算术边界 |
| ND-10 | P2 / `2026-10-06-p3-task0-protocol-gates-draft.md:105` | 无条件要求 winner 配对门可能把 BM25 不晋升误当 P3 无法验收，或在 Holdout 重用 Dev 收益门重选 | BM25 配对门仅用于 Dev 已晋升候选；未晋升时冻结 baseline 走全部绝对门，不在 Holdout 选参数 | 条件适用与净胜门配置核验 |

## 核验结果与证据

- [只读探针](2026-10-06-p3-new-docs-review-evidence/probe.py) 实跑退出 0；
  [结果](2026-10-06-p3-new-docs-review-evidence/probe-final-result.json)确认显式的三种 DSN
  指向同一登记评测目标，事务 `READ ONLY`，PG 16.15、P3 revision 在位；
  documents/blocks/chunks/facts/chunk_embeddings 各 0，三项 P3 列及索引存在。
  唯一登记 `fintrace_eval` 角色 `rolsuper=true`，权限隔离尚未完成。
- 原 G1/FTS 日志分别 10/10、15/15；本轮只读取历史日志与实时元数据，未重复写入型
  FTS 测试，不把这些历史数字称为本轮业务评测成绩。
- [文档回归与保护校验](2026-10-06-p3-new-docs-review-evidence/verify.py)及
  [结果](2026-10-06-p3-new-docs-review-evidence/verification.json)：10/10 项文档回归通过；9 份 Markdown 的 134 个本地链接无断链、围栏完整；
  两个证据脚本 Ruff lint/format 通过。1069 个基线文件中，仅 8 个获授权文档改变，
  1061 个保护文件及 8 份原稿快照保持；历史执行正文逐字节保留。
  草案的 19 项策略值仍待填写，完整性检查明确拒绝正式运行。

复跑入口（仓库根目录 PowerShell；只读数据库探针需本机 git 忽略的实例 env）：

```powershell
& backend/.venv/Scripts/python.exe docs/review/2026-10-06-p3-new-docs-review-evidence/probe.py
& backend/.venv/Scripts/python.exe docs/review/2026-10-06-p3-new-docs-review-evidence/verify.py
```

## 剩余边界

文档缺陷已修正；Task 0 仍有明确待定策略，不能据此称 protocol/gates 已冻结。
独立空库 G1 可用，roster/split/Gold、角色隔离、私有 Holdout、生产产物、正式工具、
备份恢复与候选评测尚未完成。本轮不修改生产代码或探针、P2 历史产物、ROADMAP/TODO，
不写库、不调用模型、不消费 Holdout、不 commit / push；纯文档改动不重跑全套业务测试。
