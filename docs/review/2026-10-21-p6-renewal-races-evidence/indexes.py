"""仅更新本轮 P6 当前进度，保留工作区 P3 变更。"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
result=json.loads((WORK/'results.json').read_text(encoding='utf-8'))

def save(path,body):
    path.write_text(body,encoding='utf-8',newline='\n')

path=ROOT/'TODO.md'
body=path.read_text(encoding='utf-8')
assert '- [ ] P6 真实业务接入：' in body and 'P6 续批竞争与来源恢复：' not in body
line=f"- [x] P6 续批竞争与来源恢复：[续批/领取/发送竞争专项](docs/implementation/2026-10-21-p6-renewal-races.md)通过；16 项新增集成、{result['regression_cases']} 项既有回归、{result['mandatory_worktree_unit_cases']:,} 项钩子单元通过。修复续批去重、旧 prepare 关闭新待批调用、停止任务续批和来源恢复阶段丢失；生命周期矩阵同候选统一验收继续开放。\n"
body=body.replace('- [ ] P6 真实业务接入：',line+'- [ ] P6 真实业务接入：',1)
body=body.replace('仍需续批等剩余竞态及全部审计证据的统一冻结','仍需生命周期矩阵及全部审计证据的同候选统一冻结',1)
save(path,body)

path=ROOT/'docs/implementation/README.md'
body=path.read_text(encoding='utf-8')
anchor='| [P6 决策竞态与首版延迟基线]'
assert anchor in body
line=f"| [P6 续批竞争与来源恢复](./2026-10-21-p6-renewal-races.md) | 本轮专项通过；WP06 开放 | 16 新集成（14 受限登录/2 来源流程）、{result['regression_cases']} 既有回归、{result['mandatory_worktree_unit_cases']:,} 钩子单元；同 ID 重放、领取仲裁及续批后原 run 恢复 |\n"
save(path,body.replace(anchor,line+anchor,1))

path=ROOT/'ROADMAP.md'
body=path.read_text(encoding='utf-8')
anchor='勾选不表示全部退出硬门通过：续批等剩余决策竞态、真实 L2/L3 适配器及同候选统一冻结仍开放。'
assert anchor in body
save(path,body.replace(anchor,'[续批与来源恢复专项](docs/implementation/2026-10-21-p6-renewal-races.md)修复请求去重、续批与领取/发送竞争及来源流程恢复，16 项新增集成通过。\n勾选不表示全部退出硬门通过：生命周期矩阵统一核验、真实 L2/L3 适配器及全部审计证据同候选冻结仍开放。',1))

path=ROOT/'docs/adr/0057-p6-tool-governance-and-human-approval.md'
body=path.read_text(encoding='utf-8')
save(path,body+'''
### 2026-10-21 实施补充：续批与步骤领取仲裁、来源恢复

续批请求按独立命名空间的去重 ID 先串行化。新续批必须同时满足 run 未终结/取消/
停止消耗、step 仍 pending、旧许可有效且未消费。步骤领取与续批共用 run 锁：
治理 start_step 通过默认可选的事务内 precondition 重验可执行阶段；续批先成功则
旧 prepare 不得启动新一代待批动作，步骤先 running 则新续批返回冲突，即使尚未
提交 dispatch。该更早的领取仲裁不等于供应商已经执行，不改变 unknown 保守恢复。

来源流程续批挂起前保存恢复阶段，新批准后继续同一 P5 run。旧请求去重回读允许保留，
不等于让取消/终态任务产生新审批；续批仍受原绝对截止、次数和累计尝试/预算上限约束。
16 项新增集成与按影响范围的既有回归见[实施记录](../implementation/2026-10-21-p6-renewal-races.md)。
本轮补齐续批工程专项，不代表全部 D11 生命周期硬门和 WP06 已同候选统一关闭；
真实业务适配、供应商能力、内容签核及生产生命周期继续开放。
''')
print('P6 progress indexes updated')
