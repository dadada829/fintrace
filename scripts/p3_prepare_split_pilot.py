"""Task 4 只读当前来源元数据并冻结公开输入；不打开报告正文或私有 Gold。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import content_sha256, read_json
from scripts.p3_split_contract import RosterDocument, SplitRoster
from scripts.p3_split_gold import write_new


def prepare(source: Path, output: Path) -> SplitRoster:
    raw = source.read_bytes()
    draft = read_json(raw)
    if not isinstance(draft, dict) or draft.get("schema_version") != "p3-source-roster-draft-v1":
        raise ValueError("不是已登记的来源元数据草案")
    documents = []
    for row in [*draft["known_documents"], *draft["new_candidates"]]:
        if not isinstance(row, dict):
            raise ValueError("来源元数据行不合法")
        documents.append(
            RosterDocument.model_validate(
                {
                    "document_id": row.get("document_id", row.get("candidate_id")),
                    "entity_key": row["entity_key"],
                    "market": row["market"],
                    "language": row["language"],
                    "report_year": row["report_year"],
                    "family_id": row["family_id"],
                    "source_kind": row.get(
                        "source_kind", "html_filing" if row["market"] == "SEC" else "native_pdf"
                    ),
                    "source_sha256": row["source_sha256"],
                    "exposure": row["exposure"],
                    "requested_split": row["proposed_split"],
                    # owner_certified_unseen/许可说明不是完整资格与私有隔离收据，绝不自动升格。
                    "qualification": None,
                }
            )
        )
    roster = SplitRoster(
        schema_version="p3-split-roster-v1",
        upstream_roster_sha256=content_sha256(raw),
        documents=documents,
        document_links=[],
        query_family_links=[],
    )
    write_new(output, roster.model_dump(mode="json"))
    return roster


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.roster, args.output)
    print(
        json.dumps(
            {
                "status": "metadata_only_pilot_input_prepared",
                "documents": len(result.documents),
                "roster_sha256": result.fingerprint,
                "formal_acceptance": False,
            }
        )
    )
