# P2 真实模型结构化响应验收及截断补修

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 模型截断补修 Ruff 自动格式（UTC 07:47:04） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 模型截断真实响应与主机边界回归（UTC 07:47:04） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 修复后同份已消费 MSFT 三主表真实线上调用与独立原格校验（UTC 07:47:32） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 真实坐标失败转为回归及补修格式（UTC 07:50:44） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 截断、坐标输入及空结果失败门回归（UTC 07:50:44） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 显式原始坐标与逐表非空门后的真实三表线上复验（UTC 07:51:13） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | LLM 生产代码及实测工具静态检查（UTC 07:51:54） | exit 1；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 生产模块全量类型检查（UTC 07:51:55） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 完整 LLM 回归复验（UTC 07:53:06） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 生产与实测工具 Ruff 复核（UTC 07:53:08） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | LLM 两项真实缺陷修复阶段本地提交及完整钩子（UTC 07:53:09） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 确定性抽取最终候选真实在线模型复验（UTC 09:16:45） | exit 2；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 确定性抽取最终候选真实在线模型复验（实际CLI参数）（UTC 09:17:02） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 20a8193 后扩展及硬门补修 | 最终扩展及续页修复候选真实DeepSeek三主表重验（UTC 10:22:23） | exit 0；完整原输出见同名节 |
| 2026-10-03 | 生产 6a6510050bc8 | 确定性抽取修复后同候选真实在线三主表 | 61 条绑定、原格差异 0，三批完整、每表非空，退出 0 |
| 2026-10-03 | 3cecf5e + LLM 补修；生产 764b1da83709 | 同份三主表、显式原 row/col、逐表非空与独立原格校验 | 49 条绑定、原格差异 0，三批完整；剩余建议明确拒绝 |
| 2026-10-03 | 3cecf5e 的真实失败证据 | 官方 DeepSeek Flash，MSFT 已消费现金流主表 | reasoning 占满 8192 token，无最终 JSON，退出 1；原 HTTP 记录已冻结 |

## F-LLM-01：思考占满结构化输出预算

原样失败见 [冻结响应](./p2-development-v1/live-llm-failure.json)及
[开发集实测记录](./2026-10-03-p2-development-acceptance.md)。第一次 HTTP 请求的 json_schema
不被该服务支持；明确日志后回退 json_object。回退调用 8192 completion token 全用于思考，
finish_reason 为 length，生产通道按契约留缺口，没有采纳部分 JSON。

