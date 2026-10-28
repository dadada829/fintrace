# P5 R10 控制关系及章程原件证据

本包承接交接第3.3节P5主线；不是other表任务，不以P3解冻为前提。结论与最终统计见[阶段记录](../../implementation/2026-10-28-p5-r10-control-review.md)、[复核卡](review.md)、[summary.json](summary.json)和[validation.json](validation.json)。

| 内容 | 位置及边界 |
| --- | --- |
| 年报与章程计划 | `source-plan.json`、`exhibit-plan.json`，严格绑定固定发行人、准确年度元数据、原引用行和链接 |
| 采集及重验 | `acquisition.json`、`charter-acquisition.json`、`charter-recovery-plan.json`及`charter-validation.json`；首次拒绝与明确补取分别留存，不覆盖 |
| 原件 | 六份gzip保留取得的原始字节，解压后SHA与来源目录一致；不执行外部脚本 |
| 来源目录 | `source-catalog.json`，规范文本版本沿用既有HTMLParser可见文本；引用SEC封装原件时保留原始SHA，不静默剥离或重签 |
| 控制命题 | `definitions.json`及`control-relations.json`，逐项原文位置、SHA、类型、日期及未批准状态；共享权限不冒充单人独占 |
| 份额诊断 | `quantity-diagnostics.json`，组成项和期权分开；不计算最终实控票权百分比 |
| 持股时间线 | `ownership-timeline.json`，原14份XML完整字段复放一致；29报告人保留原字符串和嵌套，不求和 |
| 画像资格 | `profile-review-dossiers.json`，继承旧业务成本意见和真实年度运行身份；完整集团、可得日、运行画像及回执仍未完成 |
| 来源与曝光后继 | `dataset-with-control-review.json`及`exposure-exclusions.json`，保留父89份记录／旧排除；注释UUID不是运行Doc ID，名称扫描未命中不证明未见 |
| 验证及绑定 | `test_review.py`、`tests.xml`、`input-bindings.json`和`evidence-manifest.json` |

缓存只读复查，不发送新HTTP请求，不调用模型或业务数据库：

```powershell
$env:PYTHONUTF8 = '1'
& backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-r10-control-review-evidence/build.py --verify
```

工具定向检查：

```powershell
& backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-28-p5-r10-control-review-evidence/test_review.py -q -o addopts=
```

`acquire.py`是实际外联入口，不作为只读复查运行。已有收据只复用，失败不循环重试。首轮Okta章程响应的字节及精确HTTP状态未保存，已在失败收据披露；后继同URL补取单独登记，不假装复原首轮字节。S／RBRK首次响应字节保留，并在本地按SEC封装重验；所有最终完整来源均有当前摘要。

本包来源命题属于助手分析；没有新增人工意见或合格运行回执，不自行写`human_verified`或关闭P5。
