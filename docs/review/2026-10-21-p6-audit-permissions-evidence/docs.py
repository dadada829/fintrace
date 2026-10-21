"""生成本轮最终结果和部署说明，保留既有 P3 工作区增量。"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-audit-permissions-evidence'
REPORT=ROOT/'docs/implementation/2026-10-21-p6-audit-permissions.md'
def text(p,s):
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(s,encoding='utf-8',newline='\n')
def replace(p,old,new):
 s=p.read_text(encoding='utf-8'); assert s.count(old)==1,(p,old)
 text(p,s.replace(old,new))
r=json.loads((WORK/'results.json').read_text(encoding='utf-8'))
unit=r['mandatory_worktree_unit_cases']
text(REPORT,f'''# P6 审计数据库角色隔离专项

实施时间：2026-10-21（Asia/Shanghai）。承接[存活旧 owner 专项](2026-10-20-p6-late-owner.md)，代码/测试提交 `{r['code_commit'][:7]}`；本轮费用 ¥0、生产未启用。仅验证数据库角色边界，Windows 身份、密钥/锚点 ACL 与 P6 WP06 总验收仍开放。

## 结论与实现

| 发现 / 结论 | 关键改动 | 实测 |
|---|---|---|
| F-01：原审计函数按 invoker 执行，只读应用不能追加 | 部署时把初始化/追加函数改为 SECURITY DEFINER；独立 NOLOGIN 所有者只获日志/链头追加权限 | 原只读登录追加返回 SQLSTATE 42501；分权后真实应用登录正常追加，五函数固定 search_path、所有者不可登录 |
| F-02：内部 GUC 开关不能替代数据库身份授权 | 应用审计日志/链头只读；锚定登录只可更新锚点与回执列；撤销 PUBLIC 执行和历史列级授权 | 开启两个内部开关后，二十项越权 SQL 均返回 42501；另三种登录均不能 SET ROLE 到函数所有者 |
| F-03：ORM 待办写入会显式写状态/空签名列，不满足最小列权限 | 应用只插入 chain_id/seq/head_hash/idempotency_key，pending/空回执由数据库默认值产生 | 真实应用仓库事务追加、真实锚定登录 init/publish、应用完整验签和重复发布 unchanged 均通过；四工具原流程成功 |

部署入口是 `scripts/p6_configure_audit_roles.py`，由受信任部署者在单个事务内显式调用，不在 API/worker 启动时提权。角色须预建，应用、锚定者、函数所有者互不相同；拒绝超级用户、CREATEDB/CREATEROLE/复制/RLS 绕过权限、角色成员关系、业务 schema/表/数据库所有者。只允许显式独立业务 schema，禁止 public/系统 schema；不修改共享 public ACL。

五个函数的路径固定为 `pg_catalog, <业务 schema>, <pgcrypto schema>, pg_temp`，受限角色不能写 pgcrypto 所在 namespace。临时同名审计表不能劫持追加目标。部署可重复执行，失败由调用事务整体回滚；所有函数迁移后必须重新执行权限部署和核验，不能假设 CREATE OR REPLACE 会保留 SECURITY DEFINER/search_path 属性。做法依据 [PostgreSQL 官方安全函数说明](https://www.postgresql.org/docs/current/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY)。

## 最终有效验证

| 检查 | 通过 | 失败 / 错误 / 跳过 |
|---|---:|---|
| 新增数据库登录集成 | 31/31 | 0 / 0 / 0 |
| 新增部署输入安全单元 | 11/11 | 0 / 0 / 0 |
| 既有原流程恢复、审计失败原子回滚回归 | 2/2 | 0 / 0 / 0 |
| 提交钩子当前工作区仓库单元 | {unit:,}/{unit:,} | 0 / 0 / 0 |
| Ruff / format | 各 5 个文件 | 0 / 0 / 0 |
| mypy | 4 个源文件 | 0 / 0 / 0 |

31 项由二十项禁止变更、三项角色冒用拒绝、四项不安全角色部署拒绝、一次固定路径/重复部署、一次临时表攻击、一次仓库追加/签名验证及一次四工具工作流组成。四工具为 export_report/import_document/delete_document/purge_run_data，假供应商幂等关闭，完整审批后各成功执行一次，共四次受控业务发送；工作流用同一实际受限应用登录，部署者仅预装业务守卫与业务表/预算序列权限，审计对象保持分权。真实供应商和财务 gold 未在本轮验证。

数据库身份由新建随机 LOGIN 的真实连接验证，current_user/session_user 相同；没有以管理员连接 SET ROLE 冒充登录。函数所有者 NOLOGIN、无成员关系。随机角色与 schema 在测试 finally 中清理；不迁移共享 schema 或修改既有角色。独立锚定登录是在当前 Windows 身份下连接数据库，**不能据此推导独立操作系统身份或私钥文件 ACL 已隔离**。

新增 11 项单元包含在钩子总数中，不重复相加；工作区分母含既有未提交 P3 测试。三十项边界在最终源上运行，四工具工作流通过后仅格式化测试文件，未改运行语义；各 JUnit 来源见 [results.json](../review/2026-10-21-p6-audit-permissions-evidence/results.json)。历史夹具准备、驱动、autoflush/序列权限试跑失败未计入最终分母；发布副本中的 PostgreSQL URI 密码字段统一遮盖（含已撤销临时登录、单元夹具及已有掩码），原件摘要与替换数单列。第三方 TestClient 弃用告警保留。

## 部署顺序与剩余门

1. 受信任部署者完成业务迁移、pgcrypto 与可信 genesis 初始化；预建三种无管理权限、无成员关系角色，函数所有者必须 NOLOGIN，应用与锚定凭据分别保管。
2. 用部署 DSN 执行下方 CLI；它只配审计对象，不自动授予业务表权限、不创建/修改登录密码。部署者按应用实际需要另授业务表/序列权限，排除三张审计表，不能用 ALL TABLES 的宽授权覆盖本专项。
3. 应用/worker 改用应用 DSN，锚定进程改用锚定 DSN，运行本轮正反向验收；函数迁移后重新部署权限。
4. 下一步准备并验收不同操作系统身份：应用不能读私钥或改写/删除锚点，锚定者可以签名发布。当前 Windows 令牌未提升，不能在此声称已建立这些 ACL；[实际上下文](../review/2026-10-21-p6-audit-permissions-evidence/os-context.json)明确未验证。

```powershell
# 受信任部署环境；凭据通过私有配置提供，不填入命令参数。
python scripts/p6_configure_audit_roles.py --schema your_schema --owner audit_owner --application app_login --anchor anchor_login
```

完整决策竞态/性能基线、全部证据的同候选统一冻结、真实适配器/供应商能力及报告内容签核仍开放。本次无自动 push，既有 P3 工作区改动未纳入。

证据：[原始日志与复跑入口](../review/2026-10-21-p6-audit-permissions-evidence/README.md)、[候选/依赖摘要](../review/2026-10-21-p6-audit-permissions-evidence/candidate.json)。
''')
text(RAW/'README.md','''# P6 审计角色隔离证据

[最终报告](../../implementation/2026-10-21-p6-audit-permissions.md)记录精确分母和边界。`results.json` 指定有效 XML：integration-final-v2 三十项、workflow-v4 一项（内含四工具）、final 十一项单元、regression 两项、unit-hook 当前工作区强制单元。`cases-final/` 与 `workflow-v4/` 保存实际登录、拒绝码及工作流身份；`source/` 和 candidate.json 绑定代码/依赖。

历史 XML/log 保留试跑失败，不能计入最终通过数。`redaction.json` 记录发布副本中 PostgreSQL URI 密码字段（含临时登录、夹具及已有掩码）的替换及原文件 SHA256；发布副本已脱敏，不保存明文凭据。没有复制测试私钥或任何 `.env`。文件编码/行尾规范化仅发生在发布副本，不覆盖工作目录原件。

在 backend 设置 PYTHONUTF8=1、PYTHONPATH 为仓库根，再执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_audit_permissions.py
.venv/Scripts/python.exe -m pytest tests/test_p6_audit_permissions_integration.py -m integration
```

集成需要受信任工程数据库连接有创建随机 schema/角色权限及已安装 pgcrypto；用随机真实登录测试，finally 清理仅自身对象。P6_AUDIT_PERMISSIONS_EVIDENCE_DIR 指定逐项 JSON 目录。费用零、无模型请求、假工具、未修改共享 schema；不是 OS 身份隔离或 WP06 全硬门封存。
''')
replace(ROOT/'TODO.md','[最新存活旧 owner 专项](docs/implementation/2026-10-20-p6-late-owner.md)；实际权限隔离、完整竞态/性能、统一冻结及真实 L2/L3 接入仍开放','[最新审计数据库分权专项](docs/implementation/2026-10-21-p6-audit-permissions.md)；OS 身份/密钥隔离、完整竞态/性能、统一冻结及真实 L2/L3 接入仍开放')
replace(ROOT/'TODO.md','下一阶段补实际身份权限隔离和完整竞态/性能基线，再完成同候选统一冻结。','审计数据库角色分权专项已验，下一阶段补 OS 身份/密钥与锚点目录权限隔离、完整竞态/性能基线，再完成同候选统一冻结。')
replace(ROOT/'TODO.md','- [ ] P6 真实业务接入：',f'- [x] P6 审计数据库角色分权：[31 项集成、11 项新增单元与 2 项原流程回归](docs/implementation/2026-10-21-p6-audit-permissions.md)通过；三种真实登录验证边界，四工具受限登录工作流成功；当前工作区钩子单元 {unit:,} 项通过。OS 身份/密钥 ACL 仍未验。\n- [ ] P6 真实业务接入：')
replace(ROOT/'ROADMAP.md','勾选不表示全部退出硬门通过：实际权限隔离、完整竞态/性能、真实 L2/L3 适配器及同候选\n统一冻结仍开放。','[审计数据库角色专项](docs/implementation/2026-10-21-p6-audit-permissions.md)另验 31 项集成，\n实际登录边界、固定函数路径、四工具受限登录工作流通过。\n勾选不表示全部退出硬门通过：OS 身份/密钥与锚点 ACL 隔离、完整竞态/性能、真实 L2/L3\n适配器及同候选统一冻结仍开放。')
replace(ROOT/'docs/implementation/README.md','| [P6 存活旧 owner 迟发与接管防重]',f'| [P6 审计数据库角色隔离](./2026-10-21-p6-audit-permissions.md) | 数据库角色专项通过；OS 隔离/WP06 开放 | 31 项集成、11 项新增单元、2 项原流程回归及 {unit:,} 钩子单元；真实数据库登录、只追加函数、列权限与四工具原流程 |\n| [P6 存活旧 owner 迟发与接管防重]')
adr=ROOT/'docs/adr/0057-p6-tool-governance-and-human-approval.md'
text(adr,adr.read_text(encoding='utf-8')+'''
### 2026-10-21 实施补充：审计数据库角色隔离

按 D8 增加由受信任部署者显式执行的权限入口，应用/锚定登录与 NOLOGIN 函数所有者
分离；追加和初始化函数以所有者最小权限执行，五函数固定搜索路径，收回 PUBLIC 执行、
表级/遗留列级权限。应用只可插入锚定待办身份列；状态、签名回执和锚点字段由独立
锚定登录更新。函数迁移后重新部署权限，失败同事务回滚，不改共享 public ACL。
实际登录正反向、临时表劫持及四工具工作流结果见[专项记录](../implementation/2026-10-21-p6-audit-permissions.md)。
本轮只完成数据库角色增量；OS 身份、私钥/锚点 ACL、完整竞态/性能和全部硬门统一冻结仍开放。
''')
rows=[{'path':p.relative_to(RAW).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 for p in sorted(RAW.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json']
text(RAW/'SHA256SUMS.json',json.dumps({'files':rows},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'sealed_files':len(rows),'unit_tests':unit}))