[官方 Thinking Mode 文档](https://api-docs.deepseek.com/guides/thinking_mode/)及
[Chat API 文档](https://api-docs.deepseek.com/api/create-chat-completion/)说明当前默认开启思考，
并支持 `thinking: {"type": "disabled"}`。修复仅对官方主机及已文档化当前模型开启此参数，
同一次调用的主请求和兼容回退共用配置快照。保留 max_tokens 上限与截断失败行为。

失败原 HTTP 结果直接进入离线回归；随后用同一已消费 MSFT 原报告的三张主表实际在线复跑。
模型只建议指标及坐标，值、口径、期间和来源由生产规则及原格约束决定；原 HTML DOM 独立回读
核对返回原格值。本专项不代替核心金标准的全部标签人工审批，也不声明核心覆盖率达标。

以下保留真实命令与输出。

## F-LLM-02：稀疏网格的行列建议偏移及空结果验收

关闭思考后的首次真实三表响应全部正常结束，但现金流建议没有一条通过原格绑定。
模型对大量空白排版行列重新计数，多个建议指向空格或错误行；生产通道正确拒绝并保留缺口。
首版探针仅检查返回批次和已返回事实的原格值，错误地让空现金流结果通过。
该响应完整封存为回归输入。输入改为每行每格显式携带原 row/col，禁止重新编号；
验收门要求每张选定表至少有实际绑定事实，不能仅以 HTTP 正常结束判通过。

## 模型截断补修 Ruff 自动格式

- 开始时间（UTC）：`2026-10-03T07:47:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/llm/client.py tests/test_llm_deepseek_completion.py ../scripts/p2_llm_live_acceptance.py`
- 退出码：`0`

```text
2 files reformatted, 1 file left unchanged

```

## 模型截断真实响应与主机边界回归

- 开始时间（UTC）：`2026-10-03T07:47:04+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_llm_deepseek_completion.py tests/test_facts_llm_extractor.py -q --no-cov`
- 退出码：`0`

```text
..........                                                               [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 修复后同份已消费 MSFT 三主表真实线上调用与独立原格校验

- 开始时间（UTC）：`2026-10-03T07:47:32+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_llm_live_acceptance.py --out-dir backend/var/p2-data/live-llm-statements-fixed-v1`
- 退出码：`0`

```text
llm_structured_json_object_fallback
{"table_ordinal": 23, "candidates": 33, "gaps": [{"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}], "source_checks": [{"metric": "total_revenue", "source_cell": [11, 3], "value": "281724", "original_value": "281724", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 7], "value": "245122", "original_value": "245122", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 11], "value": "211915", "original_value": "211915", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 3], "value": "87831", "original_value": "87831", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 7], "value": "74114", "original_value": "74114", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 11], "value": "65863", "original_value": "65863", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 3], "value": "193893", "original_value": "193893", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 7], "value": "171008", "original_value": "171008", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 11], "value": "146052", "original_value": "146052", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 3], "value": "32488", "original_value": "32488", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 7], "value": "29510", "original_value": "29510", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 11], "value": "27195", "original_value": "27195", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 3], "value": "25654", "original_value": "25654", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 7], "value": "24456", "original_value": "24456", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 11], "value": "22759", "original_value": "22759", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 3], "value": "7223", "original_value": "7223", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 7], "value": "7609", "original_value": "7609", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 11], "value": "7575", "original_value": "7575", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 3], "value": "128528", "original_value": "128528", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 7], "value": "109433", "original_value": "109433", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 11], "value": "88523", "original_value": "88523", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 3], "value": "21795", "original_value": "21795", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 7], "value": "19651", "original_value": "19651", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 11], "value": "16950", "original_value": "16950", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 3], "value": "101832", "original_value": "101832", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 7], "value": "88136", "original_value": "88136", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 11], "value": "72361", "original_value": "72361", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 3], "value": "13.70", "original_value": "13.70", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 7], "value": "11.86", "original_value": "11.86", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 11], "value": "9.72", "original_value": "9.72", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 3], "value": "13.64", "original_value": "13.64", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 7], "value": "11.80", "original_value": "11.80", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 11], "value": "9.68", "original_value": "9.68", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 25, "candidates": 4, "gaps": [{"label": "total_current_assets", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 19}, {"label": "total_current_assets", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 19}, {"label": "cash_and_equivalents", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 9}, {"label": "cash_and_equivalents", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 9}, {"label": "short_term_investments", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 25, "row": 10}, {"label": "short_term_investments", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 25, "row": 10}, {"label": "accounts_receivable_net", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 14}, {"label": "accounts_receivable_net", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 14}, {"label": "inventories", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 15}, {"label": "inventories", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 15}, {"label": "property_plant_equipment", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 20}, {"label": "property_plant_equipment", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 20}, {"label": "goodwill", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 23}, {"label": "goodwill", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 23}, {"label": "intangible_assets", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 24}, {"label": "intangible_assets", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 24}], "source_checks": [{"metric": "total_assets", "source_cell": [27, 3], "value": "619003", "original_value": "619003", "match": true, "original_sign_proof": null}, {"metric": "total_assets", "source_cell": [27, 7], "value": "512163", "original_value": "512163", "match": true, "original_sign_proof": null}, {"metric": "total_liabilities", "source_cell": [50, 3], "value": "275524", "original_value": "275524", "match": true, "original_sign_proof": null}, {"metric": "total_liabilities", "source_cell": [50, 7], "value": "243686", "original_value": "243686", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 26, "candidates": 0, "gaps": [{"label": "net_income", "reason": "LLM 指标代码未知、为计算指标或报表类型不符", "table_ordinal": 26, "row": 7}, {"label": "net_income", "reason": "LLM 指标代码未知、为计算指标或报表类型不符", "table_ordinal": 26, "row": 7}, {"label": "net_income", "reason": "LLM 指标代码未知、为计算指标或报表类型不符", "table_ordinal": 26, "row": 7}, {"label": "cfo_operating", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 24}, {"label": "cfo_operating", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 24}, {"label": "cfo_operating", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 24}, {"label": "cff_financing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 34}, {"label": "cff_financing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 34}, {"label": "cff_financing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 34}, {"label": "cfi_investing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 44}, {"label": "cfi_investing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 44}, {"label": "cfi_investing", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 44}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 46}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 46}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 46}, {"label": "net_change_in_cash", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 48}, {"label": "net_change_in_cash", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 48}, {"label": "net_change_in_cash", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 48}, {"label": "cash_at_beginning_of_period", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 49}, {"label": "cash_at_end_of_period", "reason": "LLM 坐标原格不是独立数值", "table_ordinal": 26, "row": 52}], "source_checks": []}
{"model": "deepseek-flash", "calls": 3, "failed": 0, "grounded": 37, "source_mismatch": 0, "unchanged": true, "http_results": [{"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 1682, "completion_tokens": 584, "total_tokens": 2266, "prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 1682}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 1967, "completion_tokens": 477, "total_tokens": 2444, "prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 1967}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 2076, "completion_tokens": 492, "total_tokens": 2568, "prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 2076}, "finish": ["stop"], "reasoning_length": [null]}]}

