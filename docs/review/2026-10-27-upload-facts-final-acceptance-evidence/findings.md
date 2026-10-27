# 最终验收发现与修正

| 发现 | 可复现证据与影响 | 修正及回归 |
| --- | --- | --- |
| F-12：未验证状态未进入报告 | before/source-input-summary.json：CVX快照113事实，54 match／59 no_data；RBRK 78事实，52 match／26 no_data；两报告输入质量均completed，Markdown无未验证提示。before目录保留原输入及报告，可用analyze_diligence/render_diligence重放。 | 新输入v2／报告v3携带逐事实状态，数字与派生输入显示对应核验结果；有未验证输入时输入质量unassessed、报告degraded。test_upload_report_validation覆盖真实两源、派生值、篡改、舍入差异、新默认及显式旧版逐字重放。 |
| F-13：范围超过工作流容量时内部错误 | inputs/CVX.json有13个年度／季度／余额期间；原POST /runs在business_goal→Goal构造抛Pydantic ValidationError，未转换为业务参数错误。 | 保持12期间上限，创建前明确参数错误、不创建run；真实API负向结果见scope-rejection.json。年度报告另冻结5个年度／年末期间，未将季度混入报告范围。 |

原事实及报告封存结果不改写。两个修正均在本次“最后一阶段”授权范围内完成；不新增财务Gold、比较阈值、供应商费用或生产资格。
