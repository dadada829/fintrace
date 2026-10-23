# ADR-0062：保留业务运行与真实只读回读

2026-10-24（Asia/Shanghai），实现提交 `1071f3b5f7866f094c351de7eea2c05d913cc7ec`。
实际运行 `808c5828-b0af-4221-b4d1-7b47db2c8238` 成功，**8/8 阶段通过、1 次发布**。
专用只读角色实际回读与冻结报告 JSON／Markdown 逐字一致：
**52 项规则均未评估，R07 三组完整计算，45 声明、54 处数字显示、0 未绑定**。

自有业务库 `fintrace_p5_r07_run_fbbd69982ea1443f` 与原生来源库独立；只读角色 `p5_r07_run_ro_fbbd69982ea1443f`
已验证没有表写权限。原生来源环境全表指纹复核一致。
业务库保留 **15 步、155 连续事件、
10 产物、40 引用、0 证据、
0 发现、0 假设**；输入／绑定／发布各 1，
预算流水、供应商回执及模型发送均为 **0**。
本次为内部开发报告持久发布；内容认可与导出均未进行，生产关闭。

核心提交钩子：**5040 通过、0 跳过、0 失败、0 错误**；
该计数来自本机提交钩子，也包含工作树中已有的 P3 未跟踪测试；这些文件未纳入本次提交。
首次钩子被系统临时目录的 Add-Type 权限阻断，
改用本进程工程内 TEMP/TMP 后该用例单独通过，随后完整钩子通过；没有改系统权限或跳过检查。
专项 50、真实集成 11 的冻结结果继续有效，见[准入证据](../2026-10-23-p5-r07-admission-evidence/README.md)。
Starlette/httpx 兼容弃用告警保留，不影响本批结果。

[`publication.json`](publication.json) 记录身份、摘要及计数，
[`progress.json`](progress.json)／[`events.json`](events.json) 记录真实进度与连续事件；
[`published-report.md`](published-report.md) 为数据库实际回读报告。
`SHA256SUMS.json` 固定本目录工件；凭据只留 ignored 私有目录。

在仓库根设置 `PYTHONUTF8=1`、`PYTHONPATH=仓库根;仓库根/backend` 后：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r07-publication-evidence/verify.py
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r07-publication-evidence/publish.py --check
```

第一条离线核验工件、报告及检查记录；第二条实际只读回查已保留数据库与来源指纹。
`--run` 仅首次运行使用，冻结后拒绝重跑；禁止覆盖已有证据或借用旧签核。
本次完成 ADR-0062 A～E，不关闭 D4/P5 的正式门：阈值未设置、独立标签仍 64、
原三目标 17 项周转缺口与 M4/M5 仍开放；本批三个补充计算不抵扣原缺口。
