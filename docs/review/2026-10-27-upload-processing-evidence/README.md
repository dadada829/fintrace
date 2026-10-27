# 上传产品化最终开发验收证据

最终结论和精确口径见[实施记录](../../implementation/2026-10-28-upload-processing-acceptance.md)。本目录保留本轮真实响应、独立 reader、失败反例和冻结输入回放，不将它们混成一次全量得分。

- [最终只读校验](verification.json)：4 数字／计算槽、150 引用片段、费用及调用状态。
- [独立只读回查](reader-results.json)：3 文档、9572 向量、206 事实、8 次实际问答。
- [初始计划](acceptance-plan.json)和[追加 2 次计划](followup-plan.json)：原处理者与后继消费者分别绑定。
- [第 7 次浏览器实际响应](browser-answer.json)及[第 8 次 DeepSeek 原文选择](rbrk-text-answer.json)。文字仍 insufficient，不以模型成功掩盖校准缺口。
- [冻结输入回放](followup-replay.json)：`replay-*-answer.json` 为确定性回放，不是新增实际请求。
- [最终界面回放](display-replay/final/result.json)：固定 390 像素通过，实际问答前后均 8；[前置失败](display-replay/before-fix/result.json)保留 417 像素反例。
- `first-six-questions/` 保留初始 6 次的真实输出与旧弱探针；`pre-normalization/` 保留此前零付费问答的试跑，均不替代最终验收。
- [交付清单](delivery-manifest.json)绑定代码提交、组件版本和逐文件 SHA。

当前事实生产候选与问答消费者分别有明确身份；旧事实／核验不升级，生产未启用，P3／P5 的其他质量门未关闭。

以下是复放真实已保存回答后的界面，未新增问答：

![桌面工作台](display-replay/final/desktop.png)

[移动工作台截图](display-replay/final/mobile.png)
