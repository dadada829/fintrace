# P3：CentOS VM 内工程访问隔离修复

**V-01 的 VM 内 root/Docker 旁路已修复；完整私有隔离仍未关闭。**
用户确认可以从 VMware 控制台登录 root，并明确选择本轮只修复 VM 内权限。
目标为 `192.168.100.128`，实际系统 CentOS 7.6.1810，现有 Python 2.7.5。
Windows 上的 `D:/Ubutun/Ubuntu 64 位.vmx` 是配置文件名，不代表来宾系统是 Ubuntu。

| 项目 | 结论与改动 | 最终验证 |
|---|---|---|
| 工程账号 | 新建 `fintrace-engineer`，UID 1000 / GID 1001，仅自己的组 | 同一工程密钥可建立新 SSH 连接 |
| root SSH | 从 root 授权文件移除 1 处工程密钥；有效配置 `PermitRootLogin=no` | 新连接退出 255，服务器明确 `Permission denied`；未把断网当成拒绝 |
| sudo | 工程账号无 sudo 授权，不加入 root/wheel/docker 等管理组 | owner 的 sudo 策略查询确认无权；有/无 TTY 的 `sudo -n true` 均退出 1 |
| Docker/私有路径 | 工程不能读 Docker socket、私有目录、两份凭证、私有卷或回退备份 | 6/6 路径不可读；Docker 退出 1，明确 socket permission denied |
| 转发 | 工程 SSH 禁止 TCP/agent/X11/tunnel 转发，关闭密码认证 | 实际远程端口转发退出 255，明确 forwarding failed；普通登录仍成功 |
| 负责人入口 | 原 root 控制台入口保留；原 SSH 配置与授权文件保存在 root-only 目录 | 修改不涉及 root 密码、PAM、控制台或数据；禁用前只有本次 root SSH 会话，结束后无遗留工程 root 会话 |
| 私有空库 | 容器健康；独立卷与 `127.0.0.1:15433` 绑定保持 | 前后 documents/chunks/facts/embeddings = 0/0/0/0，revision=`20261005_1200_p3_blocks_anchor` |
| 私有文件 | 仅检查权限元数据，未读取凭证值 | 前后目录 700、owner.env/runner.env 600，uid/gid 均为 0 |
| 宿主机 | 未隔离，用户选择暂不迁移 | Win32 实际以写权限打开 VM 配置文件的句柄成功；没有读取或写入文件内容 |

最终收据见 [quality/live.json](./2026-10-09-p3-vm-access-isolation-evidence/quality/live.json)，
前后服务配置、原始摘要与私有元数据对照见
[revoke.json](./2026-10-09-p3-vm-access-isolation-evidence/revoke.json)。
仅查询数据库结构和匿名计数，没有打开正文、Gold、逐题结果，没有提交数据库写入或消费事件。

## 工程连接与负责人恢复

工程侧使用原密钥登录普通账号：

```powershell
ssh -i ~/.ssh/fintrace_vm fintrace-engineer@192.168.100.128
```

今后 Docker 管理、私有部署和凭证操作由负责人在 VM 控制台执行。
如需故障回退，负责人在 **VM 控制台 root** 下执行：

```bash
cp -p /root/fintrace-vm-access-20261009-v2/sshd_config.before /etc/ssh/sshd_config
cp -p /root/fintrace-vm-access-20261009-v2/authorized_keys.before /root/.ssh/authorized_keys
restorecon /etc/ssh/sshd_config /root/.ssh/authorized_keys
/usr/sbin/sshd -t
systemctl reload sshd
```

回退会恢复原工程 root 路径，只用于故障恢复；之后须重新修复并核验。
工程账号无法读取备份目录。已有账号、备份或收据不会被脚本覆盖；验证可重复执行并使用新输出路径。
更改服务前验证新账号、校验候选配置、绑定原文件摘要并检查其他 root SSH 会话；
切换期间出错则恢复原配置/授权文件。关闭后以独立新连接复核，不复用 SSH 控制会话。

## 最终质量结果与剩余边界

[质量汇总](./2026-10-09-p3-vm-access-isolation-evidence/quality/verification.json)及原始日志/JUnit：

| 检查 | 精确结果 |
|---|---|
| 新回归 | 16 通过、0 失败、0 错误、0 跳过；含原 root 密钥旁路、保留其他密钥/注释、CentOS Match 兼容、认证/网络/转发拒绝区分 |
| 离线单元测试 | 2359 通过、0 失败、0 错误、0 跳过；integration 按配置排除，未运行集成测试；1 条既有 Starlette/httpx 弃用告警 |
| Ruff 检查/格式 | 通过；350 文件格式一致 |
| mypy | 通过；225 源文件无类型错误，既有 annotation-unchecked 提示保留 |
| 依赖锁 | 通过；未安装/更新 VM 或项目依赖 |
| 保护基线 | 758/758 原始字节未变；含历史验收、Task 2/3/4 固定契约与证据、用户已有改动 |

初次候选配置因 CentOS OpenSSH 不允许 Match 块内 ChallengeResponseAuthentication
而被 `sshd -t` 拒绝，未切换实际配置或创建账号。修订沿用已关闭的全局设置；
相关失败收据与 root-only 首次候选备份独立保留，不覆盖、不并入最终成绩。
本轮脚本已在真实 CentOS Python 2.7 上执行，远端代码只使用现有标准库与系统工具。

复跑：根目录用 `backend/.venv/Scripts/python.exe -X utf8` 运行本 evidence 的 verify.py，
传入一个不存在的新输出目录。只有 verify 是后续工程可执行的只读动作；prepare/revoke
用于原始 owner 切换阶段，当前 root SSH 关闭后不能从工程侧再执行。

本记录关闭 **VM 内工程访问修复阶段**。工程进程仍能管理宿主 VM 文件，独立
runner/scorer 与正式消费部署、资格/完整题集/协议等也未齐，所以
`host_isolation_verified=false`、`task4_formal_ready=false`。
只读资格/元数据不能代替完整未见与私有隔离证明；后续可推进公开 Train/Dev 工具。
