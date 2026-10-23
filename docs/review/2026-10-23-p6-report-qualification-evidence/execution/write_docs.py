"""仅按最终机器结果生成 P6 记录；共享索引在 index 中排除原有 P3 增量。"""
import json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
PUBLIC=ROOT/'docs/review/2026-10-23-p6-report-qualification-evidence'
result=json.loads((PUBLIC/'results.json').read_text(encoding='utf-8'))
assert result['status']=='passed'
count=result['tests_passed'];sources=result['sources_verified'];units=result['hooks']['tests'];group_count=len(result['groups'])
link='docs/implementation/2026-10-23-p6-report-qualification.md'
rows='| 分组 | 最终通过 |\n| --- | --- |\n'+''.join(f"| {name} | {r['tests']}/{r['tests']} |\n" for name,r in result['groups'].items())
latency_rows='| 操作 | 样本 | P50 ms | P95 ms |\n| --- | --- | --- | --- |\n'+''.join(f"| {r['operation']} | {r['samples']} | {r['p50_ms']} | {r['p95_ms']} |\n" for r in result['latency']['summary']['rows'])
cleanup=json.loads((WORK/'database-cleanup.json').read_text(encoding='utf-8'))
assert cleanup['schema_remaining']==cleanup['roles_remaining']==0
record=f'''# P6 报告导出新候选资格（2026-10-23）

ADR-0061 的本地报告导出已完成新候选工程验收：**{group_count} 组 {count}/{count}、Windows 实际双身份和正式独立延迟门全部通过，统一入口 `passed`**。真实财务内容的人工认可、其余真实 L2/L3 资源与生产生命周期仍开放，WP06 和 P6 总验收不关闭；生产标志继续为 false。

代码提交 `{result['code_commit']}`，冻结 {sources} 项源码及固定夹具；候选指纹 `{result['candidate_sha256']}`。全部适用门来自这一候选和 nonce，没有移植旧候选通过回执。此前增量专项与旧工程候选保留历史结论。

## 实现与恢复边界

启动受管报告 MCP 之前，只读核对独立 PostgreSQL 账本中当前部署的已发送调用与 SQLite 持久回执：当前调用/动作/请求身份、冻结部署、已结算结果摘要必须一致。缺失、不符或超时均停止接入；不会重发、解挂或结算 unknown。检查按流读取，受部署启动超时限制，不能静默建立空库继续。

恢复流程要求先停止发送方，使用 SQLite 原生一致性备份 API，恢复到冻结路径并保留完整 PG 历史。7 项实际 PG/SQLite 备份恢复用例纳入下方 report_export 组：已知成功/拒绝的旧备份阻止启动、完整备份允许启动；丢响应旧备份阻止启动并保留 pin，修复后仍保持 unknown；未发送或其他部署历史不被错认。PG 与 SQLite 同时回滚、历史被删除、同账户在线恶意替换及断电耐久性不在本次资格范围。

真实报告组的 19 份元数据证明绑定候选指纹/nonce，覆盖正文边界、实际 PG 锁竞争、Chrome 完整签核/审批/下载和备份恢复。`status` 独立检查 JSON 语义和逐文件摘要；即使 JUnit 未变，证明被修改也不能继承通过。旧候选未声称具有本轮新增资格。

## 最终有效结果

{rows}
总计 {count}/{count}，失败、错误、跳过均为 0。独立延迟门另执行 1 项，与 governance 中同名用例重叠，不增加去重分母。提交钩子单元 **{units}/{units}**、聚焦契约 **{result['focused_contract']['tests']}/{result['focused_contract']['tests']}** 均无失败/错误/跳过；与统一组存在重叠，不相加。离线锁、Ruff/格式和两个生产源文件的聚焦 mypy 通过。现有 Starlette/httpx 弃用告警保留。

既有治理兼容证据独立汇总：{result['engineering']['matrix_cells']} 格调用矩阵、{result['engineering']['real_process_terminations']} 次真实进程终止均通过；{result['engineering']['no_receipt_tools']} 个无回执工具在各三次恢复后仍按预期保持 unknown。{result['engineering']['late_owner_cases']} 个旧执行者迟发场景中，新执行者业务发送和旧方本地写入均为 0；{result['engineering']['secret_fixtures']} 组记录夹具明文泄漏为 0。审计真实追加 {result['engineering']['audit_clean_events']:,} 条干净事件，修改/截断/整链替换攻击共 {result['engineering']['audit_attacks_detected']}/90 检测成功。这些工具矩阵使用受控服务，真实业务资格单列。

本候选通过真实 P5 发布流程产生 {result['report_bytes']:,} 字节报告；真实 Chrome 完整展示内容，执行 approve → withdraw → approve（版本 0 → 1 → 2 → 3），完成 L2 审批、真实本地导出和受保护下载。下载字节数与 SHA-256 一致，预览/治理最小记录不带正文。受控报告验证工程接线，不代替负责人对财务内容的人工签核。

## 实际 Windows 账户

实际工程账户及独立 MCP 子进程的 Windows SID 与锚定身份分离；两次 MCP 进程均查询真实令牌和创建时间，不从父进程身份推定。{result['windows']['denials']} 项禁止权限被 Windows 以错误码 5 拒绝，两次签名和 complete 验签通过，{result['windows']['source_files']} 个部署源码摘要与候选一致。应用进程退出 0。

工程账户在全新受保护目录初始化 SQLite，经独立 MCP 实际创建/复用 **{result['windows']['report_storage_bytes']:,} 字节**受控存储输入，一份产物、两份逐调用回执；数据库、WAL、SHM 实际所有者为工程账户，目录所有者为独立锚定账户，ACL 未向范围外身份授权。只读连接写入被拒（SQLite 8），WAL 实际存在；关闭服务后新进程读回第二次调用自己的 reused 回执。该输入明确仅验证存储/权限，不能冒充 P5 发布或财务签核；`synchronous=2` 字段是观察连接探针，不声称直接测量 MCP 内部连接或断电保证。

应用 Python {result['windows_application_python']}，锚定/统一验收解释器见冻结环境，两侧依赖分别记录。新目录由本机锚定用户的系统提权进程创建并将所有者设回该身份；仅修改新目录 ACL，没有改变 D 盘根目录权限。实际工程账户仍是普通账户。只读独立复核本轮 Windows 的 1 个 schema、3 个角色残留均为 0，见[清理证明](../review/2026-10-23-p6-report-qualification-evidence/execution/database-cleanup.json)。

## 正式独立延迟

{latency_rows}
每操作 50 个原始纳秒样本、并发 1、连接池 8、预热剔除 0；以 nearest-rank 重算全部样本。正式测量先于功能组和 Windows 探针，实际 pytest 子进程持全局执行锁。本机 ASGI + 真实 PostgreSQL，不含浏览器、HTTP 网络与人工等待，不声明生产 SLA 或历史改善；业务发送和模型费用均为 0。

## 证据与复跑

[最终结果](../review/2026-10-23-p6-report-qualification-evidence/results.json)、[统一入口状态](../review/2026-10-23-p6-report-qualification-evidence/candidate-status.json)、[逐文件摘要](../review/2026-10-23-p6-report-qualification-evidence/SHA256SUMS.json)及[封存说明](../review/2026-10-23-p6-report-qualification-evidence/README.md)。原始失败仍留在 backend/var 私有目录，公开记录其摘要；未将失败/跳过项用于最终成绩。公开材料排除正文、数据库、私钥、凭据和 Chrome profile；如 URI 用户信息脱敏发生，原始和公开摘要另行登记。

仓库根目录使用 `backend/.venv/Scripts/python.exe -m scripts.p6_unified_acceptance`，依次 `freeze --candidate 新目录`、`latency --candidate 新目录`、逐组 `run --candidate 新目录 --group 组名`，最后 `status --candidate 新目录`。Windows 必须新建直接位于 D 盘的随机隔离目录，以本轮候选指纹/nonce 执行准备，再由实际工程账户运行和锚定身份签名、登记；准备脚本使用已验证的 PowerShell 7 入口，工程应用探针只在进程内用 `PYTHONUTF8=0` 解码原生 CP936。不能复签旧目录、覆盖旧尝试或运行其他组干扰独立延迟。

生产和真实财务内容签核仍未启用；未外发、未删除、未付费。原有 P3 工作区 12 行文档增量和未跟踪内容保留，不纳入此次提交。
'''
(ROOT/link).write_text(record,encoding='utf-8',newline='\n')
summary=f'新候选 {sources} 项冻结、{group_count} 组 {count}/{count}、Windows 实际导出/WAL ACL、原生备份恢复及独立延迟通过；{units} 钩子单元'

