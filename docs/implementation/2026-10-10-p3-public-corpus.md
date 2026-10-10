# P3 公开语料生产摄入与绑定核验

24 份公开 Train/Dev 报告已生产入库并全部向量化。160 题均完成实库核对，其中 157/160 可以绑定；42 个负例请求的实库前提通过 37/42。当前存在明确缺口，正式 P3 验收未通过，也未启动私有 Holdout 候选消费。

| 项目 | 本次最终结果 |
|---|---|
| 报告 / 切分 | 24/24；Train 14 / Dev 10 |
| 页面 / 版面块 | 3431 / 61209 |
| 表 / 单元格 | 6947 / 1300169 |
| 切片 / 真实向量 | 67842 / 67842 |
| 生产事实 / 抽取缺口 | 2691 / 12005 |
| 正例绑定 | 157/160；其余 3 保留 unbound，分母不删减 |
| 来源单元定位 | 340/347；独立原页上下文字形 93，逐坐标相等的旧表定位迁移 3 |
| 公开负例前提 | 37/42；语义独立复核 0/42 |
| 模型 / prompt token | BAAI/bge-m3；6055968 |
| 新向量 / 重试 | 67842；2 次 |
| 工具定向 / 全量单元回归 | 13/13；2466/2466 |
| 静态检查 | 五个脚本 mypy、全量 ruff 及 377 文件格式检查通过 |

数据目标为 CentOS 上 `192.168.100.128:15432/fintrace_eval`。使用既有非超级用户摄入角色及只读角色；开发库和私有库未写入，SSH 与账号权限未修改，未启动虚拟机。所有原件先按冻结清单验证字节，私有六份在寻址和读取正文之前被排除。

生产摄入关闭 LLM，未提供官方交叉参考，故事实的官方交叉核验没有运行，不能把 `no_data` 解释为已核验。向量由真实 API 新生成，未复制开发库缓存。数据库指纹读取全部 13 张业务表的完整行，在 PostgreSQL 内对 JSONB 原始十进制文本做 SHA256；指纹前后完全一致，微小小数改动可被检测。

原始公开 160 题及复核收据保持原字节。本次生成新增 [绑定包](../evaluation/p3/public-live-binding-v1/binding.json)。PDF 上下文字形从独立原页回读后关联真实表，不宣称它们均已存入数据库；正文定位的版面空白比较仅用于关联真实块/格，计分仍使用原 `quote-norm-v1`，没有放宽证据匹配契约。

未完成绑定的是贵州茅台同一正文来源对应的两题，以及 Intel `basic_eps`：前者的生产载体未能复现原字层；后者实际 `source_authority=unknown`，与批准的 `statement` 不同，拒绝伪造完整身份。五个 `no_evidence` 草案所限定报告含 2028 票据/合同/会计规则等内容，自动核验保守保留待语义复核；未用检索未召回证明无证据。

完整 corpus 指纹为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`。绑定包摘要为 `c7e84a5c22e776e1cdb27921e6e5df1caaa011905c1114492ea52c76b8001b0f`。完整逐项证据见 [生产收据](./2026-10-10-p3-public-corpus-evidence/ingestion.json)、[向量收据](./2026-10-10-p3-public-corpus-evidence/embedding.json)、[负例前提收据](./2026-10-10-p3-public-corpus-evidence/negatives/predicate-receipts.json)、[精度和只读角色实测](./2026-10-10-p3-public-corpus-evidence/precision-reader-probe.json)、[质量门结果](./2026-10-10-p3-public-corpus-evidence/checks.json)。摄入实际执行源码快照单独保存，绑定 producer 中的原 SHA；后续工具类型修正不冒充已执行版本。

复跑入口如下；每次使用新的输出目录，脚本拒绝覆盖历史。原件缓存、模型凭证和既有公开角色需可用。

```powershell
backend/.venv/Scripts/python.exe scripts/p3_public_corpus.py inventory --output backend/var/p3-public-replay/inventory
backend/.venv/Scripts/python.exe scripts/p3_public_binding.py --output backend/var/p3-public-replay/binding
backend/.venv/Scripts/python.exe scripts/p3_public_negatives.py --output backend/var/p3-public-replay/negatives
cd backend
.venv/Scripts/python.exe -m pytest tests/test_p3_public_live.py -q
.venv/Scripts/python.exe -m pytest -m 'not integration' -q
```

当前正式协议采纳、私有独立复核、新增附件资格、私有实库前提及管理隔离仍开放。本阶段只交付生产语料与公开核验；接续的 160+42 真实检索预验收单独记录，均不构成正式密封通过。
