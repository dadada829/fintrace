# P4 独立检索副本接线与供应商官方资料复核

2026-10-17，承接用户“继续下一步”，并按用户要求自行核查供应商官方资料。
**独立副本与零模型结构化事实链路预检已完成；真实收费模型接入保持关闭。**
[机器汇总](../review/2026-10-17-p4-reader-wiring/summary.json)。未 commit、未 push。

## 独立副本

最新源库固定为 P3 v4，仅读取其登记只读角色。接线样本选已见公开 Train 的 `aapl-2025`，
按完整文档及关联关系复制，不截取部分切片，不读取 Dev/私有 Holdout 题目或标签。
全局主体、指标和概念字典随副本保留；动态配置/XBRL 当前为空，工具对非空情况拒绝继续。

| 项目 | 实际结果 |
|---|---|
| 源 | `192.168.100.128:15432/fintrace_eval_20261011_v4` |
| 新副本 | `192.168.100.128:15432/fintrace_p4_reader_8282849ba7694a60` |
| 独立读角色 | `p4_reader_ro_8282849ba7694a60` |
| schema 来源 | 新空库迁移到 `20261011_0200_p3_drop_dup_idx`，未迁移 P3 原库或共享 P4 主库 |
| 复制范围 | 17 张表共 15,999 行；1 份完整文档及全局字典/关联记录 |
| 文档内容 | 693 切片、693 原向量、62 表格、13,536 单元格、88 事实；其余逐表数量见 copy.json |
| 内容一致性 | 所有选定行及数据库重算的 FTS 派生列，源/目标全行摘要一致 |
| 原始文件 | 摄取任务中的原始文件 SHA-256 与登记来源一致，P4 可按文档身份读取 |

[复制结果](../review/2026-10-17-p4-reader-wiring/copy/copy.json)、
[实际只读绑定](../review/2026-10-17-p4-reader-wiring/copy/reader-binding.json)。
这是一份接线验收副本；没有声明复制了 v4 的全部 24 份文档，也不作为新的 P3 质量评测集。
新 database 和角色复用 15432 上的 PG 服务，数据库身份和权限独立，属于本轮保留的验收资源。

凭据仅写入 Git 忽略目录：
`backend/var/p4-reader/8282849ba7694a60/runtime.env`，只有专用读连接，没有管理员或模型密钥。
原全局 `.env`、默认检索配置和生产开关均未切换。

## 代码与真实接线预检

新增 [副本准备工具](../../scripts/p4_oq9_prepare_reader.py) 和
[接线预检工具](../../scripts/p4_oq9_reader_preflight.py)。
准备工具固定最新 v4 和已见 Train 样本，源连接从始至终是只读快照，
写连接只允许本次新建的随机命名 database；拒绝已有目标及错误主机/端口/命名。
COPY 按外键依赖顺序执行，身份、精度、向量、溯源和摄取原文件保持，生成列由目标数据库重算后比对。
复制失败不签署 ready，不接管旧副本；新建资源在 owned-target.json 登记。

预检通过实际 `build_action_registry` 装配与 `p3.retrieve@1` 执行，过程如下：

```text
实际副本只读身份/全表绑定校验
  -> P4 创建线性 run、领取 lease
  -> 实际 P3 facts 路径返回原事实及来源
  -> P4 步骤/预算/运行收敛
  -> 再核对副本指纹
```

| 项目 | 实际结果 |
|---|---|
| 只读权限 | 默认只读；请求 READ WRITE 后的 UPDATE 仍由 PG 以 42501 拒绝 |
| 跨库边界 | 新读角色在副本连接成功；无 v4 CONNECT 权限，连接 v4 时服务器明确拒绝 |
| FTS | 真实 `public.jiebacfg` 词法查询得到 18 个匹配切片 |
| P4 → P3 → P4 | run succeeded；route=facts、sufficiency=sufficient、health=normal；1 证据、1 数值槽，原事实 UUID 与精确 Decimal 匹配 |
| 预算与模型 | tokens/tool_calls/replans 限额、预留、支出均为 0；模型 HTTP 尝试 0，实际模型调用 0 |
| 未确认能力 | verified=false 时装配拒绝；没有把未知能力转换为零成本发送 |
| 副本内容 | 预检前后全表/schema 绑定一致 |
| v4 原库 | 复制后独立全表审计与上轮冻结后快照一致；历史 13 表/7 组依赖仍匹配 |

[预检结果](../review/2026-10-17-p4-reader-wiring/preflight/preflight.json)、
[实际 Bundle](../review/2026-10-17-p4-reader-wiring/preflight/bundle.json)、
[跨库最终核验](../review/2026-10-17-p4-reader-wiring/reader-boundaries-final.json)、
[v4 后审计](../review/2026-10-17-p4-reader-wiring/source-after/manifest.json)。
连接初始化阶段 libpq 未提供 SQLSTATE，首次按 SQLSTATE 单项判读的记录保留；
最终采用目标正常连接、CONNECT 权限为 false、服务器明确 permission denied 三项联合核验，
没有把网络失败当成权限防线通过。