def transform(path,body):
    if path=='TODO.md':
        body=body.replace('更新日期：2026-10-22（Asia/Shanghai）','更新日期：2026-10-23（Asia/Shanghai）',1)
        body=re.sub(r'^\| P6 \|.*$',f'| P6 | 本地报告导出新候选工程 passed；WP06 开放 | [新候选资格]({link})；{group_count} 组 {count}/{count}、实际导出 ACL/恢复及独立延迟已验，真实财务内容人工签核与生产生命周期仍开放 |',body,count=1,flags=re.M)
        body=re.sub(r'当前优先按用户 2026-10-20 的要求推进 P6；.*?(?=P5 数据工作继续)',f'当前优先按用户 2026-10-20 的要求推进 P6；[ADR-0061 新候选资格]({link})已完成，{summary}，统一工程入口 passed。下一步为真实财务内容的人工签核、其余真实 L2/L3 接入及生产生命周期；WP06 不因工程通过关闭。旧候选与失败快照保留，不拼接成绩。',body,count=1)
        body=re.sub(r'^- \[ \] ADR-0061 第三阶段资格：.*$',f'- [x] ADR-0061 本地报告导出新候选工程资格：[实施与证据]({link})；{summary}，status passed，生产关闭。\n- [ ] ADR-0061 业务/生产资格：真实财务内容人工签核、生产身份与授权、部署/备份运行约束及生产生命周期；其余真实 L2/L3 资源单独接入，不把工程通过当成 P6/WP06 关闭。',body,count=1,flags=re.M)
    elif path=='ROADMAP.md':
        body=body.replace('更新日期：2026-10-22（Asia/Shanghai）','更新日期：2026-10-23（Asia/Shanghai）',1).replace('## 当前实施状态（2026-10-22）','## 当前实施状态（2026-10-23）',1)
        body=re.sub(r'^\| P6 \|.*$',f'| P6 | 本地报告导出新候选工程 passed；WP06 开放 | [新候选资格]({link})：{group_count} 组 {count}/{count}、实际导出/WAL ACL、备份恢复与独立延迟通过 | 真实财务内容人工签核、其余真实 L2/L3 资源与生产生命周期资格 |',body,count=1,flags=re.M)
        anchor='[已签核报告真实本地导出](docs/implementation/2026-10-22-p6-report-export.md)'
        lines=body.splitlines(keepends=True)
        for index,line in enumerate(lines):
            if line.startswith(anchor):
                lines.insert(index+1,f'\n[报告导出新候选资格]({link})现已完成：{summary}，统一入口 passed。真实财务内容人工签核、其余资源接入和生产生命周期仍开放，WP06 不关闭。\n')
                break
        body=''.join(lines)
    elif path=='docs/implementation/README.md':
        needle='| [P6 已签核报告的真实本地导出]'
        at=body.index(needle)
        body=body[:at]+f'| [P6 报告导出新候选资格](./2026-10-23-p6-report-qualification.md) | 本地导出工程入口 passed；人工业务/生产资格开放 | {summary} |\n'+body[at:]
    elif path=='docs/adr/README.md':
        body=re.sub(r'^P6 当前实施：.*$',f'P6 当前实施：[0061 已签核报告的本地受管导出](./0061-p6-published-report-local-export.md)已采纳，前两阶段适配器代码与新候选工程资格已交付，见[新候选记录](../implementation/2026-10-23-p6-report-qualification.md)：{summary}。真实财务内容人工签核及生产资格仍开放，生产默认关闭。',body,count=1,flags=re.M)
        lines=body.splitlines(keepends=True)
        for index,line in enumerate(lines):
            if '[0061]' in line:
                parts=line.split('|')
                parts[3]=' 已采纳；本地导出新候选工程 passed，实际 ACL/恢复已验；人工财务/生产资格开放 '
                lines[index]='|'.join(parts)
                break
        body=''.join(lines)
    return body

