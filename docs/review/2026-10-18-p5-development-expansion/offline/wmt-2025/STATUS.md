# 不合格的首次收入口径试跑

本目录保留初次显式选择 `total_revenue` 的原始结果，不作为当前开发候选或财务异常正例。
WMT 的该组毛利使用 net sales 口径，误用含会员费的 total revenues 产生三次 R04 误报。
已经核对同期间的 net sales、Cost of sales、Gross profit(2) 原始源格，并使用显式 `net_sales` 政策生成
[更正包](../wmt-2025-net-sales/manifest.json)，三次 R04 结果均为 clear。
原试跑未改写；其余重大性、同业资格和独立 gold 仍未获批准。
