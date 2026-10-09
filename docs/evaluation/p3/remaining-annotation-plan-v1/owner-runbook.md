# 负责人私有标注安排：40 条正例与 21 条负例

本包只有元数据分配，私有已标注问题为 **0**。来源为已经核对的六份文件，不需要重新下载。采用[原冻结指南](../annotation-guide-v1.md)、[已冻结跨页补充](../public-train-dev-160-reviewed-v1/annotation-guide-continuation-v1.md)及[资格版文档计划](../holdout-qualification-v1/document-split-v2.json)。

| 私有文档 | Structured | Table | Narrative | Diagnostic | 合计 |
|---|---:|---:|---:|---:|---:|
| Salesforce 2024 / crm-2024 | 2 | 2 | 2 | 1 | 7 |
| IBM 2024 / ibm-2024 | 2 | 2 | 1 | 2 | 7 |
| Visa 2024 / v-2024 | 2 | 1 | 2 | 1 | 6 |
| 兴业银行 2023 / ashare-601166-2023 | 2 | 2 | 2 | 1 | 7 |
| 海康威视 2023 / ashare-002415-2023 | 2 | 2 | 1 | 2 | 7 |
| 万华化学 2023 / ashare-600309-2023 | 2 | 1 | 2 | 1 | 6 |
| 合计 | 12 | 10 | 10 | 8 | 40 |

SEC/en 20，A_SHARE/zh 20；每份至少覆盖四类题目。七类负例每类 3 条，共 21 条，另行标注，不占正例分母。逐条分配见[owner-assignment-plan.json](./owner-assignment-plan.json)。分配没有私有问题、引文或答案，`not_authored` 不表示题目已完成。

在 CentOS 的负责人控制台操作，使用原有 root 登录入口。既有报告目录为 `/root/fintrace-p3-holdout/incoming`；原六份来源摘要见[核验清单](../holdout-qualification-v1/private-source-inventory.json)。可在控制台创建本次专用标注目录：

```bash
umask 077
install -d -m 700 /root/fintrace-p3-holdout/annotations-v1
```

1. 对每份原文件先核对字节 SHA-256；按照分配独立阅读原报告并提出自然问题。SEC 用原 DOM，PDF 用原生字层及实际页图。生产解析结果只用于确认实际锚点和后续 binding，不能产生数值真值。
2. 对每题记录完整财务身份、原始引用、真实定位及所有必需证据组。Structured 计算保存独立输入及公式角色；Diagnostic 并列要求事实与披露，不推测因果。跨页表只有完整连续原表核验成立后，才使用前页真实期间格。
3. 单独标注七类负例，并证明每条前提在允许的全部文档和实际 corpus 中成立。未知指标、未知单位和输入身份要有明确理由；报告空白不标成零。真实零格或有明确语义的真实输入推导均须独立核对，不能仅为凑数量创建虚假缺项。
4. 由独立复核者对照原报告逐条检查。歧义按指南裁决，未解决则保留 pending，不计通过。正文、问题、引用、答案和逐题结果全部留在私有目录。
5. 使用[Gold schema](../gold-v1.schema.json)、[来源目录 schema](../evidence-match-source-v1.schema.json)和[访问清单 schema](../gold-access-v1.schema.json)组织 `gold.json`、`sources.json`、`gold.access.json`。Holdout 的 Gold Document `exposure` 使用 `unseen`；文档计划中的资格字段为 `owner_certified_unseen`，二者是不同 schema，不混填。初次标注 `purpose=pilot`、`binding=unbound`，不要将仅 40 条私有子集声明为完整正式 200 条。
6. 在负责人验证环境中校验这些私有文件，访问清单为 `sealed_holdout` / `prepared_by=project_owner`，绑定 Gold 字节摘要；文件留 root-owned 0600，目录 0700。验证器的逐题报错也只留在私有环境，不能粘贴回工程聊天。尚未更新的 VM 固定运行镜像不能视为已加载本次新标注和指南。
7. 真正完成后，只返回[匿名收据模板](./owner-response-template.json)中的聚合计数、问题/来源/复核包摘要及实际状态。不要返回私有 JSON 本体、引文、答案或逐题错误。收据是准备声明，不代替 live isolation、数据库 guard 或正式评分。

当前已按用户要求保留 root SSH，同一宿主机仍可管理 VM；正式隔离状态继续开放。此次标注准备不会修改 SSH、账户、DB 凭据或既有账本，也不运行 `seal`、`candidate` 或 `score`。标注完成后，完整题集、负例、协议采纳、隔离及 Task 5/6 binding/guard 齐全，才可进入正式密封与 ceiling。
