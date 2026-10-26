# 自动事实生产运行说明

仅在独立开发实例完成 `20261026_1200_upload_facts` 迁移后启用；业务连接使用该实例受限 writer，不把维护连接配置给应用。默认 `auto_facts_enabled=false` 保留旧实例行为，不自动迁移或补产冻结库。

```yaml
ingest:
  auto_facts_enabled: true
  issuer_catalog_file: var/registered-catalog/company-tickers.json
  issuer_catalog_sha256: <本地已登记名录的SHA256>
```

名录文件为已有官方 SEC ticker JSON，路径与摘要必须同时指定；相对路径锚定 backend。没有名录时仍可识别文件中的明确 CIK，普通 PDF 的名字／证券映射须有已登记名录。不自动下载或静默更新目录。当前名录无交易所字段，PDF 内交易所声明不因此变成独立核验结果。

| 操作 | 入口及结果 |
| --- | --- |
| 正常上传 | `POST /api/v1/documents`；保持原上传接口。解析提交后自动登记并调度事实作业，摄取进度的 `facts.job_id` 指向独立状态 |
| 文档事实状态 | `GET /api/v1/documents/{doc_id}/fact-production` |
| 作业状态 | `GET /api/v1/fact-production-jobs/{job_id}`；含主体证据、版本、源摘要、attempt、result 和 error，不返回整个解析快照 |
| 事件重放 | `GET /api/v1/fact-production-jobs/{job_id}/events?after=0`；序号单调，最多 1000 条，可按 after 翻页 |
| 主体确认 | `POST /api/v1/fact-production-jobs/{job_id}/confirm-entity`；仅 awaiting_entity，成功后自动续跑 |
| 失败重试 | `POST /api/v1/fact-production-jobs/{job_id}/resume`；沿用原输入，版本变化拒绝重试，成功作业不重复写事实 |
| 指定历史补产 | `POST /api/v1/documents/{doc_id}/fact-production`；先登记持久作业再异步准备，须有原上传字节并核对旧 L1，不扫描整库 |

正常状态为 `pending → running → succeeded`；主体不明转 `awaiting_entity`，确认后回到 pending；技术错误为 failed。succeeded 表示生产过程完成，仍须查看写入数／缺口／冲突和第二来源状态，不能把零事实或 no_data 当成业务验收通过。

确认请求示意：

```json
{
  "namespace": "sec-cik",
  "value": "<确认的CIK>",
  "name": "<新公司所需正式名称>",
  "actor": "<调用方操作者声明>",
  "reason": "<核对依据>",
  "entity_id": null
}
```

已有公司可提供 entity_id；命名空间还支持 cn-sse／cn-szse／cn-bse，对应明确证券代码及交易所。人工确认不能覆盖文件中的明确 CIK／证券代码／交易所，不静默迁移已产事实。actor 是调用方声明，不是认证身份或独立金融复核、画像回执、生产批准；此开发 API 不新增通用认证能力。

新上传保存原解析快照；历史补产保存原上传引用、文件摘要及处理版本，在后台重放同版本并核对旧表／源格。重启扫描只消费已登记 pending／running 作业，不自动补产旧文档。模型及主动外联均关闭，缺独立来源保留 no_data；现有事实冲突与读侧资格规则不变。
