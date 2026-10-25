# P5 R10 三案实际输入执行准备

承接 [P2 PDF 主表修复](2026-10-25-p2-pdf-text-alignment.md)和[交接文档](2026-10-25-p2-p5-handoff.md)。本阶段已准备 SentinelOne、Okta、CrowdStrike 的独立工程执行包、新专用库及受限角色；**真实工程摄取尚未启动，实际事实与快照尚未验收**。Rubrik 的旧批次保持原样。

## 最终有效结果

精确结果由[准备摘要](../review/2026-10-25-p5-r10-peer-admission-evidence/preparation-summary.json)、[空库只读验收](../review/2026-10-25-p5-r10-peer-admission-evidence/database-ready.json)及真实 pytest JUnit 报告生成。

| 项目 | 本阶段结果 |
| --- | --- |
| 固定原件 | 3 份，复核既有原件字节及 SHA-256；未增加来源家族 |
| 预期当前主表候选 | SentinelOne 4、Okta 3、CrowdStrike 3；含 1 个同值重复，预期唯一事实 9 条，尚未落库 |
| 执行包 | 258 文件，包含清单自身；257 文件摘要登记在清单内，另校验清单摘要 |
| 原生产品版本 | `e4439f3`，本批未改产品代码、迁移或依赖 |
| 定向预检 | 35 通过／0 失败／0 错误／0 跳过，JUnit 1.763 秒 |
| 新库独立 reader 验收 | 作业 0、文档 0、事实 0、主体 0、向量 0，实际事务只读 |
| 受限角色 | 2 个均无超级用户、建库、建角色或复制能力；reader 无事实 INSERT，writer 无 public 建表权限 |
| 维护凭证复制／模型发送／新增 Gold／同业准入 | 0／0／0／0 |
| 真实工程摄取／快照 | 尚未启动／0 份已验证，不记为准入完成 |

预检使用既有完整原件测量得到的真实候选，验证候选字段和原件篡改拒绝、真实工程身份、旧库拒绝、外网连接拒绝、Windows 事件循环初始化顺序及 ORM `value_num` 列。它不替代三案原生持久摄取。先前产品全文回归结果仅在产品代码、依赖及原件未变化的范围复用，没有重复宣称本次跑过完整后端测试。

## 执行环境与入口

- 专用库：`192.168.100.128:5432/fintrace_p5_r10_peers_76f4cd215851427e`；受限角色、工程 SID 和依赖以[环境计划](../review/2026-10-25-p5-r10-peer-admission-evidence/environment-plan.json)及[运行清单](../review/2026-10-25-p5-r10-peer-admission-evidence/runtime-manifest.json)为准。
- 负责人准备目录：`backend/var/p5-r10-peer-admission-20261025`。维护连接只用于建库、迁移及配置角色；传输包只含本批受限 writer/reader，不含维护连接。
- 工程执行目录：`D:/fintrace-engineering/p5-r10-peer-admission-20261025/execution`，须由 SID 尾号 `1011` 的实际工程令牌创建。负责人预检使用工程解释器，但实际 Windows 身份仍是负责人，不能当作工程执行证据。
- 可提交证据与脚本入口：[证据 README](../review/2026-10-25-p5-r10-peer-admission-evidence/README.md)。数据库及私有原件、日志均保留，不为推进更换目标或覆盖旧批次。

真实工程 PowerShell 进程仍存在，但安全提示符探针没有可靠读到空闲提示符，未发送按键。交接明确要求不盲目向窗口代输；已请求用户在既有已登录工程终端执行以下命令，不需要再次登录或提供账户密码：

```powershell
& 'D:\fintrace-engineering\p5-r10-peer-admission-bootstrap-20261025.ps1'
```

工程脚本创建本批受限目录并等待验包。负责人使用 `deploy.ps1` 验证创建收据、工程所有者及 DACL 白名单，以原生 `Copy-Item` 传输并校验全部摘要及受限凭证，再释放启动标记。启动器只接受真实工程 SID，失败不自动重试；作业检查点和失败收据保留，必须先核对原作业及原库状态。

## 后继验收及边界

实际作业完成后，收集三个分案收据、全批真实身份收据、独立 reader 的环境指纹和三份快照；核对 3 成功作业、9 主表事实、SentinelOne 同值去重 1、其余拒收/冲突/缺口 0，再做只读回查和 Decimal28/Fraction 独立算式。只有真实结果齐全才能关闭本批输入缺口。

本阶段未采纳 ADR-0063，没有新增 ReportingProfile 或 ReviewReceipt，没有选择规模带、最少 peers、IQR 参数或阈值。业务／成本／经济集团可比性、三份 M4 目标、P3/P4、M5 与生产资格保持原有边界。
