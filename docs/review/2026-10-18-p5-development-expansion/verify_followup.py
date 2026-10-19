"""只读验证补充材料并导出现金复核算式；不访问数据库/模型，不批准 gold。"""

# 独立证据脚本先登记仓库导入路径，再导入业务契约。
# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.datasets import DatasetManifest
from app.ingest.normalize import parse_number

BASE = Path(__file__).parent
OUT = BASE / "followup-v1"
CASH_REVIEW_NOTE = "仅检查实际披露的源格；未将未披露 FX/其他行填零。完整性与口径仍需独立复核。"

# 固定到已实际读取的现金流量表源行；不是按等式结果挑选或补值。
ROWS = {
    "aapl-2025": {"table": 26, "opening": 3, "cfo": 18, "cfi": 27, "cff": 37, "closing": 40},
    "msft-2025": {
        "table": 26,
        "opening": 57,
        "cfo": 25,
        "cfi": 50,
        "cff": 38,
        "fx": 53,
        "closing": 60,
    },
    "amzn-2025": {
        "table": 34,
        "opening": 3,
        "cfo": 19,
        "cfi": 26,
        "cff": 35,
        "fx": 36,
        "closing": 38,
    },
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_saved():
    proof = json.loads((OUT / "verification.json").read_bytes())
    for name, expected in proof["files"].items():
        if sha((OUT / name).read_bytes()) != expected:
            raise ValueError(f"补充证据改变: {name}")
    dataset = DatasetManifest.model_validate_json(
        (OUT / "dataset-with-supplement.json").read_bytes()
    )
    if len(dataset.documents) != 10 or any(d.split != "dev" for d in dataset.documents):
        raise ValueError("已消费材料不得充作未见材料")
    peers = json.loads((OUT / "peer-source-screening.json").read_bytes())
    for record in peers["records"]:
        if sha((ROOT / record["local_path"]).read_bytes()) != record["source_sha256"]:
            raise ValueError("下载年报与登记摘要不一致")
        if record.get("row_excerpt"):
            if sha(record["row_excerpt"].encode()) != record["row_sha256"]:
                raise ValueError("同业源行变化")
            if Decimal(record["target_revenue_usd"]) / Decimal(
                record["candidate_revenue_usd"]
            ) != Decimal(record["target_to_candidate_revenue_ratio"]):
                raise ValueError("规模筛查比值变化")
        if record["business_admitted"] or record["qualified_runtime_snapshot"]:
            raise ValueError("来源筛查不能冒充业务准入")
    narratives = json.loads((OUT / "r12-full-evidence.json").read_bytes())
    for n in narratives:
        if sha(n["full_block_text"].encode()) != n["block_sha256"]:
            raise ValueError("完整披露变化")
        if n["full_block_text"][n["start"] : n["end"]] != n["quote"]:
            raise ValueError("原候选短引文与完整披露不一致")
        if n["reviewed_triggered"] is not None or n["review_reason"] is not None:
            raise ValueError("本包尚未收到有效独立复核")
    return narratives


def cash_cases():
    output = []
    documents = json.loads((OUT / "cash-source-rows.json").read_bytes())
    for document in documents:
        source = document["source_id"]
        definition = ROWS[source]
        snapshot_file = (
            ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json"
            if source == "aapl-2025"
            else BASE / "offline" / source / "snapshot.json"
        )
        snapshot = json.loads(snapshot_file.read_bytes())
        periods = [
            p for p in snapshot["snapshot"]["analysis"]["periods"] if p["kind"] == "duration"
        ]
        for year in (2023, 2024, 2025):
            period = next(p for p in periods if p["end"].startswith(str(year)))
            values = {}
            for role, index in definition.items():
                if role == "table":
                    continue
                row = next(
                    r
                    for r in document["rows"]
                    if r["cells"][0]["ordinal"] == definition["table"]
                    and r["cells"][0]["row_idx"] == index
                )
                cells = [
                    c
                    for c in row["cells"]
                    if c["value_num"] is not None
                    and any(str(year) in h for h in c["header_path"] or [])
                ]
                if len(cells) != 1:
                    raise ValueError("源行年度数值不唯一")
                cell = cells[0]
                if sha((cell["raw_text"] or "").encode()) != cell["raw_sha256"]:
                    raise ValueError("现金源格原文变化")
                # 沿用已验证的数值解析规则，包括 MSFT 原格未闭合括号；保留全部原始字符。
                if parse_number(cell["raw_text"]) != Decimal(cell["value_num"]):
                    raise ValueError("源格数字与保存数值不一致")
                values[role] = {"value": cell["value_num"], "label": row["label"], "cell": cell}
            scales = {v["cell"]["scale"] for v in values.values()}
            currencies = {v["cell"]["currency"] for v in values.values()}
            if len(scales) != 1 or None in scales or len(currencies) != 1 or None in currencies:
                raise ValueError("同一算式单位/币种不一致")
            total = sum(
                (Decimal(v["value"]) for k, v in values.items() if k != "closing"), Decimal(0)
            )
            residual = Decimal(values["closing"]["value"]) - total
            output.append(
                {
                    "case_id": f"dev:{source}:R05:duration:{period['end']}",
                    "source_id": source,
                    "period": period,
                    "source_sha256": document["file_sha256"],
                    "source_url": document["source_url"],
                    "unit_scale": next(iter(scales)),
                    "currency": next(iter(currencies)),
                    "values": values,
                    "sum_of_opening_and_changes": str(total),
                    "closing_minus_sum": str(residual),
                    "arithmetic_balances": residual == 0,
                    "annotation_proposal": (
                        "negative_if_cash_scope_and_component_completeness_are_verified"
                    ),
                    "cash_scope_and_completeness_review": None,
                    "snapshot_input_admission": "not_completed",
                    "is_gold": False,
                    "note": CASH_REVIEW_NOTE,
                }
            )
    return output


def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线核验禁止 TCP")):
        narratives = verify_saved()
        cases = cash_cases()
        packet = ROOT / "docs/evaluation/p5/development-expansion-v3"
        original_cases = {
            json.loads(line)["case_id"]
            for line in (packet / "candidates.jsonl").read_bytes().splitlines()
        }
        if len({c["case_id"] for c in cases}) != 9 or any(
            c["case_id"] not in original_cases for c in cases
        ):
            raise ValueError("现金补充必须对应九个既有案例，不重复增加分母")
        write_new(OUT / "cash-reconciliations.json", json_bytes(cases))
    result = {
        "verified_new_local_source_files": 4,
        "verified_dataset_documents": 10,
        "verified_full_disclosures": len(narratives),
        "cash_cases": len(cases),
        "arithmetically_balanced_cash_cases": sum(c["arithmetic_balances"] for c in cases),
        "reviewed_gold": 0,
        "admitted_business_peers": 0,
        "model_send_attempts": 0,
        "cash_reconciliations_sha256": sha((OUT / "cash-reconciliations.json").read_bytes()),
    }
    write_new(OUT / "readback-verification.json", json_bytes(result))
    sys.stdout.write(json.dumps(result) + "\n")


if __name__ == "__main__":
    main()
