"""只读复现 P5 方案审查的位置及当前 P4 协议，不连接数据库或模型。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def excerpts(path: Path, patterns: tuple[str, ...]) -> list[dict[str, object]]:
    return [
        {"line": number, "text": line}
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if any(pattern in line for pattern in patterns)
    ]


def inspect(root: Path) -> dict[str, object]:
    review = root / "docs/review/2026-10-17-p5-plan-review"
    before = review / "before/2026-10-17-p5-overall-implementation-plan.md"
    patterns = {
        "F-01": ("| WP08 |", "| WP09 |", "契约准备"),
        "F-02": ("五正五负", "真实输入和 gold"),
        "F-03": ("缺证据 ->", "补证以 hypothesis"),
        "F-04": ("S8 |", "中间报告", "获取已发布"),
        "F-05": ("现有 `POST /runs`",),
        "F-06": ("已验证财务数字", "人工核对至少 100"),
        "F-07": ("按文档及近重复家族", "先冻结同行业"),
        "F-08": ("快照在源端", "WP09 前冻结"),
    }
    sources = {
        "backend/app/workflow/domain.py": (
            "MAX_STATES =", "MAX_ACTIONS =", "MAX_REPLANS =",
            "new.states[: index + 1]", "保留的 State 必须保持",
        ),
        "backend/app/workflow/repository.py": (
            "wf.current_state_id, wf.phase = plan.states[index + 1]",
            "final_verify 发现未结预留", "wf.phase, run.status, run.finished_at",
        ),
        "backend/app/runs/executor.py": (
            "isinstance(action, RetrievalAction)", "await repository.settle_and_succeed(",
        ),
        "backend/app/api/routers/runs.py": (
            "async def create_run(", "run = await create_workflow(",
        ),
        "backend/app/api/schemas/runs.py": (
            "class CreateRunRequest(", "class ResumeRunRequest(", "request_id: uuid.UUID",
        ),
    }
    return {
        "scope": "document_review_and_read_only_source_inspection",
        "before_sha256": hashlib.sha256(before.read_bytes()).hexdigest(),
        "findings": {key: excerpts(before, terms) for key, terms in patterns.items()},
        "sources": {
            name: {
                "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest(),
                "locations": excerpts(root / name, terms),
            }
            for name, terms in sources.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = inspect(args.root.resolve())
    if any(not matches for matches in result["findings"].values()):
        raise SystemExit("审查前快照与定位规则不一致")
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output is None:
        print(payload)
    else:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(payload)
        print(json.dumps({"saved": str(args.output), "findings": len(result["findings"])}))


if __name__ == "__main__":
    main()
