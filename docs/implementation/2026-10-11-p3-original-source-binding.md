# P3 原页正文绑定与 HTML 报表标题传递修复

贵州茅台两题已按原页、真实文字格和当前切片完成绑定，公开题目由 157/160 提升到 159/160。Intel 的剩余一题已修复代码并在真实原件验证；现有实库仍保存旧权威身份，需重新生产后再签绑定，当前不宣称 160/160。

| 当前实测 | 精确结果 |
|---|---:|
| 公开题目 / 绑定 | 160 / 159 |
| 本次补齐茅台问题 | 2/2 |
| 来源目录单元 / 已定位单元 | 347 / 341 |
| 保留的原页表格上下文单元 | 93 |
| Intel 真实主表解析前 / 后权威 | unknown / statement |
| 新增源格与标题边界回归 | 12/12 |
| 解析、权威与绑定定向测试 | 33/33 |
| 当前工作树单元测试 | 2917/2917；失败/错误/跳过 0 |

茅台第七页的三行正文被表格列界分割，整个中文 word 可以跨两格。新绑定同时要求冻结 PDF 回读引文成立、八个真实格按原几何顺序拼接完整、每个原字形与真实文字格的空间关系成立；只允许版面空白差异，不丢标点、符号或引用内容。运行期 UUID 只用于当前切片寻址，原题、答案和定位不变；错格文字、缺格、错几何及改标点均拒绝。

Intel 原始表 121 只有独立的 `Consolidated Statements of Operations` 标题，表 122 才包含数值。解析器现在仅把唯一完整标题传给紧接的一张数据表，不传递正文引用、附注分类或带数值的普通表；MD&A 保持优先，标题仅消费一次。原始表字节回放中，修复前主表标题为空且权威 unknown，修复后得到真实标题及 statement。没有按 Gold 的期望值修改数据库。

当前 CentOS 公开库完整指纹仍为 `6a394c0d112ddbbb1cf6eeb1e90d9b1f71c05b210d98156caffbbf82bda4661f`。剩余唯一绑定错误仍是 Intel basic EPS；另外六个未定位目录单元不是这次已绑定题的必要来源，完整目录缺口仍保留。新的解析器不改签旧生产收据，下一步保留旧公开库并在新产物中重新生产相关报告，随后按完整 160+42 分母检索实测。

证据：[159/160 实库绑定](./2026-10-11-p3-original-source-binding-evidence/binding.json)、[全部 160 题](./2026-10-11-p3-original-source-binding-evidence/case-bindings.json)、[Intel 修复前后真实回放](./2026-10-11-p3-original-source-binding-evidence/intel-heading-before-after.json)、[33 条定向测试](./2026-10-11-p3-original-source-binding-evidence/source-focused.xml)、[文件摘要](./2026-10-11-p3-original-source-binding-evidence/files.sha256.json)。真实原页和原表片段保存在 `backend/tests/fixtures/p3/original-source-context-v1`，绑定快照与审批 Gold 分开保存。私有 Holdout 未读取，正式 P3 验收仍开放。
