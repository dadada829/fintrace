# P6 同候选剩余分组与独立延迟原始证据

[结果](results.json)与[实施记录](../../implementation/2026-10-22-p6-unified-groups.md)。本轮源码不变：source-reference.json 引用既有候选清单和 960 项源码绑定，指纹/nonce 与此前浏览器和 Windows 实测相同。groups/ 保存其余八组的真实 JUnit、日志、不可变回执与探针证据。首次治理组因环境中断无回执，保留 attempt-001；该次证据具名的遗留 schema/四角色经无活动连接与范围核对后按原夹具清理，结果单列。后续尝试另建目录，不覆盖或把部分进度计为通过。既有 unit 302、真实 Chrome 3 和 Windows 证据引用此前封存，不重复复制或冒称本轮执行。

latency/ 是八组执行之前、独立子进程串行运行的实际应用登录基线：创建/批准/读取各 50 个真实纳秒样本，并保存测试退出/JUnit、候选绑定、原始样本、nearest-rank 汇总与 CSV。没有剔除预热。它与 governance 内同名用例重叠，不将该独立运行额外加进统一候选分母。governance/evidence/baseline.json 是治理整组中的再次测量，不作为独立串行基线。

统一入口当前未实现 isolated_latency 的登记/语义复核，因此 candidate-status.json 保留 incomplete。本轮实际测量不能替代正式门回执，不手工把 pending 改成 passed。补登记逻辑会改变冻结源码，届时须新建候选并按影响及同候选规则重新验证，旧候选及失败记录保留。

run.py 保存初始执行编排，resume.py 保存中断后的续跑编排；后者最多三个功能组并行，各用随机 schema/独立进程，不与独立延迟测量重叠。复跑需要在仓库根目录以 backend/.venv/Scripts/python.exe 执行并使用新的自有工作目录，避免覆盖原始尝试。候选须仍通过 load_candidate 源码与依赖检查。本地 ASGI/真实 PG 延迟不含浏览器、网络和人工等待，不声明生产 SLA 或历史改善。测试仅执行假外部动作，未发真实业务，未启用生产。

SHA256SUMS.json 绑定除自身外的归档字节。密码 URI 如出现按 redactions.json 遮盖并保留原件摘要；不归档 .env、私钥、数据库客户端配置。全部业务/生命周期总验收仍按 TODO 开放项登记。
