# 同一宿主机上的工程与管理员身份分离

> **2026-10-12 更新（执行结果，先读本块）**：本文下述"当前尚未执行，只完成语法检查"
> 为计划时点状态，已被实际执行取代。`scripts/p3_prepare_host_isolation.ps1` 已由负责人在
> 管理员 PowerShell 实际执行：独立普通工程账户 `fintrace-engineering`（仅 Users 组）已建、
> 工程副本 `D:\fintrace-engineering` 已生成、VM 目录 30 项与 root 私钥的 Deny ACL 已应用；
> 工程身份已生成自有 SSH 密钥，公钥由负责人授权到 CentOS `fintrace-engineer`（root 未动）。
> 从工程身份实测 5 项核验全部通过（root 私钥/VM 文件 ACL 拒绝、root SSH 拒、Docker 拒、
> 工程身份 UID 1000、私有目录与 holdout 库组合拒绝、负责人 root 入口保留），
> 逐项命令与实际输出见[宿主隔离记录](../../review/2026-10-12-host-isolation.md)。
>
> **仍未关闭**：CentOS 侧 runner/scorer/engineer 三方 UID 分离的 Boundary 由
> `p3_seal_holdout.py` 在私有封存时落盘；3 个补录项（4b 原始输出、VMware 控制台半项、
> 公开只读正向访问）见隔离记录；私有语料仍为 0/0/0 未生产。记录 sha256 供
> `Boundary.privileged_engineering_access_absent_record_sha256` 与 gates 第 8 个绑定引用，
> 以定稿字节为准。

2026-10-12 实测有两个独立缺口：当前工程进程能以现有密钥 SSH 到 CentOS root（UID 0），
也能以写权限打开正在运行的 `D:\VMimages\CentOS7-1\CentOS 7 64 位.vmx`。
打开权限探针没有写入任何字节。当前宿主身份为 `WYH\wyh30`，没有提权管理员令牌。
普通 guest 工程账户 UID 1000 的 sudo 拒绝有效，但不能抵消上述管理员旁路。

保持负责人的 root SSH，使用同一宿主机的两个 Windows 身份：

```text
负责人 Windows 身份
  ├─ CentOS VM 的文件、控制台、快照和管理入口
  └─ 原 root SSH 密钥 → CentOS root → 私有准备/封存

独立普通 Windows 工程身份
  ├─ 独立工程工作目录与独立 SSH 工程密钥
  └─ fintrace-engineer → 公开 Train/Dev 只读库
     无 owner 密钥、VM 文件/管理、sudo、Docker 或私有库凭证
```

负责人需要在 Windows 管理员环境建立独立**普通用户**，不加入 Administrators、
Hyper-V、VMware 管理或其他有 VM/Docker 控制能力的组。
工程用户的项目目录放在独立路径，复制已提交的工程文件；不要复制原 `.ssh`、
VM 文件、私有数据或忽略目录中的管理员凭证。

已准备[负责人执行脚本](../../../scripts/p3_prepare_host_isolation.ps1)。先完成本轮阶段提交，
负责人再从**管理员 PowerShell**执行（密码只在本机安全提示中输入）：

```powershell
& 'C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p3_prepare_host_isolation.ps1'
```

脚本只接受新工程目录，检查账户组与 VM 路径边界，对工程 SID 明确拒绝全部 VM
文件及原负责人密钥，clone 已提交工程文件，并写准备收据。
当前尚未执行，只完成语法检查；准备收据也保留 `isolation_verified=false`。
若另有负责人密钥、VM 备份或管理入口，须同样隔离并纳入重新审计。
对 VM 整个目录及所有文件、负责人密钥及私有备份，使用 Windows ACL 明确拒绝工程身份。
不要依赖“VMX 当前被占用”或 SSH 的单一源 IP：共享宿主的两个身份使用同一 IP。

从工程用户登录 Windows，并在该身份下启动开发工具，生成它自己的 SSH 密钥。
负责人仅将这把公钥授权给 CentOS `fintrace-engineer`，不授权给 root；
原负责人 root 密钥继续留在原 Windows 身份内。不要把密码或私钥发送给工程工具。
当前开发工具仍运行在负责人身份，建立账户或写一份声明不会自动消除其现有能力。

完成后须从实际工程身份重新实测：

| 检查 | 必须得到的实际结果 |
|---|---|
| 负责人 root 私钥、私有备份与 VM 磁盘/内存/VMX | 读写均因权限拒绝；非“文件不存在/分享冲突” |
| root SSH、任意 sudo/su、Docker/虚拟化管理入口 | 拒绝；不能通过负责人缓存凭据或会话执行；固定公开元数据助手除外 |
| fintrace-engineer SSH 与公开只读目标 | 成功，UID 1000，固定公开目标及只读角色 |
| runner/scorer 私有目录及私有数据库 | 工程身份拒绝；负责人/登记角色的正向访问有效 |
| 负责人 root SSH / VM 控制台 | 仍成功，作为独立管理入口 |

仅在全部实际检查通过后，才生成 `Boundary.privileged_engineering_access_absent_record_sha256`。
[封存身份契约](../../../scripts/p3_seal_contract.py)明确要求工程身份不得具有 root 权限，
并要求另行证明 sudo、Docker 和宿主管理不可用；普通目录权限不能代替这份证明。

当前私有 `fintrace_p3_holdout` 库为 documents/chunks/facts **0/0/0**。
隔离条件满足后，负责人侧再按批准的六份报告及 IBM 附件准备私有语料、
核验生产绑定与 21 条负例实库前提；所有正文与逐项结果继续留在 CentOS。
这份安排不是已完成隔离、已生产私有语料或正式验收声明。
