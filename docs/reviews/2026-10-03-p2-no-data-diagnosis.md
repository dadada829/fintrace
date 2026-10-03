
# P2 no_data 根因、缺失预算与处理方案

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | HEAD 6281032；生产 694b2841；当前评分文件 bc83eed4 | 只读首次封存输出与修订2事实，按当前口径规则回放，不执行新生产或新保留集 | exit 0；781条最多允许31条缺失，旧输出纠正分类后30条缺失、覆盖率96.158771%；不是正式复验 |

## 判断与边界

“必须追查 no_data”有实际依据；“不清除所有 no_data 就永远达不到退出标准”不成立。
固定可评分事实为 N、缺失为 D 时，核心覆盖率为 `(N-D)/N`。96%门允许
`D <= floor(0.04*N)`，并不要求零缺失；精确率、全分母准确率、市场切片及官方门仍须分别通过。

首次原始输出是749 match、14 mismatch、18 no_data。评测器误把伊利12条合法母公司
事实视作合并口径问题的回答；目标合并身份实际缺失。只对相同封存生产输出重新评分，
得到749 match、2 mismatch、30 no_data，覆盖率751/781=96.158771%。
这项只读诊断保留原失败快照，不能宣称新生产候选已经验收通过。

核心781条最少返回750条，允许最多31条缺失。旧输出纠正分类后仅剩1条缺失余量，
因此集中恢复真实原文漏抽具有必要性，尤其要看缺失是否集中在同一报告/市场。
固定官方445条要求至少441条匹配，允许最多4条非匹配；首次实际427条匹配未达标。
未匹配项为12条抽取缺失、2条抽取数值错误、4条参考来源冲突。

## 处理方案（建议，未新增业务状态接口）

每条记录同时保留“抽取状态”和“独立核验状态”，避免一个 no_data 混淆两层原因。
记录完整目标身份、原报告/参考字节摘要、原格坐标、失败环节、证据、处理结果；历史追加保留。

| 原因 | 处理 | 计分边界 |
|---|---|---|
| 原文有事实但主表/行/列漏识别 | 从原页或HTML原格定位；修复分类、续表和指标匹配；原失败直接进入回归 | 只有生产查询返回同身份且原格一致才算恢复 |
| 原文明确期间/口径/单位/币种，但元数据未传递 | 恢复同报告明确声明及列头的继承；合并与母公司列分开；明确到起止日期 | 不从金额大小、行业常识或年份推断；缺证据继续缺失 |
| 原格碎裂或扫描质量不足 | 用同一报告可靠格式或OCR重新获取证据；LLM只辅助定位，最终核对独立原格 | 多段数字、矛盾日期和无法唯一定位的数值继续拒收 |
| 已返回完整事实，但第二来源没有同口径观察 | 保留可溯源原格事实，标记未获独立核验；补充合格官方参考 | 不等同于抽取缺失，不算官方核验成功；不能删除既定分母 |
| 第二来源同名异值/重述或概念不同 | 按主体、accession、精确期间、口径和原格XBRL概念核对；仍矛盾则保留冲突 | 不选择最接近期望值的参考，不按gold数值反推映射 |
| 原报告确实未披露 | 保存原报告缺失证据及产品缺失说明 | 本次已冻结可评分case仍失败；未来数据版本只能在冻结前按契约处理可用性 |
| 网络/数据库/任务临时失败 | 有限重试并保留每次错误，仍失败则返回明确运行失败 | 不能改成“原文未披露”或取消评分 |

当前优先恢复P&G主表和伊利合并表，处理百事存货合计数值错误；再核对官方权益概念冲突。
季度的辅助筛查还必须区分参考缺失与元数据缺失，不把它直接当成年度金标准抽取覆盖率。
每一类按真实原文回归，最后在固定分母、新保留集和同一候选下正式复验；不用补零、
未经证据的金额推算、移除难例或扩大分母来获得通过。

## 复跑方法与原始输出

只读探针：`backend/var/p2-data/diagnose-no-data-budget.py`；版本化副本为
[探针原文](./p2-no-data-diagnosis-v1/diagnose-no-data-budget.py.txt)，原始诊断为
[完整JSON](./p2-no-data-diagnosis-v1/diagnosis.json)。重现时将探针副本恢复到上述路径运行。
输入为已封存首轮输出；
探针没有调用生产解析器，没有读取新保留原文。以下命令和输出为本次实际运行。

## no_data预算、两层状态及封存旧输出重新分类，仅只读诊断

- 开始时间（UTC）：`2026-10-03T11:37:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/diagnose-no-data-budget.py`
- 退出码：`0`

```text
{
  "boundary": "只回放旧消费报告的封存事实。未重新执行生产流程/官方比较/硬门，不是新候选验收成绩，不表示关闭P2。",
  "inputs": {
    "manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922",
    "first_details_sha256": "587484293aadacc20838c455c79b99c69128d72d9172ab0c08e93fcb0e2373d6",
    "current_evaluator_file_sha256": "bc83eed48eb85ebe9ba4a32df69a98655ac31eef952b2a29b243a26fc79f98c6",
    "current_production_sha256": "694b28413f0ee764bfe4d9f70388d345c603b09227b4dbb5258b4fa9acdf33b1"
  },
  "first_recorded_metrics": {
    "counts": {
      "match": 749,
      "mismatch": 14,
      "no_data": 18,
      "unscored": 0
    },
    "returned_precision": [
      749,
      763
    ],
    "coverage": [
      763,
      781
    ],
    "end_to_end_exact": [
      749,
      781
    ]
  },
  "first_recorded_percentages": {
    "returned_precision": "98.165138",
    "coverage": "97.695262",
    "end_to_end_exact": "95.902689"
  },
  "old_output_rescored_with_current_rules": {
    "counts": {
      "match": 749,
      "mismatch": 2,
      "no_data": 30,
      "unscored": 0
    },
    "returned_precision": [
      749,
      751
    ],
    "coverage": [
      751,
      781
    ],
    "end_to_end_exact": [
      749,
      781
    ]
  },
  "rescore_percentages": {
    "returned_precision": "99.733688",
    "coverage": "96.158771",
    "end_to_end_exact": "95.902689"
  },
  "rescore_status_changes": [
    {
      "case_id": "ashare-600887-2024-cash_and_equivalents-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-cash_and_equivalents-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-inventories-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-inventories-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-other_current_assets-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-other_current_assets-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-property_plant_equipment-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-property_plant_equipment-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-intangible_assets-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-intangible_assets-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-deferred_tax_assets-2024",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    },
    {
      "case_id": "ashare-600887-2024-deferred_tax_assets-2023",
      "before": "mismatch",
      "after": "no_data",
      "before_reason": "返回事实的完整口径不匹配",
      "after_reason": "生产查询未返回相同指标/期间事实"
    }
  ],
  "first_core_no_data_by_document": {
    "pg-2024": 12,
    "ashare-600887-2024": 6
  },
  "first_official_status_and_cause": {
    "match/match": 427,
    "no_data/source_conflict": 4,
    "no_data/extraction": 12,
    "mismatch/extraction": 2
  },
  "core_budget": {
    "denominator": 781,
    "coverage_threshold": "0.96",
    "minimum_returned": 750,
    "maximum_no_data": 31
  },
  "official_budget": {
    "denominator": 445,
    "threshold": "0.99",
    "minimum_matches": 441,
    "maximum_nonmatches": 4
  }
}

```
