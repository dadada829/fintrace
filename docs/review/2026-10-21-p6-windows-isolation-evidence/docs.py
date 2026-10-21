"""双身份专项最终汇总；不改写既有阶段历史报告。"""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-windows-isolation-evidence'
r=json.loads((WORK/'results.json').read_text(encoding='utf-8'))
unit=r['mandatory_worktree_unit_cases']
def text(p,s):
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(s,encoding='utf-8',newline='\n')
def replace(p,old,new):
 s=p.read_text(encoding='utf-8');assert s.count(old)==1,(p,old)
 text(p,s.replace(old,new))
text(ROOT/'docs/implementation/2026-10-21-p6-windows-isolation.md',f'''# P6 Windows 双身份与审计私钥隔离专项

实施时间：2026-10-21（Asia/Shanghai），代码/测试提交 `{r['code_commit'][:7]}`。承接[审计数据库分权](2026-10-21-p6-audit-permissions.md)，在两个真实 Windows 账户、两个实际数据库登录及继承身份子进程中完成文件权限和签名链路验证；费用 ¥0、生产未启用。P6 WP06 总验收仍开放。

## 结论与实现

| 结论 | 改动 / 实测 |
|---|---|
| 私钥与公开锚点可独立配置权限 | 新增 `governance.audit_private_key_file`。显式路径必须在公开目录之外，不能覆盖可信公钥；`None` 仅兼容旧单身份本地路径，不代表隔离部署 |
| 应用无法取得私钥/签名能力，也不能改写锚点或控制 ACL | 实际应用 SID 与锚定 SID 不同；应用及其真实子进程共 20 项禁止权限/生产签名入口均拒绝，Win32 错误码均为 5。使用内核 CreateFile 的 READ/WRITE/DELETE/DELETE_CHILD/WRITE_DAC 权限请求证明拒绝，避免用文件不存在或目录非空冒充拒绝 |
| 公开信任材料正常可用 | 应用读取可信 genesis、公钥和首个收据，从真实数据库读取链并完整验签；通过自己的受限数据库登录追加 seq=2 后，锚定方以独立数据库登录发布新签名，应用再次 complete，seq=1 收据保留 |
| 权限准备只作用于全新自有目录 | 新建随机 D 盘目录，去掉继承，锚定者/SYSTEM 完全控制；应用对根/公开目录/工具源码只读，对 private 无授权，只有独立 inbox 可写。拒绝复用、错误盘符/名称和同一账户；不建 Windows 用户、不改共享目录或全局策略 |
| 测试资料不携带私有材料进入 Git | 仅归档白名单公开收据、身份/ACL/源码摘要、控制输出和 JUnit。private、client.json、私钥及两类 DSN 不归档；统一遮盖日志中 PostgreSQL URI 密码字段 |

实际锚定身份为 `WYH\\wyh30`（SID 尾号 1003），实际应用身份为 `WYH\\fintrace-engineering`（尾号 1011）。应用令牌不含管理员组；应用子进程 PID 不同且 SID 保持。完整 SID、PID、数据库登录及两次验签结果见[应用回执](../review/2026-10-21-p6-windows-isolation-evidence/application-before.json)与[最终回执](../review/2026-10-21-p6-windows-isolation-evidence/application-after.json)。这不是用模拟 Principal、管理员 SET ROLE 或只看 ACL 文本代替实际登录。

当前锚定 Python 是低完整性令牌，应用 Python 为中等完整性。准备脚本默认 Medium，验收时仅对新建自有目录显式使用 Low 标签，使锚定者能够写入；DACL 仍隔离两个账户。应用完整性更高仍被拒绝写 Low 锚点，因此本结论不依赖应用的“禁止向上写”偶然挡住写入。没有改解释器标签、既有目录、账户组或系统策略。最终版准备脚本另独立正向执行一次，其 DACL 与实际双账户目录一致，低完整性锚定者写入成功。机制依据 [Microsoft MIC](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control)与 [文件权限](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)。

## 最终有效验证

| 检查 | 通过 | 失败 / 错误 / 跳过 |
|---|---:|---|
| 实际应用/子进程禁止权限 | 20/20 | 0 / 0 / 0 |
| 完整验签 | 初始 1/1、更新后 1/1 | 0 / 0 / 0 |
| 独立锚定发布 | seq=1、seq=2 各 1/1 | 0 / 0 / 0 |
| 新增私钥路径单元 | 8/8 | 0 / 0 / 0 |
| 本轮私钥路径 + 既有审计单元 | 24/24 | 0 / 0 / 0 |
| 旧配置真实数据库签名回归 | 1/1 | 0 / 0 / 0 |
| 最终版准备脚本 | 正向 1/1、拒绝 4/4；语法错误 0 | 0 / 0 / 0 |
| 提交钩子当前工作区仓库单元 | {unit:,}/{unit:,} | 0 / 0 / 0 |
| Ruff / format / mypy | 4 文件 / 4 文件 / 3 源文件 | 0 / 0 / 0 |

8 项新增单元已包含在 24 项和钩子总数中，不能重复相加；钩子分母含既有未提交 P3 测试。权限请求、两次签名和两次验签是各自不同指标，不相加伪造场景数。实际应用运行前验证了 206 个部署源码摘要，并与当前仓库逐字核对。应用 Python 3.11.16 与锚定 Python 3.13.12 的实际依赖版本分别记录，不将本轮称为全平台同候选统一验收。

真实角色/schema 在完成后均清理，残留 0；隔离目录与私钥留在原 ACL 下作为本地调试资料，没有递归删除或移交私钥。初始环境因完整性标签拒绝锚定 Python 写入，已通过新目录显式标签处理；首次 runas 命令过长未启动，缩短到 402 字符后完成真实登录。中间准备/认证故障不计入最终 20 项权限分母。第三方 TestClient 弃用告警保留。

## 复跑与边界

[探针与复跑说明](../review/2026-10-21-p6-windows-isolation-evidence/README.md)、[候选和依赖摘要](../review/2026-10-21-p6-windows-isolation-evidence/candidate.json)、[最终结果](../review/2026-10-21-p6-windows-isolation-evidence/results.json)。公开签名与事件校验结果可追溯，完整数据库读取/验签须按探针在新随机命名空间重跑；原测试库已清理，本包不伪造事后数据库快照。

此次是本机两个实际账户及其子进程的审计密钥/锚点工程边界；同主机最高管理员失陷、任意不可信 MCP 的网络/系统沙箱、Linux 部署和生产服务生命周期未在本轮验证。私钥路径选项本身不会自动建立 ACL，生产也不会因本专项通过而启用。

下一步补完整审批/取消/撤权/续批等决策竞态、性能基线，再做全部硬门的同候选统一冻结；真实 L2/L3 适配器、逐供应商幂等/对账与报告内容签核继续开放。本次分阶段本地提交，未 push；既有 P3 改动保留。
''')
text(RAW/'README.md','''# P6 Windows 双身份隔离证据

[最终报告](../../implementation/2026-10-21-p6-windows-isolation.md)区分权限请求、验签、单元和集成分母。`application-before/after.json` 来自实际普通应用账户；`anchor-initial/final.json` 来自锚定账户。`public/` 仅含公钥/genesis/签名收据；private 和 client.json 一律不归档。`manifest.json` 绑定部署的 206 个源码摘要；`source/` 保留本轮五个改动源文件。

`unit-final.xml` 包含 8 新增私钥路径与 16 既有审计单元；`legacy-regression.xml` 包含一项旧配置数据库签名回归。`powershell-checks.json` 记录四项拒绝和语法，`preparation-replay.json` 记录最终版脚本正向及 DACL 一致。`unit-hook.xml` 是强制仓库单元结果，含已有未提交 P3 测试。redaction.json 记录 URI 密码字段遮盖及原件摘要。application-console.log 保留原终端编码。

受信任锚定者在仓库根准备全新随机命名目录（已有角色管理权限的工程数据库连接由私有配置提供）：

```powershell
$target='D:\\fintrace-p6-isolation-'+[guid]::NewGuid().ToString('N')
./scripts/p6_prepare_windows_isolation.ps1 -Root $target -IntegrityLevel Low
backend/.venv/Scripts/python.exe scripts/p6_windows_isolation_probe.py prepare --root $target
```

Low 仅用于本验收的低完整性锚定解释器；正常 Medium 部署按实际令牌选择。准备工具只作用于新目录，不调整既有解释器/系统策略；业务库只新建随机 schema/三个随机角色。

应用解释器需要仓库锁定依赖。本机旧工程解释器缺 cryptography/cffi，因此把 vendor-pins.txt 的三个锁定包装入新建 tooling/vendor，未改工程既有 venv；使用 uv --link-mode copy，使新文件继承受管目录 ACL。

```powershell
uv pip install --python D:\\fintrace-engineering\\backend\\.venv\\Scripts\\python.exe --target "$target/tooling/vendor" --no-deps --link-mode copy -r docs/review/2026-10-21-p6-windows-isolation-evidence/vendor-pins.txt
```

从实际 fintrace-engineering 登录的终端运行 `D:\\fintrace-engineering\\backend\\.venv\\Scripts\\python.exe <target>/tooling/scripts/p6_windows_isolation_probe.py application --root <target> --timeout 600`，只在 Windows 认证终端输入密码，参数不含凭据；不能在锚定身份代跑。应用写出 inbox/application-before.json 后，锚定者执行 `backend/.venv/Scripts/python.exe scripts/p6_windows_isolation_probe.py finish --root <target>`；应用自动验证新签名并写 after 回执。最后锚定者执行同 CLI 的 cleanup，撤销本次三个随机角色并删除自身 schema，保留受 ACL 保护的本地目录。中断后须先核对自身根目录/准备收据再清理，不删除其他命名空间。

本包保存当时真实读取/签名结果与公开收据，测试库已清理，不提供合成的事后链快照。复跑会创建新的真实命名空间。费用零、无模型/真实工具副作用；不是全部 WP06 统一冻结。
''')
replace(ROOT/'TODO.md','[最新审计数据库分权专项](docs/implementation/2026-10-21-p6-audit-permissions.md)；OS 身份/密钥隔离、完整竞态/性能、统一冻结及真实 L2/L3 接入仍开放','[最新 Windows 双身份专项](docs/implementation/2026-10-21-p6-windows-isolation.md)；完整竞态/性能、统一冻结及真实 L2/L3 接入仍开放')
replace(ROOT/'TODO.md','审计数据库角色分权专项已验，下一阶段补 OS 身份/密钥与锚点目录权限隔离、完整竞态/性能基线，再完成同候选统一冻结。','审计数据库分权和 Windows 双身份/密钥/锚点专项已验，下一阶段补完整决策竞态和性能基线，再完成同候选统一冻结。')
replace(ROOT/'TODO.md','仍需实际权限隔离、完整竞态/性能及全部审计证据的统一冻结','数据库分权与 Windows 双身份隔离另有专项，仍需完整竞态/性能及全部审计证据的统一冻结')
replace(ROOT/'TODO.md','OS 身份/密钥 ACL 仍未验。','该轮仅验证数据库角色，Windows 隔离见下一项。')
replace(ROOT/'TODO.md','- [ ] P6 真实业务接入：',f'- [x] P6 Windows 双身份/密钥隔离：[实际双账户与 20 项拒绝](docs/implementation/2026-10-21-p6-windows-isolation.md)通过，首签/更新签名和应用两次验签完整；8 项新增单元、24 项本轮单元、1 项旧配置集成、1 正向/4 拒绝准备检查通过，当前工作区钩子 {unit:,} 项通过；生产未启用。\n- [ ] P6 真实业务接入：')
replace(ROOT/'ROADMAP.md','勾选不表示全部退出硬门通过：OS 身份/密钥与锚点 ACL 隔离、完整竞态/性能、真实 L2/L3\n适配器及同候选统一冻结仍开放。','[Windows 双身份专项](docs/implementation/2026-10-21-p6-windows-isolation.md)另验 20 项禁止权限，\n实际两个 Windows SID、子进程及双数据库登录完成两次签名/完整验签。\n勾选不表示全部退出硬门通过：完整决策竞态/性能、真实 L2/L3 适配器及同候选统一冻结仍开放。')
replace(ROOT/'docs/implementation/README.md','| [P6 审计数据库角色隔离]',f'| [P6 Windows 双身份与审计私钥隔离](./2026-10-21-p6-windows-isolation.md) | 双身份专项通过；WP06 开放 | 20 项禁止权限、两次签名/验签；8 新增/24 本轮单元、1 旧配置集成、准备正向 1/拒绝 4、{unit:,} 钩子单元 |\n| [P6 审计数据库角色隔离]')
adr=ROOT/'docs/adr/0057-p6-tool-governance-and-human-approval.md'
text(adr,adr.read_text(encoding='utf-8')+'''
### 2026-10-21 实施补充：Windows 双身份与私钥位置

按 D8 为隔离部署增加公开锚点目录之外的 audit_private_key_file，拒绝指向公开目录
或可信公钥；None 保留旧单身份配置兼容，不代表隔离通过。准备工具只配置全新自有
随机目录，移除继承，应用只读公开信任材料、不能读取 private 或修改受保护 ACL；
独立 inbox 只承载不可信测试回执。实际两个 Windows SID、双数据库登录和子进程
完成二十项拒绝及首签/追加/新签名/再验签，见[实施记录](../implementation/2026-10-21-p6-windows-isolation.md)。
当前锚定解释器是低完整性令牌，验收仅对新测试目录显式设 Low 标签；默认部署仍为
Medium，由实际令牌和 ACL 正反向测试决定。没有修改既有解释器、账户或全局策略。
本轮完成本机双身份工程专项，生产生命周期、完整竞态/性能和所有硬门统一冻结仍开放。
''')
rows=[{'path':p.relative_to(RAW).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
      for p in sorted(RAW.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json']
text(RAW/'SHA256SUMS.json',json.dumps({'files':rows},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'sealed_files':len(rows),'unit_tests':unit}))
