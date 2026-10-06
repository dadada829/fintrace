"""离线校验 Gold；访问清单预检先于正文读取，不连接 DB/模型或运行候选。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from scripts.p3_gold_contract import load_gold


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("--access-manifest", type=Path, required=True)
    parser.add_argument("--operator", choices=("engineer", "project_owner"), default="engineer")
    parser.add_argument("--formal", action="store_true")
    parser.add_argument("--require-bindings", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        gold, digest = load_gold(args.gold, args.access_manifest, operator=args.operator)
        incomplete = gold.readiness(require_bindings=args.require_bindings) if args.formal else []
        if (
            args.require_bindings
            and not args.formal
            and any(c.binding.state != "bound" for c in gold.cases)
        ):
            incomplete.append("运行 binding 未完成")
        result = {
            "status": "input_incomplete" if incomplete else "annotation_valid",
            "formal_acceptance": False,
            "gold_sha256": digest,
            "cases": len(gold.cases),
            "negative_controls": len(gold.negative_controls),
            "bindings_declared": all(c.binding.state == "bound" for c in gold.cases),
            "corpus_verified": False,
            "incomplete": incomplete,
        }
        exit_code = 2 if incomplete else 0
    except (OSError, ValueError, ValidationError) as exc:
        # 不输出 ValidationError 的输入片段，防止封存内容进入工程日志。
        result = {
            "status": "invalid_input",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
        }
        exit_code = 1
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        if args.output.resolve() in (args.gold.resolve(), args.access_manifest.resolve()):
            raise SystemExit("输出路径不得覆盖输入")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body, encoding="utf-8")
    print(body, end="")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