for path in ('TODO.md','ROADMAP.md','docs/implementation/README.md','docs/adr/README.md'):
    original=subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT).decode('utf-8')
    current=(ROOT/path).read_text(encoding='utf-8')
    staged=transform(path,original)
    (ROOT/path).write_text(transform(path,current),encoding='utf-8',newline='\n')
    blob=subprocess.check_output(['git','hash-object','-w','--stdin'],cwd=ROOT,input=staged.encode('utf-8')).decode().strip()
    subprocess.check_call(['git','update-index','--cacheinfo','100644,'+blob+','+path],cwd=ROOT)
adr=ROOT/'docs/adr/0061-p6-published-report-local-export.md'
body=adr.read_text(encoding='utf-8')
body=body.replace('## 触发重新评估的条件',f'### 第四阶段最终资格（2026-10-23）\n\n[新候选实施记录](../implementation/2026-10-23-p6-report-qualification.md)：{summary}，统一入口 passed；实际 Windows 两次签名/验签及 {result["windows"]["source_files"]} 个部署源码摘要通过。本轮仍不代替真实财务内容人工签核或生产生命周期资格，默认生产关闭，P6/WP06 开放。\n\n## 触发重新评估的条件',1)
adr.write_text(body,encoding='utf-8',newline='\n')
print(json.dumps({'record':link,'group_tests':count,'sources':sources,'hooks':units,'staged_shared_paths':4},ensure_ascii=False))
