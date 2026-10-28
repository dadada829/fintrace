# R11 全分母开发诊断

[阶段记录](../../implementation/2026-10-28-p5-r11-full-denominator.md)汇总11条Gold、10条实际执行及1条来源未评估。result.json包含逐案身份、输入及政策摘要、10条真实原生结果、完整实现摘要和RuleScore；7项反例检查保存在tests.xml。

`backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-r11-full-denominator-evidence/evaluate.py --verify`禁止网络并逐字核对结果，不连接数据库，不修改前驱。

Lottery.com没有原生预测，不以Gold代造预测；来源门结果为unassessed，按既有质量分母约定计入正例FN。其余各案保留原政策及资格白名单，同版本执行不代表同政策冻结，也不代表完整P5或正式未见集质量验收。
