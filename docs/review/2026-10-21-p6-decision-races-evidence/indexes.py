"""质量门通过后同步当前进度；不改写历史专项记录。"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
result=json.loads((WORK/'results.json').read_text(encoding='utf-8'))

def save(path,body):
    path.write_text(body,encoding='utf-8',newline='\n')

path=ROOT/'TODO.md'
body=path.read_text(encoding='utf-8')
line=f"- [x] P6 决策竞态/首版基线：[50 轮混合决策与取消边界](docs/implementation/2026-10-21-p6-decision-races.md)通过；20 项新增集成、9 项既有回归、7 项新增单元及 {result['mandatory_worktree_unit_cases']:,} 项钩子单元通过。修复重复决策、变更绑定重放和独立调用取消；创建/批准/读取各 50 个独立延迟样本。续批等剩余竞态和同候选统一验收继续开放。\n"
anchor='- [ ] P6 真实业务接入：'
assert anchor in body and 'P6 决策竞态/首版基线' not in body
body=body.replace(anchor,line+anchor,1)
body=body.replace('仍需完整竞态/性能及全部审计证据的统一冻结','仍需续批等剩余竞态及全部审计证据的统一冻结',1)
save(path,body)

path=ROOT/'docs/implementation/README.md'
body=path.read_text(encoding='utf-8')
anchor='| [P6 Windows 双身份'
assert anchor in body
row=f"| [P6 决策竞态与首版延迟基线](./2026-10-21-p6-decision-races.md) | 本轮专项通过；WP06 开放 | 50 轮混合决策、发送边界 6 组合；20 新集成/9 既有回归、7 新单元、{result['mandatory_worktree_unit_cases']:,} 钩子单元；各接口 50 样本 |\n"
save(path,body.replace(anchor,row+anchor,1))

path=ROOT/'ROADMAP.md'
body=path.read_text(encoding='utf-8')
anchor='勾选不表示全部退出硬门通过：完整决策竞态/性能、真实 L2/L3 适配器及同候选统一冻结仍开放。'
assert anchor in body
save(path,body.replace(anchor,'[决策竞态与首版基线](docs/implementation/2026-10-21-p6-decision-races.md)另完成 50 轮混合决策、取消/到期竞争和发送边界 6 组合；修复重复决策与取消收敛，创建/批准/读取各 50 样本。\n勾选不表示全部退出硬门通过：续批等剩余决策竞态、真实 L2/L3 适配器及同候选统一冻结仍开放。',1))

path=ROOT/'docs/adr/0057-p6-tool-governance-and-human-approval.md'
body=path.read_text(encoding='utf-8')
save(path,body+'''
### 2026-10-21 实施补充：决策重放、取消收敛与首版延迟

决策请求先取事务级 advisory 锁再回读已提交决定，避免同 ID 重叠请求冲突；重放比对
理由、版本、意图和 L3 批准目标。独立治理调用取消时持有效 lease/run 锁，复用未发送
意图清理；在途/unknown、资源 pin 和未结预算仍保留。新独立请求冻结审计链 ID，旧
配置从实际审计记录确定链，不能猜默认链。

50 轮批准/拒绝/重复批准均以真实 PG 锁等待证明重叠，另验取消/到期竞争和发送意图
提交前后取消/撤权/许可过期六组合。首版基线为单独串行 50 run、每接口 50 样本、
池大小 8，P50/P95 按 nearest-rank 汇总；只衡量 ASGI + PG 事务链路，没有合格历史
对照，不能声明生产 SLA 或改进。环境、精确数字及失败反例见[实施记录](../implementation/2026-10-21-p6-decision-races.md)。
本轮不是全部 D11 竞态或 WP06 统一关闭；续批/发送等剩余竞争、真实业务接入与全部
硬门的同候选冻结仍开放。
''')
print('P6 indexes updated; P3 content preserved in worktree')