预检使用显式 test_only、loopback 的测试能力和假密钥，HTTP transport 禁止任何模型发送，
并以零预算进一步阻止外调。这验证真实数据和 P4/P3 接线，不证明 SiliconFlow 已经通过能力验收。
当前没有启动 HTTP API 服务作远程部署验收；本轮验证的是共用装配器、实际动作和 worker 链路。

生成的 [供应商接入草案](../review/2026-10-17-p4-reader-wiring/copy/retrieval-manifest.draft.json)
使用独立 draft schema，`is_runtime_manifest=false`，rerank 未知上界保留 null，不能作为运行 manifest 加载。
后续取得证据后生成正式能力，不要求操作者直接修改 verified 标记绕过验证。

## 自行查阅的官方资料与结论

本轮自行检索并下载 **10 份官方资料**，全部成功保存原文、来源、抓取时间及 SHA-256：
[来源清单](../review/2026-10-17-p4-reader-wiring/official-v2/sources.json)。
首次直接下载存在连接中断，部分采集保留在 official/；完整结果采用 official-v2/。
没有让用户先提供这些公开信息，也没有发送客服消息。

| 主题 | 本轮官方资料能确认的内容 | 仍未证实的边界 |
|---|---|---|
| Qwen 模型能力 | 模型卡写明 32K；参考实现将指令、query、文档和前后缀编码，对 yes/no logits 评分 | 模型参考代码不等于托管服务的截断、切片及总计费承诺 |
| embedding | BGE-M3 单输入上限 8,192，usage 结构公开 | 仍待本轮真实回执与计价核对 |
| 同步 rerank | meta.tokens、meta.billed_units 和追踪标识公开；长文档切片参数明确列出支持型号 | 未在已查资料定位到当前 Qwen 配置每文档对的完整计量硬上界及逐次收费查询接口 |
| 限流与错误 | 官方说明 RPM/TPM 为账户级模型限流，错误码页面列出 429/5xx 等含义 | 限流数不是单请求 token 上界；错误码含义不证明该失败不收费 |
| 费用账单 | FAQ 指向控制台账单；当前原型号价格重新提取成功 | 控制台入口不等于按 X-Trace-Id 获取不可变用量的同步 API |
| Batch | 官方描述 Batch 结果文件及过期任务中已完成请求的计费 | 不能直接用 Batch 协议替代当前同步 rerank 的恢复协议 |

出处：[Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen3-Reranker-8B)、
[Qwen 官方介绍](https://qwenlm.github.io/blog/qwen3-embedding/)、
[embedding API](https://docs.siliconflow.cn/docs/api/embeddings-post)、
[rerank API](https://docs.siliconflow.cn/docs/api/rerank-post)、
[限流说明](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)、
[错误码](https://docs.siliconflow.cn/docs/userguide/faqs/error-code)、
[账单 FAQ](https://docs.siliconflow.cn/docs/userguide/faqs/misc_finance)、
[Batch 指南](https://docs.siliconflow.cn/docs/userguide/guides/batch)、
[发布说明](https://docs.siliconflow.cn/docs/release-notes/overview)、
[官方价格](https://www.siliconflow.cn/pricing)。
本轮重新提取的 [价格原数据](../review/2026-10-17-p4-reader-wiring/official-v2/prices.json)
仍为 BGE-M3 免费、Qwen3-Reranker-8B 输入 ¥0.28/百万 token、输出 ¥0。

以上是本轮已查资料的结论，不宣称所有可能的官方页面都不存在其他说明。
同步计费上界和真实回执仍保留未确认；现有 unknown/不盲重发处理继续生效。

## 验证与交付边界

- 聚焦单元 **82 passed、0 failed/errors/skipped**，含新增副本范围/目标拒绝用例 12 项；[日志](../review/2026-10-17-p4-reader-wiring/unit-final.log)、[XML](../review/2026-10-17-p4-reader-wiring/unit-final.xml)。
- 两个新工具及新测试 Ruff/格式通过；两工具聚焦 mypy 通过，参数 `--follow-imports=silent` 限定新工具，不声称共享夹具或全项目类型检查通过。[lint](../review/2026-10-17-p4-reader-wiring/ruff.log)、[格式](../review/2026-10-17-p4-reader-wiring/format.log)、[类型](../review/2026-10-17-p4-reader-wiring/mypy.log)。
- 原 188 份运行源码逐项摘要保持；本轮未重跑旧四窗口或 24 次崩溃矩阵，前一阶段成绩继续作为历史记录。
- 公共交付文件经真实凭据值扫描，未发现泄露；私有读连接文件已验证被 Git 忽略。

本轮完成了副本准备、零模型接线预检和进一步官方资料核查。
**实际收费供应商调用、向量/重排全链及远程部署验收仍待完成，P4-A 整体门未关闭。**
新增 database/读角色保留供下一步使用，未切默认配置；未向源库写入，未 commit、未 push。

从仓库根复跑时使用新输出目录。准备命令每次建立一个全新的副本，不复用或覆盖旧目标：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
& backend/.venv/Scripts/python.exe scripts/p4_oq9_prepare_reader.py --out docs/review/p4-reader-rerun/copy
& backend/.venv/Scripts/python.exe scripts/p4_oq9_reader_preflight.py --copy docs/review/p4-reader-rerun/copy --out docs/review/p4-reader-rerun/preflight
```
