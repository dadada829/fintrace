# P3 新版公开向量、运行绑定与负例前提

新版公开库的 67,842 个切片已全部覆盖真实向量。58,840 条从旧公开生产库严格复用并独立回读核验，另外 9,002 条由真实 API 生成；旧库完整指纹前后不变。160 题重新核对后 157 题绑定，42 个负例前提核验通过 37 个；公开绑定和负例的剩余业务门保持开放，本阶段尚未运行新版 202 请求。

| 项目 | 实测结果 |
|---|---|
| 实际目标 | CentOS `192.168.100.128:15432/fintrace_eval_20261011_v2` |
| 向量覆盖 | 67,842/67,842；模型 BAAI/bge-m3，1,024 维 |
| 严格复用 / 独立回读 | 58,840 / 58,840；失败 0；复用程序模型调用 0 |
| 真实 API 新生成 | 9,002；282 批、406,674 prompt tokens、重试 0 |
| 公开题目绑定 | 157/160；347 个原始来源单元，340 个匹配、93 个原页上下文 |
| 负例完整语料前提 | 37/42；独立语义复核 0 |
| 回归与静态检查 | 新增定向 27、当前工作树单元 2,893；失败/错误/跳过 0，排除 106 integration；Ruff、400 文件格式、250 源文件 mypy 通过 |

只使用旧公开库的登记只读角色读取向量，源/目标两侧都核对实际数据库、角色与只读事务。每条复用要求同原件 SHA、逐字相同的 UTF-8 输入、相同模型/维数/端点/配置及编码协议；不做近似文本匹配。同一输入有不同历史向量时不任意挑选，交给真实 API。写入采用批量独立事务，拒绝覆盖已有向量，并比较 PostgreSQL 实际存储文本。随后另一个工具回读新旧两库，逐条核对源文件、输入、模型、维数、向量摘要与两侧 chunk ID，全部 58,840 条通过。

旧/新客户端文件 SHA 不同，变化仅位于本次实际生产不调用的 `EmbeddingClient.reconfigure` 和 `init_embedding` 配置入口；剔除这两个入口后整个模块 AST 相同，编码、请求、响应解析及其余依赖未变。原向量生产收据与旧客户端 Git 原字节相互校验，六条真实公开向量用于错原件/文本/模型/维数/存储摘要及协议变化的拒绝回归。其余 API 生成程序保持原实现，只处理新库缺失向量；新的配置收据与兼容性证据一致。

原已批准 Gold 保持 `a5bd543fb0068151cd76815b9616c3be0f2ab10c4a782afa1d82506b3ec99de1`。新运行绑定包重新定位当前 UUID 与来源，不改变题目或缩小分母：茅台两条正文题与 Intel basic EPS 来源权威身份题仍未绑定，错误逐题保留。绑定程序真实退出 2 表示来源门未齐；编排仅在 160 分母和 `public_binding_incomplete` 收据有效时继续公开工程预验收，不把 2 改签为绑定通过。负例剩余五项仍为 2028 无证据请求的语义前提待确认，自动扫描不代签独立复核。

新语料完整指纹为 `6a394c0d112ddbbb1cf6eeb1e90d9b1f71c05b210d98156caffbbf82bda4661f`，绑定与负例两次各自前后核验一致。原公开库仍为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`；生产配方保持 `d58cf428d1fce942b4eb80a6a281424b6954459799661f41125f9d7316e8e084`。用户 13 个既有路径保持，实际生产工作树字节见[重摄入证据](./2026-10-11-p3-public-reingestion.md)，不以干净 HEAD 代替。未启动 VM、不改 SSH 或私有权限、不读取 Holdout 正文，P3 正式验收仍开放。

证据：[最终摘要](./2026-10-11-p3-public-vector-binding-evidence/summary.json)、[逐报告向量复用](./2026-10-11-p3-public-vector-binding-evidence/vector-reuse.json)、[独立审计](./2026-10-11-p3-public-vector-binding-evidence/vector-audit.json)、[实际 API](./2026-10-11-p3-public-vector-binding-evidence/embedding.json)、[题目绑定与缺口](./2026-10-11-p3-public-vector-binding-evidence/binding.json)、[负例前提](./2026-10-11-p3-public-vector-binding-evidence/negative-validation.json)、[原始数据索引](./2026-10-11-p3-public-vector-binding-evidence/raw-data-index.json)、[原始质量门索引](./2026-10-11-p3-public-vector-binding-evidence/raw-quality-index.json)、[实际工具源码](./2026-10-11-p3-public-vector-binding-evidence/executed-vector-tools.zip)、[文件摘要](./2026-10-11-p3-public-vector-binding-evidence/files.sha256.json)。大型原始映射按字节拆入六个 ZIP，清单记录偏移、原始 SHA 与大小，已逐文件复原验证，不截断原始证据。

下一阶段按新登记目标、当前完整候选与本次运行绑定重跑 160 正例 + 42 负例，独立记录真实交付和新语料前后指纹；旧交付重计分成绩仅保留历史参考。
