"""Read-only replay of the settled Flyco writer response with the publishing validator."""

import argparse
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path

from p7_report_publication_check import ROOT, evidence_digest, reviewed_fixture, save
from sqlalchemy import create_engine, text

RUN_ID = "757e9589-a425-4956-8b29-121f8127ffd1"
BASELINE_RUN = "590c75f9-4c8b-472c-b260-011ff0f230e0"
SECTION = "executive_summary"


def load_case(fixture):
    from app.diligence.analysis import DiligenceAnalysis
    from app.diligence.inputs import DiligenceInputs
    from app.diligence.report_writing import build_writing_prompt
    from app.runs.canonical import canonical_json

    _, connection, _, _ = reviewed_fixture(fixture)
    engine = create_engine(connection.set(drivername="postgresql+psycopg"))
    try:
        with engine.connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            params = {"run_id": RUN_ID}
            run = (
                conn.execute(
                    text(
                        "SELECT status, execution_config FROM runs WHERE run_id=:run_id"
                    ),
                    params,
                )
                .mappings()
                .one()
            )
            assert run["status"] == "failed"
            assert (
                conn.scalar(
                    text(
                        "SELECT count(*) FROM diligence_publications WHERE run_id=:run_id"
                    ),
                    params,
                )
                == 0
            )
            stage = (
                conn.execute(
                    text(
                        "SELECT receipt, error FROM run_steps WHERE run_id=:run_id AND status='failed'"
                    ),
                    params,
                )
                .mappings()
                .one()
            )
            assert stage["error"] == "正文方向无法对应到已登记的指标"
            (call,) = stage["receipt"]["metered_retrieval"]["calls"].values()
            (attempt,) = call["attempts"]
            assert attempt["state"] == "settled"
            completion = attempt["response"]["payload"]
            assert completion["model"] == "deepseek-flash"
            (choice,) = completion["choices"]
            assert choice["finish_reason"] == "stop"
            raw = choice["message"]["content"]
            report = DiligenceAnalysis.model_validate(
                conn.scalar(
                    text("""
                SELECT payload->'report' FROM diligence_artifacts WHERE run_id=:run_id AND business_key='rank/0'
            """),
                    params,
                )
            )
            config = run["execution_config"]
            inputs = DiligenceInputs.model_validate(
                conn.scalar(
                    text("SELECT payload FROM diligence_inputs WHERE sha256=:sha"),
                    {"sha": config["diligence_input_sha256"]},
                )
            )
            assert inputs.sha256 == config["diligence_input_sha256"]
            settled = conn.execute(
                text("""
                SELECT receipt FROM run_steps WHERE run_id=:run_id AND receipt ? 'metered_retrieval'
            """),
                {"run_id": BASELINE_RUN},
            ).scalar_one()
            (baseline_call,) = settled["metered_retrieval"]["calls"].values()
            (baseline_attempt,) = baseline_call["attempts"]
            baseline = baseline_attempt["response"]["payload"]["choices"][0]["message"][
                "content"
            ]
    finally:
        engine.dispose()

    system, user = build_writing_prompt(report, inputs, legacy_evidence=True)
    writer = config["p7_report_writer"]
    body = {
        "model": writer["profile"]["model"],
        "max_tokens": writer["max_output_tokens"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0,
        "stream": False,
    }
    assert (
        hashlib.sha256(canonical_json(body).encode()).hexdigest()
        == call["request_hash"]
    )
    return raw, baseline, report, inputs, json.loads(user), evidence_digest(body)


def original_cash_paragraph(raw):
    from app.diligence.report_writing import _strip_fences

    draft = json.loads(_strip_fences(raw))
    section = next(
        section for section in draft["sections"] if section["key"] == SECTION
    )
    (paragraph,) = (
        item
        for item in section["paragraphs"]
        if {"c001", "c005"} <= set(item["claim_refs"])
    )
    (clause,) = (
        part
        for part in re.split(r"(?<=[。；！？])", paragraph["text"])
        if "经营活动现金流量净额" in part and "明显下降" in part
    )
    return paragraph, clause


def comparison_draft(raw, baseline, *, replacement=None, missing_prior=False):
    from app.diligence.report_writing import _strip_fences

    paragraph, clause = original_cash_paragraph(raw)
    if replacement is not None:
        paragraph["text"] = paragraph["text"].replace(clause, replacement, 1)
    if missing_prior:
        paragraph["claim_refs"].remove("c001")
    control = json.loads(_strip_fences(baseline))
    section = next(
        section for section in control["sections"] if section["key"] == SECTION
    )
    section["paragraphs"].append(paragraph)
    return json.dumps(control, ensure_ascii=False)


def main():
    from app.diligence.report_writing import _ref_maps, _resolve_sections, _strip_fences

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reviewed", type=Path, default=ROOT / "tmp/fintrace-v1-reviewed-flyco-2024-02"
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="Find failing paragraphs using a passing six-section control",
    )
    parser.add_argument(
        "--out", type=Path, help="Write a new receipt without copying the raw response"
    )
    args = parser.parse_args()
    raw, baseline, report, inputs, pack, prompt_sha = load_case(args.reviewed)
    _, cash_clause = original_cash_paragraph(raw)
    receipt = {
        "run_id": RUN_ID,
        "response_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "evidence_sha256": prompt_sha,
        "subject": pack["subject"],
        "scope": pack["scope"],
        "periods": pack["periods"],
        "tested_clause": cash_clause,
    }
    refs = _ref_maps(report, inputs)["claims"]
    facts = inputs.facts()
    receipt["cash_evidence"] = [
        {
            "ref": refs[claim.claim_id],
            "metric_code": fact.metric_code,
            "value": str(claim.value),
            "unit": claim.unit,
            "currency": claim.currency,
            "period": claim.period.model_dump(mode="json"),
            "document_id": str(fact.source.doc_id),
            "pdf_sha256": fact.source.file_sha256,
            "page": fact.source.page,
            "table_ordinal": fact.source.table_ordinal,
            "row": fact.source.row,
            "column": fact.source.col,
        }
        for claim in report.claims
        if refs[claim.claim_id] in {"c001", "c005"}
        and (fact := facts.get(claim.source_id)) is not None
    ]
    assert len(receipt["cash_evidence"]) == 2
    if args.diagnose:
        control = json.loads(_strip_fences(baseline))
        original = json.loads(_strip_fences(raw))
        for index, section in enumerate(original["sections"]):
            for para_no, para in enumerate(section["paragraphs"], start=1):
                candidate = deepcopy(control)
                candidate["sections"][index]["paragraphs"].append(para)
                try:
                    _resolve_sections(
                        json.dumps(candidate, ensure_ascii=False),
                        report=report,
                        inputs=inputs,
                    )
                except ValueError as exc:
                    print(section["key"], para_no, str(exc))
        return

    sections, _ = _resolve_sections(
        comparison_draft(raw, baseline), report=report, inputs=inputs
    )
    assert len(sections) == 6
    receipt["original_paragraph_passed"] = True
    rejections = {}
    for label, draft, error in (
        ("unchanged_real_draft", raw, "正文引用了不存在的事项引用"),
        (
            "reversed_direction",
            comparison_draft(
                raw, baseline, replacement=cash_clause.replace("明显下降", "明显增长")
            ),
            "正文方向与已登记数值相反",
        ),
        (
            "ambiguous_indicator",
            comparison_draft(
                raw,
                baseline,
                replacement=cash_clause.replace("经营活动现金流量净额", "该项金额"),
            ),
            "正文方向无法对应到已登记的指标",
        ),
        (
            "missing_comparative_reference",
            comparison_draft(
                raw,
                baseline,
                replacement="本期经营活动现金流量净额较上期明显下降。",
                missing_prior=True,
            ),
            "正文方向无法对应到已登记的指标",
        ),
    ):
        try:
            _resolve_sections(draft, report=report, inputs=inputs)
        except ValueError as exc:
            assert str(exc) == error
            rejections[label] = str(exc)
        else:
            raise AssertionError(f"Expected rejection: {error}")
    receipt["rejections"] = rejections
    if args.out:
        save(args.out, receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
