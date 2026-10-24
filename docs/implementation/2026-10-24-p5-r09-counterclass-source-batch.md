# P5 工作包 A：R09 反类来源候选批次

- 日期：2026-10-24（Asia/Shanghai）。
- 依据：[P2～P5 推进方案](./2026-10-23-p2-p5-completion-plan.md)的 D2～D3 反类补证、逐案来源与独立标签边界。
- 结果：五份 SEC 原始 10-K 的 2025/2026 财年商誉与合并权益时点、原文行和 XBRL 倍率已固定，形成 N1～N5 中立复核包；后续取得本人正向意见并完成助手授权核对，新增**开发 Gold 正例 5**。标签资格与运行输入准入分别统计。

五份原件共 23,414,736 字节，均在本机独立目录保存，SHA-256 与 URL、行号、XBRL context 及合并／板块口径见[完整证据](../review/2026-10-24-p5-r09-counterclass-candidates/README.md)。采用无板块维度的合并权益；Berkshire 商誉合计由附注及两板块交叉验证。Exxon 缺独立商誉主表行，筛查后排除。比例经 Decimal28 和独立有理数复算一致。

本批原为**反类候选的复核机会**，不是预先判定的五条负例。Tesla 的低商誉比率已获本人“值得提醒”意见，故本批也不以比率低自动推出负例。NVIDIA 商誉显著上升，Meta 收购与 Berkshire 累计减值信息提示仅看算式不足以判断提醒价值。后续五案均获得正向意见，R09 累计 **17 正、0 负，缺 5 负**；全局开发 Gold 为 **69 条（31 正、38 负）**，仍缺 42 正、34 负，只有 R11 达最低计数。消费清单后继 **47 文件/44 家族**。未读私有未见资料，未配置阈值、发起模型调用或启用生产。

离线复跑：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r09-counterclass-candidates/verify.py --check
```

复核意见已取得并按实际来源范围登记；五案正向标签不能抵扣负类缺口，也未经过运行开发准入。只有合格反类及后继开发快照才能更新阈值准备状态。R10 同业还缺完整期间、画像及政策，不用这五案冒充 peer 准入。

后续回复已按[原话记录](../review/2026-10-24-p5-r09-counterclass-candidates/review-response.json)：五案共同意见为“一致 值得提醒”，并明确授权助手核对范围与填写理由。[来源级依据](../review/2026-10-24-p5-r09-counterclass-candidates/reference-gold.json)逐案区分本人判断和助手实际核对/撰写的理由，相关定性附注锚点、`RuleGold` 标签、累计 69 条与曝光清单可由 `verify_gold.py --check` 离线复验。本人未自述亲自检查的附注不写成本人已核。既有 64 条 Gold 内已含未完成运行准入的样本，故本批标签应累计，运行输入准入另计。

P2 原流程离线预检 **3 案具备后续摄取前提、2 案受阻**：N1/N3/N4 商誉与权益均为同日合并主表事实；N2 两项的表权威为 `unknown`，N5 缺合并商誉候选且权益有歧义。预检只重放原件，不写库、不强改 authority；详见[逐案结果](../review/2026-10-24-p5-r09-counterclass-candidates/preflight.json)及 `preflight.py --check`。保护主体重合及未见正文读取均 0。
