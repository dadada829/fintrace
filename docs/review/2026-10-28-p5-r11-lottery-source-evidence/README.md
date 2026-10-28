# Lottery.com 正式来源后继

[阶段记录](../../implementation/2026-10-28-p5-r11-lottery-source-followup.md)汇总两完整原件、三处原文位置、97文件／49家族及183曝光排除。

- plan.json及acquire.py：固定两份SEC来源；acquire是有副作用的获取入口，每URL仅一次，禁止当只读检查再次执行。
- 两份html.gz及receipt.json：原始响应完整保留，200／字节数／SHA／时间和零重试收据。
- build.py：只复放缓存原件和已绑定的名称元数据，不联网或写库。
- source-review.json：同意书与后继审计意见的具体适用边界；新年度人工复核为空，旧图片阻断未关闭。
- dataset-with-lottery-sources.json：父95条不变的97文件／49家族后继，两新注释身份不是运行Doc ID。
- exposure-exclusions.json：父排除表、新增6主体及未解析旁及名称，保护交集2保持。
- summary.json及tests.xml：本批精确计数和5项定向检查。

只读逐字复放：`backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-r11-lottery-source-evidence/build.py --verify`。本批不修改既有R11矩阵、Gold74、来源登记工程包、保护名册及P3冻结资源。