```

## 真实坐标失败转为回归及补修格式

- 开始时间（UTC）：`2026-10-03T07:50:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format app/facts/llm_extractor.py ../scripts/p2_llm_live_acceptance.py tests/test_llm_deepseek_completion.py tests/test_facts_llm_extractor.py`
- 退出码：`0`

```text
1 file reformatted, 3 files left unchanged

```

## 截断、坐标输入及空结果失败门回归

- 开始时间（UTC）：`2026-10-03T07:50:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_llm_deepseek_completion.py tests/test_facts_llm_extractor.py -q --no-cov`
- 退出码：`0`

```text
...........                                                              [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 显式原始坐标与逐表非空门后的真实三表线上复验

- 开始时间（UTC）：`2026-10-03T07:51:13+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_llm_live_acceptance.py --out-dir backend/var/p2-data/live-llm-indexed-fixed-v1`
- 退出码：`0`

```text
llm_structured_json_object_fallback
{"table_ordinal": 23, "candidates": 20, "gaps": [], "source_checks": [{"metric": "total_revenue", "source_cell": [11, 3], "value": "281724", "original_value": "281724", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 7], "value": "245122", "original_value": "245122", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 11], "value": "211915", "original_value": "211915", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 3], "value": "87831", "original_value": "87831", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 7], "value": "74114", "original_value": "74114", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 11], "value": "65863", "original_value": "65863", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 3], "value": "193893", "original_value": "193893", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 7], "value": "171008", "original_value": "171008", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 11], "value": "146052", "original_value": "146052", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 3], "value": "32488", "original_value": "32488", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 7], "value": "29510", "original_value": "29510", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 11], "value": "27195", "original_value": "27195", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 3], "value": "25654", "original_value": "25654", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 7], "value": "24456", "original_value": "24456", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 11], "value": "22759", "original_value": "22759", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 3], "value": "7223", "original_value": "7223", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 7], "value": "7609", "original_value": "7609", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 11], "value": "7575", "original_value": "7575", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 3], "value": "128528", "original_value": "128528", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 7], "value": "109433", "original_value": "109433", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 25, "candidates": 20, "gaps": [], "source_checks": [{"metric": "total_assets", "source_cell": [27, 3], "value": "619003", "original_value": "619003", "match": true, "original_sign_proof": null}, {"metric": "total_assets", "source_cell": [27, 7], "value": "512163", "original_value": "512163", "match": true, "original_sign_proof": null}, {"metric": "cash_and_equivalents", "source_cell": [8, 3], "value": "30242", "original_value": "30242", "match": true, "original_sign_proof": null}, {"metric": "cash_and_equivalents", "source_cell": [8, 7], "value": "18315", "original_value": "18315", "match": true, "original_sign_proof": null}, {"metric": "short_term_investments", "source_cell": [9, 3], "value": "64323", "original_value": "64323", "match": true, "original_sign_proof": null}, {"metric": "short_term_investments", "source_cell": [9, 7], "value": "57228", "original_value": "57228", "match": true, "original_sign_proof": null}, {"metric": "total_current_assets", "source_cell": [18, 3], "value": "191131", "original_value": "191131", "match": true, "original_sign_proof": null}, {"metric": "total_current_assets", "source_cell": [18, 7], "value": "159734", "original_value": "159734", "match": true, "original_sign_proof": null}, {"metric": "accounts_receivable_net", "source_cell": [13, 3], "value": "69905", "original_value": "69905", "match": true, "original_sign_proof": null}, {"metric": "accounts_receivable_net", "source_cell": [13, 7], "value": "56924", "original_value": "56924", "match": true, "original_sign_proof": null}, {"metric": "inventories", "source_cell": [14, 3], "value": "938", "original_value": "938", "match": true, "original_sign_proof": null}, {"metric": "inventories", "source_cell": [14, 7], "value": "1246", "original_value": "1246", "match": true, "original_sign_proof": null}, {"metric": "other_current_assets", "source_cell": [15, 3], "value": "25723", "original_value": "25723", "match": true, "original_sign_proof": null}, {"metric": "other_current_assets", "source_cell": [15, 7], "value": "26021", "original_value": "26021", "match": true, "original_sign_proof": null}, {"metric": "property_plant_equipment", "source_cell": [19, 3], "value": "204966", "original_value": "204966", "match": true, "original_sign_proof": null}, {"metric": "property_plant_equipment", "source_cell": [19, 7], "value": "135591", "original_value": "135591", "match": true, "original_sign_proof": null}, {"metric": "goodwill", "source_cell": [22, 3], "value": "119509", "original_value": "119509", "match": true, "original_sign_proof": null}, {"metric": "goodwill", "source_cell": [22, 7], "value": "119220", "original_value": "119220", "match": true, "original_sign_proof": null}, {"metric": "intangible_assets", "source_cell": [23, 3], "value": "22604", "original_value": "22604", "match": true, "original_sign_proof": null}, {"metric": "intangible_assets", "source_cell": [23, 7], "value": "27597", "original_value": "27597", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 26, "candidates": 9, "gaps": [{"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}], "source_checks": [{"metric": "cfo_operating", "source_cell": [25, 3], "value": "136162", "original_value": "136162", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 7], "value": "118548", "original_value": "118548", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 11], "value": "87582", "original_value": "87582", "match": true, "original_sign_proof": null}, {"metric": "cfi_investing", "source_cell": [50, 3], "value": "-72599", "original_value": "-72599", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 7], "value": "-96970", "original_value": "-96970", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 11], "value": "-22680", "original_value": "-22680", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 3], "value": "-51699", "original_value": "-51699", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 7], "value": "-37757", "original_value": "-37757", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 11], "value": "-43935", "original_value": "-43935", "match": true, "original_sign_proof": "下一原格独立右括号"}]}
{"model": "deepseek-flash", "calls": 3, "failed": 0, "grounded": 49, "source_mismatch": 0, "unchanged": true, "checks": {"model_batches_completed": true, "every_selected_table_has_grounded_fact": true, "original_cells_match": true, "production_unchanged": true}, "http_results": [{"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 2496, "completion_tokens": 321, "total_tokens": 2817, "prompt_tokens_details": {"cached_tokens": 384}, "prompt_cache_hit_tokens": 384, "prompt_cache_miss_tokens": 2112}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3256, "completion_tokens": 333, "total_tokens": 3589, "prompt_tokens_details": {"cached_tokens": 512}, "prompt_cache_hit_tokens": 512, "prompt_cache_miss_tokens": 2744}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3945, "completion_tokens": 505, "total_tokens": 4450, "prompt_tokens_details": {"cached_tokens": 256}, "prompt_cache_hit_tokens": 256, "prompt_cache_miss_tokens": 3689}, "finish": ["stop"], "reasoning_length": [null]}]}

```

## LLM 生产代码及实测工具静态检查

- 开始时间（UTC）：`2026-10-03T07:51:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app/llm/client.py app/facts/llm_extractor.py tests/test_facts_llm_extractor.py tests/test_llm_deepseek_completion.py ../scripts/p2_llm_live_acceptance.py`
- 退出码：`1`

```text
F401 [*] `decimal.Decimal` imported but unused
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:9:21
   |
 7 | import sys
 8 | from dataclasses import asdict
 9 | from decimal import Decimal
   |                     ^^^^^^^
10 | from pathlib import Path
   |
help: Remove unused import: `decimal.Decimal`
  |
8 | from dataclasses import asdict
  - from decimal import Decimal
9 | from pathlib import Path
  |

E501 Line too long (158 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_llm_live_acceptance.py:185:64
    |
183 | …
184 | …
185 | … 格绑定；不替代人工金标准或核心业务评分；HTTP记录省略推理文本，仅保留长度/摘要，不记录鉴权头",
    |                                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
186 | …
187 | …
    |

Found 2 errors.
[*] 1 fixable with the `--fix` option.

```

## 生产模块全量类型检查

- 开始时间（UTC）：`2026-10-03T07:51:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app migrations`
- 退出码：`0`

```text
pyproject.toml: note: unused section(s): module = ['tests', 'tests.*']
Success: no issues found in 115 source files

```

## 修复后在线实测边界

| 原主表序号 | 原格绑定事实 | 明示拒绝缺口 | 原格数值差异 |
|---|---|---|---|
| 主表 23 | 20 | 0 | 0 |
| 主表 25 | 20 | 0 | 0 |
| 主表 26 | 9 | 11 | 0 |

实际三批响应正常结束，所有选表有绑定事实；现金流额外指标建议缺少映射证据，仍明确留缺口。
线上通道专项通过不表示这些缺口计为通过，也不改变核心统一入口的业务评分。

## 完整 LLM 回归复验

- 开始时间（UTC）：`2026-10-03T07:53:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_llm_deepseek_completion.py tests/test_facts_llm_extractor.py -q --no-cov`
- 退出码：`0`

```text
............                                                             [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## 生产与实测工具 Ruff 复核

- 开始时间（UTC）：`2026-10-03T07:53:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app/llm/client.py app/facts/llm_extractor.py tests/test_facts_llm_extractor.py tests/test_llm_deepseek_completion.py ../scripts/p2_llm_live_acceptance.py`
- 退出码：`0`

```text
All checks passed!

```

## LLM 两项真实缺陷修复阶段本地提交及完整钩子

- 开始时间（UTC）：`2026-10-03T07:53:09+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit -F backend/var/p2-data/llm-stage-commit.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791013990-36284.
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791013990-36284.
[main 2413ef1] fix(p2): 修复 DeepSeek 思考截断与稀疏主表坐标建议
 13 files changed, 5427 insertions(+), 9 deletions(-)
 create mode 100644 backend/tests/test_llm_deepseek_completion.py
 create mode 100644 docs/reviews/2026-10-03-p2-llm-acceptance.md
 create mode 100644 docs/reviews/p2-llm-v1/coordinates-failure.json
 create mode 100644 docs/reviews/p2-llm-v1/indexed-success.json
 create mode 100644 docs/reviews/p2-llm-v1/ledger.json
 create mode 100644 scripts/p2_llm_live_acceptance.py

```

## 确定性抽取最终候选真实在线模型复验

- 开始时间（UTC）：`2026-10-03T09:16:45+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_llm_live_acceptance.py --manifest backend/tests/fixtures/p2/p2-gold-v1.json --out-dir backend/var/p2-data/live-llm-final-extraction-v1`
- 退出码：`2`

```text
usage: p2_llm_live_acceptance.py [-h] --out-dir OUT_DIR [--table TABLE]
p2_llm_live_acceptance.py: error: unrecognized arguments: --manifest backend/tests/fixtures/p2/p2-gold-v1.json

```

## 确定性抽取最终候选真实在线模型复验（实际CLI参数）

- 开始时间（UTC）：`2026-10-03T09:17:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_llm_live_acceptance.py --out-dir backend/var/p2-data/live-llm-final-extraction-v1`
- 退出码：`0`

```text
llm_structured_json_object_fallback
{"table_ordinal": 23, "candidates": 33, "gaps": [{"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}], "source_checks": [{"metric": "net_income", "source_cell": [36, 3], "value": "101832", "original_value": "101832", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 7], "value": "88136", "original_value": "88136", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 11], "value": "72361", "original_value": "72361", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 3], "value": "281724", "original_value": "281724", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 7], "value": "245122", "original_value": "245122", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 11], "value": "211915", "original_value": "211915", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 3], "value": "87831", "original_value": "87831", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 7], "value": "74114", "original_value": "74114", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 11], "value": "65863", "original_value": "65863", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 3], "value": "193893", "original_value": "193893", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 7], "value": "171008", "original_value": "171008", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 11], "value": "146052", "original_value": "146052", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 3], "value": "32488", "original_value": "32488", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 7], "value": "29510", "original_value": "29510", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 11], "value": "27195", "original_value": "27195", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 3], "value": "25654", "original_value": "25654", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 7], "value": "24456", "original_value": "24456", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 11], "value": "22759", "original_value": "22759", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 3], "value": "7223", "original_value": "7223", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 7], "value": "7609", "original_value": "7609", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 11], "value": "7575", "original_value": "7575", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 3], "value": "128528", "original_value": "128528", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 7], "value": "109433", "original_value": "109433", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 11], "value": "88523", "original_value": "88523", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 3], "value": "21795", "original_value": "21795", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 7], "value": "19651", "original_value": "19651", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 11], "value": "16950", "original_value": "16950", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 3], "value": "13.70", "original_value": "13.70", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 7], "value": "11.86", "original_value": "11.86", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 11], "value": "9.72", "original_value": "9.72", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 3], "value": "13.64", "original_value": "13.64", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 7], "value": "11.80", "original_value": "11.80", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 11], "value": "9.68", "original_value": "9.68", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 25, "candidates": 19, "gaps": [{"label": "short_term_borrowings", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 33}], "source_checks": [{"metric": "cash_and_equivalents", "source_cell": [8, 3], "value": "30242", "original_value": "30242", "match": true, "original_sign_proof": null}, {"metric": "short_term_investments", "source_cell": [9, 3], "value": "64323", "original_value": "64323", "match": true, "original_sign_proof": null}, {"metric": "accounts_receivable_net", "source_cell": [13, 3], "value": "69905", "original_value": "69905", "match": true, "original_sign_proof": null}, {"metric": "inventories", "source_cell": [14, 3], "value": "938", "original_value": "938", "match": true, "original_sign_proof": null}, {"metric": "other_current_assets", "source_cell": [15, 3], "value": "25723", "original_value": "25723", "match": true, "original_sign_proof": null}, {"metric": "total_current_assets", "source_cell": [18, 3], "value": "191131", "original_value": "191131", "match": true, "original_sign_proof": null}, {"metric": "property_plant_equipment", "source_cell": [19, 3], "value": "204966", "original_value": "204966", "match": true, "original_sign_proof": null}, {"metric": "goodwill", "source_cell": [22, 3], "value": "119509", "original_value": "119509", "match": true, "original_sign_proof": null}, {"metric": "intangible_assets", "source_cell": [23, 3], "value": "22604", "original_value": "22604", "match": true, "original_sign_proof": null}, {"metric": "total_assets", "source_cell": [27, 3], "value": "619003", "original_value": "619003", "match": true, "original_sign_proof": null}, {"metric": "accounts_payable", "source_cell": [32, 3], "value": "27724", "original_value": "27724", "match": true, "original_sign_proof": null}, {"metric": "total_current_liabilities", "source_cell": [41, 3], "value": "141218", "original_value": "141218", "match": true, "original_sign_proof": null}, {"metric": "long_term_debt", "source_cell": [42, 3], "value": "40152", "original_value": "40152", "match": true, "original_sign_proof": null}, {"metric": "total_liabilities", "source_cell": [50, 3], "value": "275524", "original_value": "275524", "match": true, "original_sign_proof": null}, {"metric": "additional_paid_in_capital", "source_cell": [55, 3], "value": "109095", "original_value": "109095", "match": true, "original_sign_proof": null}, {"metric": "retained_earnings", "source_cell": [56, 3], "value": "237731", "original_value": "237731", "match": true, "original_sign_proof": null}, {"metric": "accumulated_other_comprehensive", "source_cell": [57, 3], "value": "-3347", "original_value": "-3347", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "total_equity", "source_cell": [60, 3], "value": "343479", "original_value": "343479", "match": true, "original_sign_proof": null}, {"metric": "total_liabilities_and_equity", "source_cell": [63, 3], "value": "619003", "original_value": "619003", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 26, "candidates": 9, "gaps": [{"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}], "source_checks": [{"metric": "cfo_operating", "source_cell": [25, 3], "value": "136162", "original_value": "136162", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 7], "value": "118548", "original_value": "118548", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 11], "value": "87582", "original_value": "87582", "match": true, "original_sign_proof": null}, {"metric": "cfi_investing", "source_cell": [50, 3], "value": "-72599", "original_value": "-72599", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 7], "value": "-96970", "original_value": "-96970", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 11], "value": "-22680", "original_value": "-22680", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 3], "value": "-51699", "original_value": "-51699", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 7], "value": "-37757", "original_value": "-37757", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 11], "value": "-43935", "original_value": "-43935", "match": true, "original_sign_proof": "下一原格独立右括号"}]}
{"model": "deepseek-flash", "calls": 3, "failed": 0, "grounded": 61, "source_mismatch": 0, "unchanged": true, "checks": {"model_batches_completed": true, "every_selected_table_has_grounded_fact": true, "original_cells_match": true, "production_unchanged": true}, "http_results": [{"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 2496, "completion_tokens": 580, "total_tokens": 3076, "prompt_tokens_details": {"cached_tokens": 2304}, "prompt_cache_hit_tokens": 2304, "prompt_cache_miss_tokens": 192}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3256, "completion_tokens": 486, "total_tokens": 3742, "prompt_tokens_details": {"cached_tokens": 3072}, "prompt_cache_hit_tokens": 3072, "prompt_cache_miss_tokens": 184}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3945, "completion_tokens": 505, "total_tokens": 4450, "prompt_tokens_details": {"cached_tokens": 3712}, "prompt_cache_hit_tokens": 3712, "prompt_cache_miss_tokens": 233}, "finish": ["stop"], "reasoning_length": [null]}]}

```

## 最终扩展及续页修复候选真实DeepSeek三主表重验

- 开始时间（UTC）：`2026-10-03T10:22:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_llm_live_acceptance.py --out-dir backend/var/p2-data/live-llm-final-extension-v1`
- 退出码：`0`

```text
llm_structured_json_object_fallback
{"table_ordinal": 23, "candidates": 33, "gaps": [{"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}, {"label": "income_before_tax", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 23, "row": 32}], "source_checks": [{"metric": "total_revenue", "source_cell": [11, 3], "value": "281724", "original_value": "281724", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 7], "value": "245122", "original_value": "245122", "match": true, "original_sign_proof": null}, {"metric": "total_revenue", "source_cell": [11, 11], "value": "211915", "original_value": "211915", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 3], "value": "87831", "original_value": "87831", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 7], "value": "74114", "original_value": "74114", "match": true, "original_sign_proof": null}, {"metric": "cost_of_revenue", "source_cell": [19, 11], "value": "65863", "original_value": "65863", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 3], "value": "193893", "original_value": "193893", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 7], "value": "171008", "original_value": "171008", "match": true, "original_sign_proof": null}, {"metric": "gross_profit", "source_cell": [22, 11], "value": "146052", "original_value": "146052", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 3], "value": "32488", "original_value": "32488", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 7], "value": "29510", "original_value": "29510", "match": true, "original_sign_proof": null}, {"metric": "research_and_development", "source_cell": [23, 11], "value": "27195", "original_value": "27195", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 3], "value": "25654", "original_value": "25654", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 7], "value": "24456", "original_value": "24456", "match": true, "original_sign_proof": null}, {"metric": "marketing", "source_cell": [24, 11], "value": "22759", "original_value": "22759", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 3], "value": "7223", "original_value": "7223", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 7], "value": "7609", "original_value": "7609", "match": true, "original_sign_proof": null}, {"metric": "general_and_administrative", "source_cell": [25, 11], "value": "7575", "original_value": "7575", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 3], "value": "128528", "original_value": "128528", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 7], "value": "109433", "original_value": "109433", "match": true, "original_sign_proof": null}, {"metric": "operating_income", "source_cell": [28, 11], "value": "88523", "original_value": "88523", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 3], "value": "21795", "original_value": "21795", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 7], "value": "19651", "original_value": "19651", "match": true, "original_sign_proof": null}, {"metric": "income_tax_expense", "source_cell": [33, 11], "value": "16950", "original_value": "16950", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 3], "value": "101832", "original_value": "101832", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 7], "value": "88136", "original_value": "88136", "match": true, "original_sign_proof": null}, {"metric": "net_income", "source_cell": [36, 11], "value": "72361", "original_value": "72361", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 3], "value": "13.70", "original_value": "13.70", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 7], "value": "11.86", "original_value": "11.86", "match": true, "original_sign_proof": null}, {"metric": "basic_eps", "source_cell": [40, 11], "value": "9.72", "original_value": "9.72", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 3], "value": "13.64", "original_value": "13.64", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 7], "value": "11.80", "original_value": "11.80", "match": true, "original_sign_proof": null}, {"metric": "diluted_eps", "source_cell": [41, 11], "value": "9.68", "original_value": "9.68", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 25, "candidates": 17, "gaps": [{"label": "other_assets", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 24}, {"label": "short_term_borrowings", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 34}, {"label": "contract_liabilities", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 25, "row": 37}], "source_checks": [{"metric": "cash_and_equivalents", "source_cell": [8, 3], "value": "30242", "original_value": "30242", "match": true, "original_sign_proof": null}, {"metric": "short_term_investments", "source_cell": [9, 3], "value": "64323", "original_value": "64323", "match": true, "original_sign_proof": null}, {"metric": "accounts_receivable_net", "source_cell": [13, 3], "value": "69905", "original_value": "69905", "match": true, "original_sign_proof": null}, {"metric": "inventories", "source_cell": [14, 3], "value": "938", "original_value": "938", "match": true, "original_sign_proof": null}, {"metric": "other_current_assets", "source_cell": [15, 3], "value": "25723", "original_value": "25723", "match": true, "original_sign_proof": null}, {"metric": "total_current_assets", "source_cell": [18, 3], "value": "191131", "original_value": "191131", "match": true, "original_sign_proof": null}, {"metric": "property_plant_equipment", "source_cell": [19, 3], "value": "204966", "original_value": "204966", "match": true, "original_sign_proof": null}, {"metric": "goodwill", "source_cell": [22, 3], "value": "119509", "original_value": "119509", "match": true, "original_sign_proof": null}, {"metric": "intangible_assets", "source_cell": [23, 3], "value": "22604", "original_value": "22604", "match": true, "original_sign_proof": null}, {"metric": "total_assets", "source_cell": [27, 3], "value": "619003", "original_value": "619003", "match": true, "original_sign_proof": null}, {"metric": "accounts_payable", "source_cell": [32, 3], "value": "27724", "original_value": "27724", "match": true, "original_sign_proof": null}, {"metric": "total_current_liabilities", "source_cell": [41, 3], "value": "141218", "original_value": "141218", "match": true, "original_sign_proof": null}, {"metric": "long_term_debt", "source_cell": [42, 3], "value": "40152", "original_value": "40152", "match": true, "original_sign_proof": null}, {"metric": "other_long_term_liabilities", "source_cell": [47, 3], "value": "45186", "original_value": "45186", "match": true, "original_sign_proof": null}, {"metric": "total_liabilities", "source_cell": [50, 3], "value": "275524", "original_value": "275524", "match": true, "original_sign_proof": null}, {"metric": "additional_paid_in_capital", "source_cell": [55, 3], "value": "109095", "original_value": "109095", "match": true, "original_sign_proof": null}, {"metric": "retained_earnings", "source_cell": [56, 3], "value": "237731", "original_value": "237731", "match": true, "original_sign_proof": null}]}
llm_structured_json_object_fallback
{"table_ordinal": 26, "candidates": 9, "gaps": [{"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "net_change_in_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 56}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_end_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 60}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "cash_at_beginning_of_period", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 57}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}, {"label": "fx_effect_on_cash", "reason": "LLM 标签映射缺少词表或源格 XBRL 概念证据", "table_ordinal": 26, "row": 53}], "source_checks": [{"metric": "cfo_operating", "source_cell": [25, 3], "value": "136162", "original_value": "136162", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 7], "value": "118548", "original_value": "118548", "match": true, "original_sign_proof": null}, {"metric": "cfo_operating", "source_cell": [25, 11], "value": "87582", "original_value": "87582", "match": true, "original_sign_proof": null}, {"metric": "cfi_investing", "source_cell": [50, 3], "value": "-72599", "original_value": "-72599", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 7], "value": "-96970", "original_value": "-96970", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cfi_investing", "source_cell": [50, 11], "value": "-22680", "original_value": "-22680", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 3], "value": "-51699", "original_value": "-51699", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 7], "value": "-37757", "original_value": "-37757", "match": true, "original_sign_proof": "下一原格独立右括号"}, {"metric": "cff_financing", "source_cell": [38, 11], "value": "-43935", "original_value": "-43935", "match": true, "original_sign_proof": "下一原格独立右括号"}]}
{"model": "deepseek-flash", "calls": 3, "failed": 0, "grounded": 59, "source_mismatch": 0, "unchanged": true, "checks": {"model_batches_completed": true, "every_selected_table_has_grounded_fact": true, "original_cells_match": true, "production_unchanged": true}, "http_results": [{"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 2496, "completion_tokens": 580, "total_tokens": 3076, "prompt_tokens_details": {"cached_tokens": 2304}, "prompt_cache_hit_tokens": 2304, "prompt_cache_miss_tokens": 192}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3256, "completion_tokens": 337, "total_tokens": 3593, "prompt_tokens_details": {"cached_tokens": 3072}, "prompt_cache_hit_tokens": 3072, "prompt_cache_miss_tokens": 184}, "finish": ["stop"], "reasoning_length": [null]}, {"status": 400, "usage": null, "finish": [], "reasoning_length": []}, {"status": 200, "usage": {"prompt_tokens": 3945, "completion_tokens": 505, "total_tokens": 4450, "prompt_tokens_details": {"cached_tokens": 3712}, "prompt_cache_hit_tokens": 3712, "prompt_cache_miss_tokens": 233}, "finish": ["stop"], "reasoning_length": [null]}]}

```
