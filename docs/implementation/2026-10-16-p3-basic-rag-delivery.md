# P3 基础 RAG 交付与离线验证

本轮按[基础 RAG 优先交付修订](../evaluation/p3/basic-rag-delivery-revision-v1.md)完成基础模块的候选固定、完整已有数据回归和交付入口整理。新增付费模型调用 **0**，新增数据库连接 **0**，未运行新的在线 Train/Dev 或三轮全链。基础工程交付与原严格 P3 验收分别记录；本记录不签署正式 P3 关闭。

## 交付内容与使用边界

基础生产代码采用 `f9143d1` 的 121 份 app 文件，交付入口和候选冻结提交为 `42220cc`。实际文件和配置摘要见[候选清单](../evaluation/p3/basic-rag-candidate-v1/candidate.json)，候选 ID 为 `711b2f58ae3080aa080346232b551cb44ed7c940cf4fb936396ba9f6eba327d3`。

| 能力 | 当前交付行为 |
| --- | --- |
| 检索与排序 | 结构化优先；词法/向量召回、RRF、既有重排、同次排名与原文装载；保留原候选限额及分值含义 |
| 证据接口 | `POST /api/v1/retrieve` 返回 EvidenceBundle，包括文档范围、片段、定位、分值、状态、缺口及诊断；真实文档 UUID 必须属于目标库 |
| 数值 | 已确认事实和计算由确定性内核提供；原文支撑模型不生成财务答案数值 |
| 充分性 | 全局评分校准仍为空；文本或表格回落证据未取得适用校准时保守返回 insufficient。返回了相关片段，不表示文本问题已取得充分回答资格 |
| 故障与不足 | 歧义、冲突、未校准、超时、失败及回落有明确状态；本轮单元覆盖不冒称新的在线故障实测 |
| pro 实验 | 既有来源选择和资格回放保留，未成为基础请求的必经路径；未完成的全链接线单独封存 |

这是检索、来源追溯和安全出口的模块交付，不包含所有文本关系已被模型正确理解的承诺。配置和服务启动沿用仓库 README；本轮没有新启动 HTTP 服务或验证新部署环境。

## 完整离线验证结果

核验原封存清单和原始摘要后，使用同一批 **220 个公开输入×四路=880 份真实历史交付**；Train 540、Dev 340，保持全部适用分母。两套 Python 的回放均禁止建立网络连接；8 个输出文件逐字一致。

| 核验项目 | 实际结果 |
| --- | --- |
| 归档与运行文件 | 20 个旧分包、1,786 个归档成员、1,779 个运行文件逐项摘要一致 |
| 原件回读 | 24/24 公开原件重新读取，摘要匹配；未重建语料 |
| 交付完整性 | 880/880 交付通过当前外部 schema、文档范围、引文规范化及摘要检查；98,587 个片段、134,096 个定位元数据保持 |
| 数值与身份 | 192/192 答案槽、128/128 辅助事实匹配，核对期间、口径、币种、量纲、来源身份及计算输入 |
| 负例行为 | 240/240 状态符合，240/240 无数值答案 |
| 历史状态完整保留 | sufficient 192、insufficient 664、ambiguous 24；normal 436、degraded 444，含预登记回落/故障注入，不作为新的可靠性成绩 |
| 原校准结果复核 | 仅从原 Train 重算并与原冻结阈值一致，Dev 只验证；四路仍 0/4 通过，未登记生产阈值 |
| 已批准来源增补 | 两题、8 个 Train 窗口单独核对，6 个派生参考标签更正；原标签、分值及历史结果未改写 |
| pro 旧响应确定性回放 | 全 30 份保留：原 19 个有效结论不变、11 个编码恢复；4 个原模型错误支持仍由资格规则转未知，未计作基础校准通过 |

片段摘要核验不等于将所有字符重新对齐到原页，也不重新证明来源覆盖标签。提供了原件回读示例和命令，便于按片段检查原生 HTML 行/节点或 PDF 页；本轮示例从 Apple 原件对应行取回 4 个原生区域，新增模型调用 0。

## 版本差异与仍未覆盖的部分

