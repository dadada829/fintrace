# Windows 宿主身份隔离记录（P3 Holdout 前置门）

2026-10-12，按 [owner-host-isolation-v1](../evaluation/p3/owner-host-isolation-v1.md) 完成宿主侧负责人/工程身份分离，并从工程身份实测 5 项核验，全部通过。

| 项 | 实际结果 |
|---|---|
| 准备 | `scripts/p3_prepare_host_isolation.ps1`（wyh30 管理员执行）：建 `fintrace-engineering` 普通用户（仅 Users 组）、`D:\fintrace-engineering` 工程副本（git clone 已提交代码）、VM 目录 30 项 + root 私钥 Deny ACL；准备收据 `host-setup-receipt.json`（`isolation_verified=false` 为脚本初始态，本记录即其实质证明） |
| 核验 1 | root 私钥与 VM 磁盘文件：**拒绝访问**（ACL 生效，非“找不到”） |
| 核验 2 | root SSH：`Identity file not accessible: Permission denied`（私钥加载层即拒，未进入认证）；Docker：CommandNotFound |
| 核验 3 | 工程身份 SSH：`uid=1000(fintrace-engineer)`，非 root |
| 核验 4 | 私有目录 `/root/fintrace-p3-holdout`：权限不够；holdout 库：工程身份无任何数据库客户端（VM 实测连 root 也无 psql/python3）+ 15433 仅绑 127.0.0.1 外部不可达 + 凭证只在 root 私有目录（组合拒绝） |
| 核验 5 | 负责人入口保留：root SSH `uid=0(root)` |

逐项命令、预期、实际输出、执行身份与证据来源见
[isolation-record.json](./2026-10-12-host-isolation-evidence/isolation-record.json)。

## 未决项（不阻塞宿主隔离结论，填 gates 绑定前建议补录）

1. 核验 4b 的 `Test-NetConnection` 与 `ls /root` 原始输出待补录（当前为负责人报告结果）；
2. 核验 5 的 VMware 控制台半项待负责人在 wyh30 实际打开一次 VM 确认；
3. 核验 3 的“公开只读目标正向访问”半项待工程身份获得公开只读凭证后补验。

## 边界声明

- 本记录只证明 **Windows 宿主侧**身份隔离；CentOS 侧 runner/scorer/engineer 三方 UID 不重合、工程 UID 无 root 的 Boundary，由 `p3_seal_holdout.py` 在私有封存时另行落盘。
- 工程身份与负责人身份共用宿主与 IP；本边界不依赖“VMX 正被占用”或单一来源 IP 这类临时状态。
- 若另有负责人 root 密钥、VM 备份或其他管理入口，须同样隔离并纳入重新审计，否则本记录不扩大覆盖范围。
- 记录 sha256 供 `Boundary.privileged_engineering_access_absent_record_sha256` 与 gates 第 8 个绑定 `isolation_roles_logs_and_consumption_entry_sha256` 引用；引用时以定稿字节为准。
