"""只读复核本批原件、向量、事实源格、引用、确定性算式及共同费用。"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.facts.production import producer_digest
from scripts.upload_processing_acceptance import EVIDENCE, cases, load, registered, save


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def preserve_or_record(path, value):
    if path.exists():
        existing = load(path)
        existing["roles"] = sorted(existing["roles"], key=lambda row: (row["role"], row["model"]))
        current = {
            **value,
            "roles": sorted(value["roles"], key=lambda row: (row["role"], row["model"])),
        }
        require(existing == current, "只读复核与冻结结果不同，拒绝覆盖旧证据")
    else:
        save(path, value)


def main():
    resources = registered()
    plan = load(EVIDENCE / "acceptance-plan.json")
    consumer = load(EVIDENCE / "followup-plan.json")
    require(consumer["consumer_app_sha256"] == producer_digest(), "最终问答消费者源字节发生变化")
    ui = load(EVIDENCE / "display-replay/final/result.json")
    require(
        ui["passed"]
        and ui["new_question_requests"] == 0
        and all(n == 390 for n in ui["metrics"].values()),
        "最终移动界面检查不符",
    )
    require(
        ui["html_sha256"]
        == hashlib.sha256((ROOT / "backend/app/api/static/upload.html").read_bytes()).hexdigest(),
        "界面源字节变化",
    )
    engine = create_engine(
        make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"), hide_parameters=True
    )
    checks = []
    quote_count = numeric_count = 0
    with engine.connect() as conn:
        require(
            conn.execute(text("SELECT current_setting('transaction_read_only')")).scalar_one()
            == "on",
            "不是只读角色",
        )
        source_cases = cases()
        documents = conn.execute(text("SELECT doc_id,file_hash FROM documents")).all()
        require(len(documents) == len(source_cases) == 3, "文档数量不符")
        require(
            {r.file_hash for r in documents} == {c["source_sha256"] for c in source_cases},
            "文档原件不符",
        )
        missing = conn.execute(
            text(
                "SELECT count(*) FROM chunks c LEFT JOIN chunk_embeddings e ON c.c"
                "hunk_id=e.chunk_id WHERE e.chunk_id IS NULL OR e.model<>'BAAI/bge"
                "-m3'"
            )
        ).scalar_one()
        require(missing == 0, "缺失或混合模型向量")
        jobs = conn.execute(text("SELECT status,producer_sha256 FROM fact_production_jobs")).all()
        require(
            len(jobs) == 3
            and all(
                r.status == "succeeded" and r.producer_sha256 == plan["product_sha256"]
                for r in jobs
            ),
            "事实处理候选不一致",
        )
        require(
            conn.execute(
                text(
                    "SELECT count(*) FROM index_jobs WHERE status<>'succeeded' OR processed<>total"
                )
            ).scalar_one()
            == 0,
            "索引未完成",
        )
        hashes = {str(r.doc_id): r.file_hash for r in documents}
        for path in sorted(EVIDENCE.glob("*-answer.json")):
            answer = load(path)
            bundle = answer["evidence"]
            requested = set(bundle["constraints"]["allowed_doc_ids"])
            items = {i["evidence_id"]: i for i in bundle["items"]}
            for citation in answer["citations"]:
                require(citation["doc_id"] in requested, "引用超出本次请求文档范围")
                require(citation["document_hash"] == hashes[citation["doc_id"]], "引用文档摘要不符")
                require(
                    hashlib.sha256(citation["quote_normalized"].encode()).hexdigest()
                    == citation["quote_hash"],
                    "引用原文摘要不符",
                )
                require(bool(citation["locators"]), "引用没有定位")
                quote_count += 1
            for slot in bundle["answer_slots"]:
                item = items[slot["evidence_id"]]
                ids = [item["fact_id"]] if item["fact_id"] else item["input_fact_ids"]
                rows = []
                for fact_id in ids:
                    row = conn.execute(
                        text(
                            "SELECT f.*, c.value_num AS cell_value, t.doc_id FROM facts f JOIN"
                            " table_cells c ON f.source_cell_id=c.cell_id JOIN tables t ON c.t"
                            "able_id=t.table_id WHERE f.fact_id=:id"
                        ),
                        {"id": fact_id},
                    ).one()
                    require(row.value_num == row.cell_value, "事实值与真实源格不符")
                    require(str(row.doc_id) in hashes, "事实来源越界")
                    rows.append(row)
                if item["fact_id"]:
                    row = rows[0]
                    require(
                        Decimal(slot["value"]) == row.value_num
                        and slot["scale"] == row.scale
                        and slot["unit"] == row.unit
                        and slot["currency"] == row.currency,
                        "数值/倍率/单位/币种不符",
                    )
                    require(
                        item["scope"] == row.scope
                        and item["period_start"] == str(row.period_start)
                        and item["period_end"] == str(row.period_end),
                        "范围或期间不符",
                    )
                    require(item["xbrl_agreement"] == row.xbrl_agreement, "核验状态不符")
                else:
                    require(
                        item["calc_formula"] == "gross_profit / total_revenue", "不是本批确定性算式"
                    )
                    values = {r.metric_code: r.value_num * r.scale for r in rows}
                    expected = values["gross_profit"] / values["total_revenue"]
                    require(Decimal(slot["value"]) == expected, "Decimal算式不符")
                numeric_count += 1
            checks.append(
                {
                    "answer": path.name,
                    "sufficiency": bundle["sufficiency"],
                    "slots": len(bundle["answer_slots"]),
                    "citations": len(answer["citations"]),
                }
            )
        reserved = Decimal(0)
        known = Decimal(0)
        unknown = 0
        for name in ("index_batches", "product_model_calls"):
            for row in conn.execute(text("SELECT reserved,actual,state FROM " + name)):  # noqa: S608 -- 固定两个账本
                reserved += max(
                    row.reserved, row.actual if row.actual is not None else row.reserved
                )
                known += row.actual or Decimal(0)
                unknown += row.actual is None
        question_count = conn.execute(text("SELECT count(*) FROM product_questions")).scalar_one()
        require(reserved <= Decimal(5) and question_count == 8, "超出共同预算或追加问答次数不符")
        roles = [
            dict(row._mapping)
            for row in conn.execute(
                text(
                    "SELECT role,model,state,count(*) AS requests FROM product_model_c"
                    "alls GROUP BY role,model,state"
                )
            )
        ]
        require(
            all(
                any(r["role"] == role and r["state"] == "provider_succeeded" for r in roles)
                for role in ["embedding", "rerank", "llm"]
            ),
            "有模型角色未获得真实成功响应",
        )
    engine.dispose()
    preserve_or_record(
        EVIDENCE / "verification.json",
        {
            "product_sha256": producer_digest(),
            "documents": 3,
            "answers": checks,
            "numeric_slots_checked": numeric_count,
            "citations_checked": quote_count,
            "question_requests": question_count,
            "reserved_or_known_cny": str(reserved),
            "metered_peak_upper_bound_cny": str(known),
            "unknown_usage_batches": unknown,
            "roles": roles,
            "all_checks_passed": True,
        },
    )
    print(
        json.dumps(
            {
                "numeric_slots": numeric_count,
                "citations": quote_count,
                "questions": question_count,
                "reserved_cny": str(reserved),
                "known_peak_upper_cny": str(known),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
