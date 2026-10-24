# R09 三案开发输入准入

日期：2026-10-24（Asia/Shanghai）。接续[五案开发 Gold](../2026-10-24-p5-r09-counterclass-candidates/README.md)，只推进原生 P2 预检合格的 N1 Alphabet、N3 NVIDIA、N4 Meta。标签准入和运行输入准入分别记录；本次摄取不重复增加 Gold。

三份已曝光 SEC 原件共 **6,956,386 字节**，经既有 `submit_job → IngestRuntime → store_document` 持久保存原件、段落、表格和行片，三个真实摄取任务均成功、embedding 均 skipped。使用原有规则抽取器找到的六项当前合并主表事实，经 P2 Committer 写入 **6 条**；冲突拒收、未解源格和 Committer 缺口均 **0**。产品代码、迁移、旧报告与保护源未修改，专用开发库和受限只读角色保留以供复查。

只读导出形成 **3 快照、6 合格事实**，每案商誉与权益的真实源格、行片、时点、美元及百万倍率均通过 P5 资格门；快照原件逐字与已复核原件一致。三案比率 Decimal28 与独立 Fraction **3/3 完全一致**，显示为 **8.04%／13.24%／11.29%**。这只是计算输入就绪，未选择集中度阈值；三份限定报告 **36/36 项规则未评估，未绑定数字 0**。不是三份完整财务报告或 M4/M5 验收。

源登记 UUID 和实际落库 UUID 的[身份映射](identity-map.json)按同一案例和文件摘要保存；既有标签不改写、不重复计数。累计开发 Gold 仍为 **69（31 正、38 负）**，R09 **17 正、0 负**，逐规则缺 **42 正、34 负**；消费清单仍为 **47 文件/44 家族**。N2 Chevron 的表权威 `unknown`、N5 Berkshire 的合并商誉抽取缺失及权益歧义保持开放，五案本人正向意见均保留，不把运行缺输入记成负例。

**11 项定向检查通过、0 失败、0 跳过**，覆盖三份真实原件的合格路径、两项不合格来源拒绝、金额/倍率/日期/坐标/authority 改动拒绝及原件字节改动拒绝。离线快照/输入/报告逐字重放、三组独立算式、实际数据库冻结复核及只读快照/持久原件回查全部通过。模型发送、未见正文读取、保护主体重合和生产启用均 **0**。

仓库根复跑：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r09-admission-evidence/run.py --check-db
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r09-admission-evidence/replay.py --check
backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-24-p5-r09-admission-evidence/test_admission.py -q --override-ini addopts=''
```

`--check-db` 只接受本机保留的专用库及 private `reader.env`，失败不会回落到业务库或 P3 库。`--run` 是本批初始化/中断恢复入口；已有目标和冻结文件不得另建不同目标覆盖。原件、摄取及只读日志保存在本机 `backend/var/p5-r09-admission-20261024/`；凭证不进入 Git。

- [实际摄取](ingestion.json)、[环境冻结](reader-binding.json)、[实现与 Gold 绑定](input-manifest.json)
- [完整分母与三案算式](summary.json)、[来源级 Gold 及准入前预检](../2026-10-24-p5-r09-counterclass-candidates/README.md)
- [N1 报告](N1/report.md)、[N3 报告](N3/report.md)、[N4 报告](N4/report.md)

下一步补 R09 合格负例和 R10 同业；N2/N5 如需修改 P2 权威识别或合并事实选择，须依据具体来源另列实现与兼容验证，不在本批强制提升 authority 或拼接板块数字。
