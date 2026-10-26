# 旁及曝光实体解析及保护交集

只读既有 SEC `company-tickers.json` 及其冻结收据，从此前搜索返回的 15 个非目标名称中明确解析 10 个主体；另 5 个名称不猜 CIK，继续保守排除。旧 CytoDyn／Trilogy Metals 未解析依赖保留。精确别名与 ticker 一一绑定，不用模糊名称匹配，也不新增网页请求。

发现 Salesforce（CRM，CIK 1108524）与 P3 保护名册存在主体交集。该次曝光为搜索返回的基础设施／分处理方文档片段，没有打开 Salesforce 年报或其保护正文；按已有主体级保守排除口径，将其排除后续未见资格。旧密封名册和历史结果均不改写，正式评测前由合格资料保管角色处理替换或重新冻结，不能继续沿用旧“交集为零”或自动恢复其未见资格。

搜索文字中的 `site:` 没有有效限制此前返回结果，这是本批交集的来源；后继只用明确的 domains 参数或固定官网入口。此次没有进一步打开非目标正文，没有将元数据当作完整原件，没有新独立家族。本地有摘要文件仍为 60／48 家族。

5 项检查通过，失败／错误／跳过各 0。复跑 `backend/.venv/Scripts/python.exe -B -m pytest docs/review/2026-10-26-p5-r10-exposure-resolution-evidence/test_resolution.py -q`；`resolve.py` 重放解析，`record_result.py` 绑定最终检查。`exposure-exclusions.json` 是前批的后继，应与画像材料共同传递；不替代旧密封名单，也不批准读任何保护正文。
