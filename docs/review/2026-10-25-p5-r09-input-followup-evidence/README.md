# R09 HTML 输入后继证据

[最终实施记录](../../implementation/2026-10-25-p2-r09-html-input-followup.md)。本批只修复原生主表权威及母公司口径；没有写库、生成快照、增加 Gold、调用模型或放行 R10 政策。

- `before/`：`be082ec` 基线上 Chevron/Berkshire 完整原件重放与源码摘要。两处真实失败保留。
- `after/`：中间代码的完整原件快照，保留历史，不纳入最终代码绑定。
- `final/`：最终代码的两份完整原件。Chevron 293 表、两项 statement 合并候选；Berkshire 120 表，仅合并权益合格，717,419 的母公司权益为 parent，合并商誉仍缺。
- `controls/`：Alphabet/NVIDIA/Meta 三份既有开发对照，分别 185/64/73 表，保留各自两项合并主表原值。
- `capture.py`：离线原生解析及规则抽取，读正文前排除保护主体，校验原件字节和摘要；已有快照拒绝覆盖。`--fixtures` 从 before 摘录真实网格／块到 `backend/tests/fixtures/p2/r09-html-input-v1`。
- `verify.py` / `test_evidence.py`：校验完整原件与最终源码、固定五案分母及未解决边界；错误权威、金额、倍率、母公司归属和手工商誉均拒绝。最终 6 项证据检查通过。
- `final-tests.xml`：最终 9 项真实网格／标题及结构／正文边界回归全部通过；初始基线为 2 失败／4 通过，报告另存 `before-tests.xml`。
- `summary.json`：机器生成的最终精确数字，不将离线候选计作持久事实。`engineering-session.json` 记录用户本机登录后实际工程身份恢复观察。

本机既有原件在 `backend/var/p5-r09-research-20261024`，复用旧来源清单，不下载新文件或修改曝光记录。private 日志与工程启动脚本在 `backend/var/p5-r09-input-followup-20261025`。

```powershell
# 校验已冻结的最终测量与原件，不重新摄取
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r09-input-followup-evidence/verify.py
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_r09_html_input.py docs/review/2026-10-25-p5-r09-input-followup-evidence/test_evidence.py -q --override-ini addopts=''
```

需要新版本测量时另设阶段目录，不覆盖 `before/after/final/controls`；实际摄取另建新批次并绑定真实身份和受限角色。不能调用旧 R09 或 R10 批次的写入入口。
