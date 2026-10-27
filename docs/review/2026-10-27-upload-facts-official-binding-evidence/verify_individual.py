"""逐条确认持久化结果等于上阶段固定原件／申报版本的离线比较，不仅核对总数。"""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-27-upload-facts-second-source-evidence/comparisons.json"


def key(ticker, row, *, candidate):
    return (
        ticker, row["metric_code"], str(row["period_end"]), str(row["period_start"]),
        row["scope"], row["unit"], row["scale"], row["currency"], Decimal(row["value"]),
        row["source_table_ordinal"] if candidate else row["ordinal"],
        tuple(row["source_cell"]) if candidate else (row["source_row"], row["source_col"]),
    )


def main():
    prior = json.loads(PRIOR.read_bytes())
    current_path = BASE / "reader-results.json"
    current = json.loads(current_path.read_bytes())
    expected = {key(row["ticker"], row["candidate"], candidate=True): row["validation"]["agreement"] for row in prior}
    actual = {key(document["ticker"], row, candidate=False): row["xbrl_agreement"] for document in current["documents"] for row in document["facts"]}
    assert len(actual) == len(expected) == 191
    assert actual == expected, "逐格身份、期间、金额或实际校验状态与固定版本比较不同"
    result = {
        "product_app_sha256": json.loads((BASE / "application-summary.json").read_bytes())["producer_app_sha256"],
        "facts_compared": len(actual), "matching_per_fact_validation_status": len(actual), "differences": 0,
        "prior_comparisons_sha256": hashlib.sha256(PRIOR.read_bytes()).hexdigest(),
        "current_reader_sha256": hashlib.sha256(current_path.read_bytes()).hexdigest(),
        "scope": "same_registered_development_sources_not_new_Gold_or_independent_events",
    }
    output = BASE / "individual-validation-replay.json"
    if output.exists():
        assert json.loads(output.read_bytes()) == result, "拒绝覆盖不同候选的逐条证据"
    else:
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("逐条持久化状态与冻结比较191/191一致，差异0")


if __name__ == "__main__":
    main()
