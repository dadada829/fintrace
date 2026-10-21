"""由真实 JUnit/状态回执生成最终续批报告与字节清单。"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-renewal-races-evidence'


def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')


def cases(name):
    rows=list(ET.parse(WORK/name).getroot().iter('testcase'))
    assert rows and all(not any(row.findall(t) for t in ('failure','error','skipped')) for row in rows),name
    return rows


def git_blobs(specifications):
    raw=subprocess.check_output(['git','cat-file','--batch'],input=''.join(s+'\n' for s in specifications).encode(),cwd=ROOT)
    offset=0
    blobs=[]
    for spec in specifications:
        end=raw.index(b'\n',offset)
        header=raw[offset:end].split()
        assert header[1]==b'blob',spec
        size=int(header[2]);offset=end+1
        blobs.append(raw[offset:offset+size]);offset+=size+1
    assert offset==len(raw)
    return blobs


def main():
    candidate=json.loads((WORK/'candidate.json').read_text(encoding='utf-8'))
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    source=candidate['source_files']
    blobs=git_blobs([f"{commit}:{r['path']}" for r in source])
    endings=[]
    for row,blob in zip(source,blobs,strict=True):
        original=(ROOT/row['path']).read_bytes()
        assert hashlib.sha256(original).hexdigest()==row['sha256'],row['path']
        assert original.replace(b'\r\n',b'\n')==blob,row['path']
        if original!=blob:
            endings.append({'path':row['path'],'working_sha256':row['sha256'],'committed_sha256':hashlib.sha256(blob).hexdigest(),'difference':'working CRLF vs committed LF'})
    candidate['git_line_ending_equivalence']=endings
    write(WORK/'candidate.json',candidate)
    final=cases('final-v2.xml');regression=cases('regression.xml');unit=cases('unit-hook.xml')
    assert len(final)==16
    groups=dict(sorted(Counter(r.attrib['classname'].rsplit('.',1)[-1] for r in regression).items()))
    for name in ('renewal-dupe-True','renewal-before-start','renewal-bounds','renewal-workflow-False','renewal-workflow-True'):
        assert (WORK/'final-v2'/f'{name}.json').is_file()
    cleanup=json.loads((WORK/'database-final.json').read_text(encoding='utf-8'))
    assert cleanup['remaining_p6_acl_schemas']==0 and cleanup['remaining_fixture_roles']==0
    result={'code_commit':commit,'new_integration_cases':len(final),'restricted_login_cases':14,'source_workflow_cases':2,
            'regression_cases':len(regression),'regression_groups':groups,'mandatory_worktree_unit_cases':len(unit),
            'new_unit_cases':0,'failures':0,'errors':0,'skipped':0,'frozen_files':len(source),
            'production_enabled':False,'unified_wp06_candidate':False,'cost_yuan':0}
    write(WORK/'results.json',result)
    RAW.mkdir(parents=True,exist_ok=True)
    pattern=re.compile(r'(postgresql(?:\+\w+)?://[^:\s\'"<>]+:)[^@\s\'"<>]+(@)')
    redactions=[]
    for path in sorted(WORK.rglob('*')):
        if not path.is_file() or path.suffix not in ('.json','.xml','.log','.py','.txt') or path.name in ('stage_docs.py','verify.py'):
            continue
        body=path.read_text(encoding='utf-8-sig');body,n=pattern.subn(r'\1[REDACTED_URI_PASSWORD]\2',body)
        relative=path.relative_to(WORK)
        if n:redactions.append({'path':relative.as_posix(),'replacements':n,'original_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
        target=RAW/relative;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(body,encoding='utf-8',newline='\n')
    for path in candidate['owned']+[r['path'] for r in endings]:
        target=RAW/'source'/path;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/path,target)
    write(RAW/'redaction.json',{'policy':'测试回执、公开源码及摘要白名单；遮盖 URI 密码，不归档密钥/连接配置','files':redactions})
    regression_rows='\n'.join(f'| {name} | {count}/{count} |' for name,count in groups.items())
    report=f'''# P6 续批竞争与流程恢复专项

实施时间：2026-10-21（Asia/Shanghai），代码/测试提交 `{commit[:7]}`。承接[决策竞态与首版基线](2026-10-21-p6-decision-races.md)，本轮补续批与执行竞争、停机状态和来源流程恢复；费用 ¥0，生产未启用，未 push。WP06 总验收仍开放。

| 发现 | 最终修复与回归 |
|---|---|
| F-01 同一续批请求并发返回冲突 | 先取带续批命名空间的事务 advisory 锁，再回读提交结果；同 ID 两次 202 且结果相同，不同 ID 仅一个 202，均只有第 2 代待批记录 |
| F-02 旧执行流程关闭新审批的调用 | 续批只接受 pending 步骤；共享 start_step 增加默认 None 的事务内 precondition，治理入口在同一 run 锁下重验可执行阶段。续批先成功时旧 prepare 不得开始步骤，step_started 事件 0、发送 0、预算引用 0；批准后继续原 run，实际发送 1 次。步骤先开始或发送意图已提交时续批 409，原动作各发送 1 次并成功 |
| F-03 取消/终态/停止消耗仍创建审批 | 持父锁校验 run 生命周期，三类新续批均 409，不新增审批。旧去重请求允许回读，不等于新建；改变版本或 call 返回 404 |
| F-04 来源流程续批丢失恢复阶段 | 挂起前保留来源流程阶段。普通续批与 prepare/start 之间续批两案均批准成功，继续同一个 P5 run，最终成功且各发送 1 次 |

最终新增集成 **16/16**：其中 **14** 项使用真实受限应用数据库登录、**2** 项复用原 P5 来源流程夹具；后两项使用夹具原数据库身份，不冒充受限角色覆盖。既有集成回归 **{len(regression)}/{len(regression)}**，强制钩子当前工作区单元 **{len(unit):,}/{len(unit):,}**，均失败 0、错误 0、跳过 0。本轮未新增单元；钩子总数包括原有 P3 工作区测试。Ruff/format 与 3 个运行时文件 mypy 通过。

| 既有回归模块 | 通过 |
|---|---:|
{regression_rows}

去重和取消/续批竞争使用数据库行锁控制，确认双方真实进入 PostgreSQL 锁等待再释放；prepare/start、start/dispatch、dispatch/RPC 三个窗口在实际 worker 对应事务外暂停。没有以单纯 asyncio.gather 冒充竞争。新一代批准仍由原审批入口完成，worker 不代批。

连续显式续批 **3/3** 成功，第 **4** 次拒绝；每次原绝对截止、call/step 累计尝试和预算上限完全一致，前三代许可 invalidated/attempts=0，当前许可 available/attempts=0，最终实际发送 1 次。许可过期、绝对截止过期 **2/2** 拒绝；过期由数据库时钟修改自有行制造，不冒充实际等待 TTL。取消/续批竞争以两种请求启动顺序运行 **2/2**，本次均取消先完成，随后收敛 canceled/denied、活动 pin 0、发送 0。

本轮按影响范围增量验证：既有回归在来源续批恢复阶段的最后补丁前启动；其经过的 P4 领取/租约/预算、原审批、独立调用及非续批来源流程代码路径未再变动，最后补丁所影响的来源续批已纳入最终 16 项完整复跑。不能把这组增量结果描述为全部 P6 硬门统一候选关闭，也不把旧候选的延迟数字搬成本轮新基线。

冻结 **{len(source)}** 个源码/配置摘要。工作区既有迁移 CRLF 与提交 LF 的差异只做双摘要与原字节封存，不改变测试源码。本轮受限夹具角色/schema 与 P4 回归 schema 最终残留 0；另有 3 个 p6_test 命名空间的唯一 run 均创建于 2026-10-19，早于本轮首探针，原样保留，未按前缀批量删除。Redis 初始化降级与第三方 TestClient 弃用告警保留，不声明依赖整体健康。

[最终结果](../review/2026-10-21-p6-renewal-races-evidence/results.json)、[候选摘要](../review/2026-10-21-p6-renewal-races-evidence/candidate.json)、[复跑入口与原始证据](../review/2026-10-21-p6-renewal-races-evidence/README.md)。原始缺陷反例、夹具修正和中间专项均另存，未覆盖、未计最终分母。

下一步盘点并冻结 WP06 全部硬门的统一验收入口；真实 L2/L3 适配器、逐供应商幂等/对账能力、报告内容签核和生产生命周期继续开放。既有 P3 改动保留。
'''
    (ROOT/'docs/implementation/2026-10-21-p6-renewal-races.md').write_text(report,encoding='utf-8',newline='\n')
    (RAW/'README.md').write_text('''# P6 续批竞争与恢复证据

最终分母：final-v2.xml 为 16 项新增集成，regression.xml 为既有模块回归，unit-hook.xml 为当前工作区强制单元。results.json 汇总数字；final-v2/ 保存受限登录和来源流程实测回执。

candidate.json 保存测试时源码/配置和解释器依赖摘要，source/ 保存本轮 4 文件和仅行尾不同的既有迁移原字节。完整源代码可按结果中的 code_commit 还原；SHA256SUMS.json 覆盖本目录除清单本身外全部文件。

复跑：在仓库根设置 PYTHONPATH 为仓库根、PYTHONUTF8=1，进入 backend，执行 .venv/Scripts/python.exe -m pytest tests/test_p6_renewal_races_integration.py -m integration。P6_DECISION_EVIDENCE_DIR 设置为新的输出目录可保存 JSON。需要现有私有测试 PostgreSQL；夹具创建随机 schema/临时受限角色并 finally 清理，不需要任何付费模型请求。

repro.xml 为原始 7 项中的 5 个缺陷失败/2 个正对照；repro-start.xml 是旧 prepare 误关闭新待批动作的真实反例。repro-workflow.xml 为 fixture 别名修正前的 2 个测试搭建错误，不作为产品缺陷；repro-workflow-v2.xml 的 2 个失败为实际来源恢复阶段缺失。fix-v1、final 和 workflow-fix 是中间通过记录，最终数字只取 final-v2。既有回归启动于最后来源续批补丁前，结果的复用范围见实施记录，不冒充完整统一候选。

所有时间/预算/许可变更只作用于测试自有行；无私钥、生产连接配置或令牌配置归档。URI 密码遮盖记录见 redaction.json。standalone 与来源流程身份边界不同，不能合并宣称 16 个实际受限登录用例。
''',encoding='utf-8',newline='\n')
    write(RAW/'SHA256SUMS.json',{'algorithm':'sha256','files':[{'path':p.relative_to(RAW).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(RAW.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json']})
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()

