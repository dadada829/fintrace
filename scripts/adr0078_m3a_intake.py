"""Verify ADR-0078 M3a source custody and draft routing without running an answer."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.models import ComparisonKind, Intent
from app.rag.query_analysis import match_r06_question
from scripts.export_score_calibration import load, sha

TEMPLATES = {"comparison", "r06", "disclosure"}


def verify_intake(sources_path: Path, draft_path: Path, original_dirs: list[Path]) -> dict:
    intake = load(sources_path)
    draft = load(draft_path)
    if draft["sources_sha256"] != sha(sources_path):
        raise ValueError("question draft does not bind the registered sources")
    if draft["status"] != "pending_independent_gold_review":
        raise ValueError("this preflight is for a draft before independent Gold review")

    excluded = {row["cik"] for row in intake["excluded_issuers"]}
    sources = {row["source_key"]: row for row in intake["sources"]}
    if len(sources) != len(intake["sources"]) or len(
        {r["sha256"] for r in sources.values()}
    ) != len(sources):
        raise ValueError("duplicate filing registration")
    for row in sources.values():
        if row["cik"] in excluded:
            raise ValueError(f"previously exposed issuer in intake: {row['issuer']}")
        filename = row["filename"]
        require_url = (
            f"https://www.sec.gov/Archives/edgar/data/{row['cik']}/{row['accession']}/{filename}"
        )
        if Path(filename).name != filename or row["url"] != require_url:
            raise ValueError(f"filing origin does not match registration: {row['source_key']}")
        originals = [root / filename for root in original_dirs if (root / filename).is_file()]
        if not originals or any(
            path.stat().st_size != row["bytes"] or sha(path) != row["sha256"] for path in originals
        ):
            raise ValueError(f"missing or changed original: {row['source_key']}")

    counts: Counter[str] = Counter()
    ids: set[str] = set()
    for case in draft["cases"]:
        key, template = case["id"], case["template"]
        scope = case["source_keys"]
        if key in ids or template not in TEMPLATES or not scope or len(set(scope)) != len(scope):
            raise ValueError(f"invalid or duplicate draft case: {key}")
        if any(sources[source_key]["issuer"] != case["issuer"] for source_key in scope):
            raise ValueError(f"case crosses issuer scope: {key}")
        validate_route(key, template, case["request"])
        counts[template] += 1
        ids.add(key)
    if counts.keys() != TEMPLATES:
        raise ValueError("the draft must cover all three M3a templates")
    return {
        "draft_sha256": sha(draft_path),
        "verified_originals": len(sources),
        "issuer_count": len({row["cik"] for row in sources.values()}),
        "draft_cases_by_template": dict(counts),
        "gold_review_complete": False,
    }


def validate_route(key: str, template: str, request: dict) -> None:
    # Database document IDs are assigned on ingestion. Intent parsing just needs a nonempty scope.
    allowed = [UUID(int=1)]
    parsed = _parse(
        RetrieveRequest(
            query=request["query"],
            metric_code=request.get("metric_code"),
            allowed_doc_ids=allowed,
        )
    )
    if parsed.constraints.period is None:
        raise ValueError(f"draft case has no resolvable period: {key}")
    if template == "comparison" and (
        parsed.comparison is None
        or parsed.comparison.kind not in {ComparisonKind.YOY, ComparisonKind.SEQUENTIAL}
        or parsed.comparison.base_period is None
    ):
        raise ValueError(f"draft comparison does not bind an operation and base period: {key}")
    if template == "r06" and match_r06_question(request["query"]) is None:
        raise ValueError(f"draft R06 case does not select the registered template: {key}")
    if template == "disclosure":
        narrative = _parse(
            RetrieveRequest(query=request["disclosure_query"], allowed_doc_ids=allowed)
        )
        if narrative.intent != Intent.TEXT_EVIDENCE:
            raise ValueError(f"draft disclosure does not route to text evidence: {key}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--originals", type=Path, action="append", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_intake(args.sources, args.draft, args.originals), indent=2))


if __name__ == "__main__":
    main()
