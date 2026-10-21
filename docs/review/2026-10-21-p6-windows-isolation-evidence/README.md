# P6 Windows 双身份隔离证据

[最终报告](../../implementation/2026-10-21-p6-windows-isolation.md)区分权限请求、验签、单元和集成分母。`application-before/after.json` 来自实际普通应用账户；`anchor-initial/final.json` 来自锚定账户。`public/` 仅含公钥/genesis/签名收据；private 和 client.json 一律不归档。`manifest.json` 绑定部署的 206 个源码摘要；`source/` 保留本轮五个改动源文件。

`unit-final.xml` 包含 8 新增私钥路径与 16 既有审计单元；`legacy-regression.xml` 包含一项旧配置数据库签名回归。`powershell-checks.json` 记录四项拒绝和语法，`preparation-replay.json` 记录最终版脚本正向及 DACL 一致。`unit-hook.xml` 是强制仓库单元结果，含已有未提交 P3 测试。redaction.json 记录 URI 密码字段遮盖及原件摘要。application-console.log 保留原终端编码。

受信任锚定者在仓库根准备全新随机命名目录（已有角色管理权限的工程数据库连接由私有配置提供）：

```powershell
$target='D:\fintrace-p6-isolation-'+[guid]::NewGuid().ToString('N')
./scripts/p6_prepare_windows_isolation.ps1 -Root $target -IntegrityLevel Low
backend/.venv/Scripts/python.exe scripts/p6_windows_isolation_probe.py prepare --root $target
```

Low 仅用于本验收的低完整性锚定解释器；正常 Medium 部署按实际令牌选择。准备工具只作用于新目录，不调整既有解释器/系统策略；业务库只新建随机 schema/三个随机角色。

应用解释器需要仓库锁定依赖。本机旧工程解释器缺 cryptography/cffi，因此把 vendor-pins.txt 的三个锁定包装入新建 tooling/vendor，未改工程既有 venv；使用 uv --link-mode copy，使新文件继承受管目录 ACL。

```powershell
uv pip install --python D:\fintrace-engineering\backend\.venv\Scripts\python.exe --target "$target/tooling/vendor" --no-deps --link-mode copy -r docs/review/2026-10-21-p6-windows-isolation-evidence/vendor-pins.txt
```

从实际 fintrace-engineering 登录的终端运行 `D:\fintrace-engineering\backend\.venv\Scripts\python.exe <target>/tooling/scripts/p6_windows_isolation_probe.py application --root <target> --timeout 600`，只在 Windows 认证终端输入密码，参数不含凭据；不能在锚定身份代跑。应用写出 inbox/application-before.json 后，锚定者执行 `backend/.venv/Scripts/python.exe scripts/p6_windows_isolation_probe.py finish --root <target>`；应用自动验证新签名并写 after 回执。最后锚定者执行同 CLI 的 cleanup，撤销本次三个随机角色并删除自身 schema，保留受 ACL 保护的本地目录。中断后须先核对自身根目录/准备收据再清理，不删除其他命名空间。

本包保存当时真实读取/签名结果与公开收据，测试库已清理，不提供合成的事后链快照。复跑会创建新的真实命名空间。费用零、无模型/真实工具副作用；不是全部 WP06 统一冻结。
