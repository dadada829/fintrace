# 恢复 CentOS 原 root SSH 登录

用户明确要求恢复原 root SSH 登录，已由负责人在 CentOS 控制台执行恢复包。
**新建 SSH 连接使用原 `fintrace_vm` 私钥登录成功，实际 UID 为 0（root）。**
root 的有效配置为 `PermitRootLogin yes`、`PubkeyAuthentication yes`、
`PasswordAuthentication yes`；没有修改密码，没有创建新密码。
账户密码状态为 PS（已设置），见
[状态元数据](./2026-10-09-p3-root-ssh-restore-evidence/root-password-status.json)。
本阶段测试的是原私钥登录，未索取或验证用户密码。

## 修复范围

| 触发 / 结论 | 关键改动 | 回归 |
|---|---|---|
| 原 root SSH 被先前隔离配置拒绝 | 同时恢复全局与 Match root 配置，使用 root-only 备份回填原公钥，保留其他管理员密钥 | 恢复全局/Match、保留工程限制与原 key options、密钥去重 |
| 配置或备份发生漂移时须停止 | 校验当前配置与既有候选摘要，拒绝重复恢复或缺失原密钥 | 漂移、重复恢复及缺失密钥拒绝 |
| 配置检查或 reload 失败不能留下半更新 | 先 `sshd -t`，逐文件摘要比较后写入，失败回退已写文件并 reload；不覆盖并发变更 | reload 失败后两个文件恢复原字节、再次 reload |

恢复脚本为 [p3_root_ssh_restore.py](../../scripts/p3_root_ssh_restore.py)，
复用原 [SSH 文件操作工具](../../scripts/p3_vm_access_remote.py)。
现代开发环境通过 `.pyi` 类型接口检查调用，运行脚本保持 CentOS Python 2.7 兼容字节。
仅处理 SSH 配置、公钥与恢复收据，没有读取 Holdout 正文、私有 Gold 或 DB 凭证。
控制台包只含两个脚本及摘要清单，归档 SHA256：

```text
7f78cf6b137129cfbd6bc6bdca8339f240c216cc62b3a3015d47672f1ac3cde7
```

负责人恢复前快照保存在 `/root/fintrace-root-ssh-restore-20261009-v1`（700），
旧隔离备份与原始验收快照保持原样。SSH 采用 reload，未重启 VM 或修改数据库/数据卷。
恢复脚本拒绝对已有恢复目录再次执行。

## 连接方式

Windows PowerShell 使用原私钥：

```powershell
ssh -i C:\Users\wyh30\.ssh\fintrace_vm root@192.168.100.128
```

SSH 客户端使用用户名 `root`，认证方式选原私钥。
若使用密码认证，输入已有 root 密码；本次没有重置密码，输入界面不会显示密码字符。
`fintrace-engineer` 账号仍可按原密钥登录，其无密码认证/端口转发限制保持不变。

## 实测与边界

在线 SSH 有效配置、实际 UID 和配置/公钥摘要匹配见
[live.json](./2026-10-09-p3-root-ssh-restore-evidence/quality-final/live.json)；
Python 2.7 编译与上传摘要见
[upload.json](./2026-10-09-p3-root-ssh-restore-evidence/upload.json)。
质量门与源码摘要见
[verification.json](./2026-10-09-p3-root-ssh-restore-evidence/quality-final/verification.json)。

| 最终有效检查 | 结果 |
|---|---|
| 新 root SSH 连接 | 原私钥认证成功，UID 0；有效密钥/密码认证均为 yes |
| 新增回归 | 5 通过，0 失败，0 错误，0 跳过 |
| 全量非 integration 单元测试 | 2,375 通过，0 失败，0 错误，0 跳过 |
| Ruff / 格式 | 退出 0；356 文件符合格式 |
| mypy | 227 源文件无错误 |
| 依赖锁检查 | 退出 0，锁未修改 |
| 包 / 配置完整性 | 上传摘要一致，Python 2.7 编译通过；活动配置、公钥与恢复收据摘要一致 |
| 既有文件保护 | 811 文件无漂移，包含历史快照与原有未提交改动 |

单元测试保留原有 1 条 Starlette/httpx 弃用警告，未修改相关依赖。

恢复同一工程私钥的 root 登录意味着工程进程重新拥有管理员入口。
当前 `vm_engineering_isolation_verified=false`、`host_isolation_verified=false`、
`task4_formal_ready=false`，此前隔离成功的记录只代表当时快照。
此次恢复没有改变未见资格、正式题集/协议状态，也没有消费正式 Holdout。
后续若需要正式私有验收，需重新建立仅负责人掌握的管理员入口与工程权限边界。

复跑：[verify.py](./2026-10-09-p3-root-ssh-restore-evidence/verify.py)
接受不存在的新输出目录；仅读 SSH 元数据并运行质量门。
