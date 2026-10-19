"""只读定位 P6 原稿与既有 P4 契约；不执行 P6、数据库或模型。"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
ADR = "docs/adr/0057-p6-tool-governance-and-human-approval.md"


def locations(path: Path, needles: list[str]) -> list[dict]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    result = []
    for needle in needles:
        matched = [
            {"line": index, "text": line.strip()}
            for index, line in enumerate(lines, 1)
            if needle in line
        ]
        if not matched:
            raise ValueError(f"证据定位发生变化：{path}: {needle}")
        result.extend(matched)
    return result


def function(path: str, name: str) -> dict:
    source = (ROOT / path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    node = next(
        n
        for n in tree.body
        if isinstance(n, (ast.AsyncFunctionDef, ast.FunctionDef)) and n.name == name
    )
    segment = ast.get_source_segment(source, node)
    return {
        "path": path,
        "function": name,
        "line": node.lineno,
        "parameters": [arg.arg for arg in node.args.args],
        "owns_session": "async with factory() as session" in segment,
        "commits": "await session.commit()" in segment,
    }


def inspect() -> dict:
    before = BASE / "before" / ADR
    # 这些是原稿现场证据，并非对尚未实现的 P6 宣称运行缺陷。
    needles = {
        "F-01": ["工具状态、步骤状态、结算、结果摘要、事件与审计同事务提交"],
        "F-02": ["并持久挂起及释放执行 lease"],
        "F-03": ["仅在既有计划允许时转入其他合法步骤或重规划"],
        "F-04": ["创建独立的 `governed_tools` 执行 run"],
        "F-05": ["受信任启动配置提供不可猜测的独立操作者令牌", "展示工具、风险"],
        "F-06": ["可证明未发送才按政策安排同一动作的有限重试"],
        "F-07": ["报告外发审批绑定", "删除文档、清理运行业务数据"],
        "F-08": ["独立锚点保存单调序号及最新收据"],
        "F-09": ["拒绝后 20 次重规划", "覆盖 API/workflow/replan/resume/replay"],
    }
    evidence = {key: locations(before, values) for key, values in needles.items()}
    repository = "backend/app/runs/repository.py"
    transactions = [
        function(repository, name)
        for name in ("deny_step", "settle_and_succeed", "begin_model_call")
    ]
    if not all(item["owns_session"] and item["commits"] for item in transactions):
        raise ValueError("既有 P4 事务边界已变化，需要重新审查")
    code_evidence = {
        "transactions": transactions,
        "denial": locations(
            ROOT / repository,
            [
                "await _stop_workflow_consumption(session, run, reason_code, reason)",
                "run.consumption_stopped = True",
            ],
        ),
        "parallel_group": locations(
            ROOT / "backend/app/workflow/engine.py",
            ["async with asyncio.TaskGroup() as group:", "raise MemberFailedError"],
        ),
        "join": locations(
            ROOT / "backend/app/workflow/repository.py",
            ["run.consumption_stopped = True", "join 尚未齐备"],
        ),
        "lookup": locations(
            ROOT / repository,
            ["run 已停止新消耗，不发起模型或远程对账调用"],
        ),
        "create_request": locations(
            ROOT / repository,
            ["create_request: tuple[str, uuid.UUID, str] | None = None"],
        ),
        "replans": locations(ROOT / "backend/app/workflow/domain.py", ["MAX_REPLANS = 2"]),
        "workflow_kind": locations(
            ROOT / repository,
            ['if workflow_request is not None and kind != "due_diligence":'],
        ),
        "worker_kind": locations(
            ROOT / "backend/app/runs/worker.py", ['if run.kind == "due_diligence":']
        ),
    }
    round_one = BASE / "round-01" / Path(ADR).name
    round_two = BASE / "round-02" / Path(ADR).name
    round_three = BASE / "round-03" / Path(ADR).name
    round_four = BASE / "round-04" / Path(ADR).name
    later_evidence = {
        "F-10": locations(round_one, ["治理事务依次锁 run"]),
        "F-11": locations(
            round_one,
            ["超过许可有效期/尝试上限则重新确认且保留原动作身份", "须通过新审批处理"],
        ),
        "F-12": locations(round_one, ["线性治理 run 也需有持久等待原因及可领取条件"]),
        "F-13": locations(round_one, ["服务端只配置令牌摘要及主体/权限/版本映射"]),
        "F-14": locations(
            round_two,
            ["派生执行继承来源 run 的拒绝约束", "run＋能力族唯一拒绝约束"],
        ),
        "F-15": locations(
            round_three,
            [
                "只有内容不变且旧尝试全部确定未执行/未发送",
                "只对已确认无发送意图的过期等待收尾及释放 pin",
            ],
        ),
        "F-16": locations(
            round_four,
            ["仅有权威的最终“未执行”证明", "DB lease/fencing 约束本地领取和提交"],
        ),
    }
    return {
        "scope": "document_and_existing_source_only",
        "original_document": str(before.relative_to(ROOT)).replace("\\", "/"),
        "original_findings": evidence,
        "later_round_findings": later_evidence,
        "existing_source_evidence": code_evidence,
        "p6_runtime_executed": False,
        "database_executed": False,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    sys.stdout.write(json.dumps(inspect(), ensure_ascii=False, indent=2) + "\n")
