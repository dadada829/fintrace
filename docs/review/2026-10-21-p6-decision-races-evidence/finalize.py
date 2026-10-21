"""从实际 JUnit/纳秒样本生成结果与封存；不把中间故障计入最终分母。"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / 'docs/review/2026-10-21-p6-decision-races-evidence'
REPORT = ROOT / 'docs/implementation/2026-10-21-p6-decision-races.md'


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def passed(name):
    cases = list(ET.parse(WORK/name).getroot().iter('testcase'))
    assert cases and all(not any(c.findall(t) for t in ('failure','error','skipped')) for c in cases), name
    return len(cases)


def main():
    candidate = json.loads((WORK/'candidate.json').read_text(encoding='utf-8'))
    commit = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    for row in candidate['source_files']:
        assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['sha256'],row['path']
        blob = subprocess.check_output(['git','show',f"{commit}:{row['path']}"],cwd=ROOT)
        assert (ROOT/row['path']).read_bytes().replace(b'\r\n',b'\n')==blob,row['path']
    counts = {n:passed(n+'.xml') for n in ('final','legacy','baseline-final','unit-scoped','unit-hook')}
    assert counts['final']==20 and counts['legacy']==9 and counts['baseline-final']==1 and counts['unit-scoped']==7
    rounds = json.loads((WORK/'final/fifty-rounds.json').read_text(encoding='utf-8'))['rounds']
    assert len(rounds)==50 and all(len(r['postgres_waiters'])>=3 and r['terminal_audit_events']==1 for r in rounds)
    metrics=json.loads((WORK/'latency-final/latency.json').read_text(encoding='utf-8'))
    assert all(r['samples']==50 for r in metrics['rows'])
    approved=sum(r['terminal']=='approved' for r in rounds)
    result={'code_commit':commit,'frozen_files':len(candidate['source_files']), 'new_integration_cases':counts['final'],
            'legacy_integration_cases':counts['legacy'],'baseline_replay_cases':counts['baseline-final'],
            'new_unit_cases':counts['unit-scoped'],'mandatory_worktree_unit_cases':counts['unit-hook'],
            'failures':0,'errors':0,'skipped':0,'race_rounds':50,'race_requests':150,
            'approved_rounds':approved,'denied_rounds':50-approved,'latency':metrics['rows'],
            'production_enabled':False,'unified_wp06_candidate':False,'cost_yuan':0}
    write(WORK/'results.json',result)
    RAW.mkdir(parents=True,exist_ok=True)
    replacements=[]
    pattern=re.compile(r'(postgresql(?:\+\w+)?://[^:\s\'"<>]+:)[^@\s\'"<>]+(@)')
    for source in sorted(WORK.rglob('*')):
        if not source.is_file() or source.suffix not in ('.json','.xml','.log','.txt','.csv','.py'):
            continue
        if source.name in ('stage_docs.py','verify.py'):
            continue
        relative=source.relative_to(WORK)
        destination=RAW/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        body=source.read_text(encoding='utf-8-sig')
        body,n=pattern.subn(r'\1[REDACTED_URI_PASSWORD]\2',body)
        if n:
            replacements.append({'path':relative.as_posix(),'replacements':n,'original_sha256':hashlib.sha256(source.read_bytes()).hexdigest()})
        destination.write_text(body,encoding='utf-8',newline='\n')
    for path in candidate['owned']+[r['path'] for r in candidate.get('git_line_ending_equivalence',[])]:
        target=RAW/'source'/path
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/path,target)
    write(RAW/'redaction.json',{'policy':'只归档测试输出、公开源码与摘要；遮盖 URI 密码','files':replacements})
    rows='\n'.join(f"| {r['operation']} | {r['samples']} | {r['p50_ms']} | {r['p95_ms']} |" for r in metrics['rows'])
    REPORT.write_text(f'''# P6 决策竞态、取消收敛与首版延迟基线

实施时间：2026-10-21（Asia/Shanghai），代码/测试提交 `{commit[:7]}`。本轮完成局部并发与性能专项，P6 WP06 总验收继续开放；费用 ¥0，生产未启用，未 push。

| 发现 | 最终修复与回归 |
|---|---|
| F-01 同 ID 并发重放冲突 | 决策请求先取事务级 advisory 锁，再读取已提交决定；重复批准/拒绝均回读相同结果。真实受限数据库登录、锁等待证明重叠 |
| F-02 旧请求 ID 接受变更绑定 | 比对 reason、expected_version、intent 及 L3 批准目标；变更 reason/版本/意图三项回归拒绝，原 L3 权限/目标流程回归通过。未声明对无语义 L2 confirm_target 做字节摘要 |
| F-03 独立治理调用取消未收敛 | 在有效 lease 和 run 行锁内复用未发送调用清理；等待审批/已批准及旧配置共 4 案均 canceled、调用 denied、pin 释放。新请求冻结链 ID，旧请求从实际审计记录取链；在途/unknown 和未结预算保留 |

最终有效验证：新增集成 **20/20**，既有集成回归 **9/9**，新增分位数单元 **7/7**，单独基线复跑 **1/1**；以上均失败 0、错误 0、跳过 0。强制提交钩子当前工作区单元 **{counts['unit-hook']:,}/{counts['unit-hook']:,}** 通过，包含上述 7 项及工作区原有 P3 测试，不重复相加。Ruff/format 与 3 个运行时文件 mypy 通过。

混合决策采用 **50 轮 × 3 请求 = 150 请求**；每轮批准、拒绝、重复批准三个参与者均实际进入 PostgreSQL 锁等待后释放 run 行锁。最终批准 **{approved}/50**、拒绝 **{50-approved}/50**，每轮恰好一个终态审计事件，批准恰好一张许可、拒绝无许可，同一获胜请求的成功响应一致；此项业务发送 **0**。

另验批准与取消、批准与到期各 1 组竞争，均无发送、未发送 pin 清零。发送意图提交前/后 × 取消/撤权/许可过期 **6/6** 组合通过：提交前发送 **0/3**，提交后 **3/3** 案各发送 1 次且结算成功，pin 与未结预算清零。许可过期通过测试自有行数据库时钟制造，不冒充等待实际 TTL。未知结果取消 **1/1** 保持 running/unknown，**1** 个活动 pin 和 **1** 个预算引用保留；原业务发送 1 次，取消清理没有重发。该用例丢弃真实 stdio 假服务响应、直接验推进器，供应商对账恢复另由既有回归验证。

首版工程基线使用独立无竞争复跑：全新随机 schema，串行 50 个独立 run，每个依次创建、批准、读取调用；连接池 8，无排除预热样本。应用使用实际非超级用户登录，无直接 audit 写权限；Windows Python {candidate['python'].split()[0]}、PostgreSQL 16.15，完整环境/依赖见候选摘要。只测本机 ASGI + 实际 PostgreSQL 往返，排除浏览器/HTTP 网络、人工审批、MCP 业务执行和模型耗时；不是生产端到端 SLA 或吞吐压测。分位数使用 nearest-rank，第 25/48 个有序样本分别为 P50/P95。

| 接口动作 | 样本数 | P50 ms | P95 ms |
|---|---:|---:|---:|
{rows}

该基线没有合格历史对照，不声明改善百分比或绝对达标；以后相同环境与规模下按 ADR-0057 对无法解释的 >20% 退化调查。并行回归期间的样本仍留原始证据，但只使用最后这次单独复跑作为基线。Redis 初始化曾降级，测试目标为 PostgreSQL 治理事务路径，不将本轮描述为依赖整体健康；TestClient 弃用告警保留。

同一轮最终运行时源码未再修改，冻结 **{len(candidate['source_files'])}** 个源码/配置摘要；代码提交逐一核对。少量既有迁移文件工作区 CRLF 与 Git LF 仅行尾不同，候选摘要同时记录两类 hash 并封存工作区原字节，不改写测试时源码。原始失败、测试夹具修正与中断记录另存，不计最终分母。中断夹具仅清理明确捕获的自有随机 schema/角色，残留均 0；其余夹具正常 finally 清理。

[结果 JSON](../review/2026-10-21-p6-decision-races-evidence/results.json)、[纳秒样本](../review/2026-10-21-p6-decision-races-evidence/baseline-final/baseline.json)、[竞态明细](../review/2026-10-21-p6-decision-races-evidence/final/fifty-rounds.json)、[复跑入口与证据索引](../review/2026-10-21-p6-decision-races-evidence/README.md)。

下一步补续批与发送竞争等剩余决策矩阵，再冻结全部 P6 硬门统一候选；本轮不将此前分散矩阵、真实进程终止及双身份结果拼成统一验收。真实 L2/L3 适配器、供应商能力、报告内容签核和生产生命周期仍开放。既有 P3 工作区改动保留。
''',encoding='utf-8',newline='\n')
    (RAW/'README.md').write_text('''# P6 决策竞态与首版基线证据

最终分母见 results.json；final.xml 为 20 项新增集成，legacy.xml 为 9 项原流程回归，unit-scoped.xml 为 7 项新增单元，unit-hook.xml 为当前工作区钩子单元。baseline-final.xml 与 baseline-final/ 为唯一基线口径；latency-final/ 为 nearest-rank 汇总。

candidate.json 冻结源码/配置和实际解释器依赖，source/ 保存 7 个本轮修改文件。已有源码可由 results.json 的 code_commit 还原。SHA256SUMS.json 覆盖本目录除清单本身以外所有文件。

在仓库根设置 PYTHONPATH 为仓库根、PYTHONUTF8=1；进入 backend，使用 .venv/Scripts/python.exe -m pytest tests/test_p6_decision_races_integration.py tests/test_p6_dispatch_boundaries_integration.py -m integration。需要现有私有测试 PostgreSQL，fixture 使用新随机 schema/真实受限登录，测试结束清理。设置 P6_DECISION_EVIDENCE_DIR 可保存 JSON。

单独运行 tests/test_p6_decision_races_integration.py::test_fifty_uncontended_create_approve_read_baseline，再用 scripts/p6_governance_latency_summary.py --input <baseline.json> --output <新目录> 汇总；不要同时运行其他负载测试。不需要任何付费模型请求。

repro/、repro-binding/、repro-cancel-v4/ 是真实缺陷反例；repro-cancel、v2、v3 是夹具 SQL 修正过程，cancel-fix-v1 是收敛检查修正前记录，不能当作最终结果。boundaries-v1 在超时排查中中断，无有效完整 JUnit；boundaries-v2 揭示测试 worker 注册表未与 API 对齐；boundaries-v3 修正后 11 项通过，final 为完整 20 项。原日志不覆盖。

primary-v1/fix-v1 等为中间专项；final/baseline.json 同时有并行回归负载，不能替代单独基线。interruption-cleanup.json 仅涉及被中断夹具的精确随机命名空间，未触及其他库/角色。日志 PostgreSQL URI 密码遮盖记录见 redaction.json；无私钥、令牌配置或 DSN 文件归档。
''',encoding='utf-8',newline='\n')
    write(RAW/'SHA256SUMS.json',{'algorithm':'sha256','files':[{'path':p.relative_to(RAW).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(RAW.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json']})
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()