旧批次生成源码归档为 230 文件；其 121 份 app 源码与当前基础候选比较，仅 `app/rag/query_analysis.py` 不同：忽略明确来源前缀中的报告年份，保留问句实际所问期间。完整解析回放发现 **7 道问句**的期间由旧 2024 年改为所问 2028 年，6 Train、1 Dev，单独列明，未调整标签迎合响应。

历史检索响应不能证明当前期间参数下的在线过滤、路由、候选和排序仍相同。[未定价补测草案](../evaluation/p3/basic-rag-candidate-v1/online-gaps-unpriced.json)列出这 7 题加 1 个正常控制，最多 8 请求，pro 0、零重试。实际平台单价、请求/响应 token 硬上限及整包费用上限未齐，状态为未授权、未执行，不自动启动，也不承诺固定金额。

FPR≤5%/TPR≥80%、词法 50ms、相对性能、可靠性、最终候选 P2 810 兼容、正式产物绑定及私有一次消费等仍按原协议单独跟踪，本轮未重新验收。13s 继续作为协议 v2 的报告目标。公开 Dev 已有历史工程暴露，不称未见泛化；未读取 Holdout。

## 可复现入口

在仓库根目录执行，`--output` 必须指向尚不存在的目录。以下只读取已封存的公开结果和原件缓存，不下载、不连接数据库、不调用模型：

```powershell
& '.\backend\var\p3-public-coverage-v1\venv\Scripts\python.exe' '.\scripts\p3_basic_rag_replay.py' --run 'D:\fintrace-engineering\backend\var\p3-public-calibration-measurement-v2' --binding 'D:\fintrace-engineering\backend\var\p3-public-rebuild-v4\binding' --source-root 'D:\fintrace-engineering' --output '.\backend\var\p3-basic-rag-replay-local'
```

回读第 000 份交付的首条证据、首个片段：

```powershell
& '.\backend\var\p3-public-coverage-v1\venv\Scripts\python.exe' '.\scripts\p3_basic_rag_replay.py' --run 'D:\fintrace-engineering\backend\var\p3-public-calibration-measurement-v2' --binding 'D:\fintrace-engineering\backend\var\p3-public-rebuild-v4\binding' --source-root 'D:\fintrace-engineering' --view-sample 0 --item-index 0 --fragment-index 0 --output '.\backend\var\p3-basic-rag-source-local'
```

原始 880 批次的恢复清单见[历史完整归档索引](2026-10-14-p3-accuracy-preaccept-evidence/calibration-measurement-v2-results-index.json)；原件缓存需要存在且摘要匹配。脚本不会用缺失文件的替代值继续。

## 实验保留与质量记录

[未完成 pro 接线实验包](2026-10-16-p3-basic-rag-evidence/unfinished-pro-integration-v1.zip)保存四处可反向还原的补丁、六个新增文件及初步质量日志；[包清单](2026-10-16-p3-basic-rag-evidence/unfinished-pro-integration-v1.json)绑定基线和逐项摘要。原额度已被本修订替代，包不是已验证的基础交付，也不自动恢复执行。

新增 13 项审计回归来自真实 Train 事实/计算交付，覆盖错数值、期间、身份和币种拒绝、归档漂移及网络阻断。Python 3.13、3.11 各 **252/252** 相关测试通过。正常提交钩子全量 **3,952/3,952** 单元通过，失败/错误/跳过 0；其中 31 项属于并行未跟踪的私有 checklist 测试，不纳入本提交，已跟踪阶段范围 **3,921** 项。Ruff 与 527 文件格式检查通过。离线执行身份为当前 `wyh30`，未冒称新的工程账号在线实测。

[独立审计](2026-10-16-p3-basic-rag-evidence/basic-rag-offline-audit.json)、[归档清单](2026-10-16-p3-basic-rag-evidence/basic-rag-results-index.json)封存两套完整回放、原件回读示例、质量 XML/日志及源码；2 个 ZIP 合计 **1,109,717 字节**，结果包 31 成员，源码包 175 文件与 `42220cc` 逐字一致，每片小于 2MiB，全部重新读取并核验摘要。原 880 批次和 pro 实测原件仍使用各自旧索引，不拼成新在线成绩。
