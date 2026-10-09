# P3 Task 4：负责人运行环境部署包

本阶段完成部署工具与公开样例回归，部署包已上传 CentOS VM `192.168.100.128`。
**负责人控制台安装及真实 runner/scorer 权限验收尚待执行；正式 split/seal 未关闭。**
承接 [Task 4 工具](./2026-10-09-p3-task4-split-seal.md)与
[VM 工程权限修复](./2026-10-09-p3-vm-access-isolation.md)，不改写既有验收记录。

## 交付与边界

| 项目 | 本阶段结果 |
|---|---|
| 公开部署包 | 源码白名单、公开已见 Gold v2 和 quote golden；不携带新报告正文、私有 Gold、env 或密钥 |
| 依赖 | 从当前 `backend/uv.lock` 解析 Linux CPython 3.11.14 的运行依赖及 SHA256；安装要求 wheel 与 hash 一致 |
| CentOS 运行方式 | 基于已有缓存 `python:3.11.14-slim` 的实际 image ID 构建专用镜像，不替换系统 Python 2.7 |
| 安装保护 | root-only 副本先验证可信包摘要；拒绝覆盖已有角色、目录和账本；安装失败保留现场 |
| 独立身份 | 安装器创建无登录 shell、无 sudo/Docker 权限的 runner/scorer；真实 UID 子进程清空附加组后验证文件权限 |
| 公开试点 | 复用现有 Gold、quote、交付函数及 SQLite 账本；并发竞争、输出摘要绑定与评分输入交付均有检查 |
| 正式访问 | 不初始化正式账本、不接触真实 Holdout；`host_isolation_verified=false`、`task4_formal_ready=false` |

源码入口：
[构建器](../../scripts/p3_build_seal_owner_package.py)、
[控制台安装器](../../scripts/p3_install_owner_runtime.sh)、
[角色探针](../../scripts/p3_owner_role_probe.py)、
[回归测试](../../backend/tests/test_p3_owner_package.py)。
公开试点只检查权限与账本链，输出标记为 `public-pilot-no-ranker`，不产生检索评测成绩。

## 负责人操作

最终包与 [构建清单](./2026-10-09-p3-task4-owner-runtime-evidence/build.json)
一并归档；可下载 [owner-runtime.tar.gz](./2026-10-09-p3-task4-owner-runtime-evidence/owner-runtime.tar.gz)。
归档 SHA256：

```text
9112c81e27d87e842422472235d878bb72338bd65edc327026f18ee90e59357c
```

虚拟机暂存位置：

```text
/home/fintrace-engineer/p3-task4-owner-9112c81e27d8/owner-runtime.tar.gz
```

在 VMware 控制台登录 CentOS root，执行
[控制台命令](./2026-10-09-p3-task4-owner-runtime-evidence/root-console-command.sh)
中的命令；先复制进新建 root-only 目录，验证上述可信摘要后才解包执行。
工程 root SSH 和 sudo 已关闭，因此安装不经工程 SSH 提权。
本次没有设置或修改 root 密码；先前 SSH 密钥免密登录不等于控制台免密登录。
负责人正在核对本地控制台入口，若无法进入 root，先恢复该入口再安装部署包。
需要已有缓存 Python 镜像、Docker 和 PyPI wheel 下载网络；镜像缺失时在创建私有目录及角色前停止。

安装成功后，负责人本地保留 `/srv/fintrace-p3-runtime/public-deployment-receipt.json`，
只向工程侧返回该公开匿名收据及命令退出状态。不要返回私有正文、题目、标签或 DB 凭证。
收据应显示工程账号不能读取四个检查路径、runner/scorer 仅能读取各自交付输入，
16 次并发竞争仅提交 1 次消费、pilot 账本 5 个事件、正式 Holdout 消费 0 次。
这些是部署验收条件，当前尚无 VM 正向验收收据。

若命令失败，保留 root 暂存目录、已创建角色、账本和日志，返回报错后核对实际状态。
不得删除目录或改 batch ID 后重跑来重置消费历史；安装器会拒绝已有对象。

## 验证与未完成项

最终本地质量门与在线只读复核见
[verification.json](./2026-10-09-p3-task4-owner-runtime-evidence/quality/verification.json)。

| 最终有效检查 | 结果 |
|---|---|
| 新增部署包回归 | 11 通过，0 失败，0 错误，0 跳过 |
| 全量非 integration 单元测试 | 2,370 通过，0 失败，0 错误，0 跳过 |
| Ruff 检查 / 格式 | 退出 0 / 353 文件已符合格式 |
| mypy | 226 源文件无错误 |
| 依赖锁一致性 | 退出 0，未改锁 |
| VM 原权限边界复核 | 工程 root SSH、转发、sudo、Docker 均拒绝；6 个私有路径不可读 |
| 包完整性 | 本地/VM SHA256 一致；134 个归档文件，402,203 字节；源码及锁摘要无漂移 |
| CentOS Bash 语法 | `bash -n` 退出 0；以原始 LF 字节输入，避免 Windows stdin 改写行尾 |
| 既有文件保护 | 783 文件摘要无变化，含原有未提交文件与历史记录 |
| 当前文档链接 | 249 条检查，0 缺失（`doc-links-final.json`） |

单元测试保留现有 1 条 Starlette/httpx 弃用警告，未作为本次依赖迁移处理。
VM 元数据确认 runner/scorer 与三个目标目录尚不存在；普通账号 PATH 不含 `getenforce`，
补充通过 `/usr/sbin/getenforce` 读取当前 `Permissive` 状态，见
[补充收据](./2026-10-09-p3-task4-owner-runtime-evidence/selinux.json)。
角色管线的本地正向用例使用真实公开 Gold/quote 与账本 API，身份和权限部分明确使用受控桩；
该用例不替代 CentOS 真实 UID 验收。VM 复核只读取账号元数据、公开包摘要，并检查 Bash 语法。

下一步是负责人执行控制台安装并返回公开收据，然后补齐来源资格、50 条标注试点、
完整 200 题 Gold、协议采纳与宿主机隔离证明，再按正式入口登记、切分和封存。
合格未见仍为 0/6；这些负责人材料未由工程侧生成，当前无正式 Holdout 成绩。

复跑本阶段检查：根目录用 `backend/.venv/Scripts/python.exe -X utf8` 执行
[verify.py](./2026-10-09-p3-task4-owner-runtime-evidence/verify.py)，
传入一个不存在的新输出目录；历史证据不覆盖。
