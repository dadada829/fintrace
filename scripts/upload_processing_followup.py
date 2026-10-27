"""追加两次授权的登记、冻结证据回放和实际 DeepSeek 证据选择。"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.api.routers.upload_product import render_answer
from app.api.schemas.retrieve import EvidenceBundleModel
from app.facts.production import producer_digest
from scripts.upload_processing_acceptance import EVIDENCE, PRIVATE, load, registered, save


def prepare():
    save(
        EVIDENCE / "followup-plan.json",
        {
            "date": "2026-10-28",
            "authorization": "用户批准追加2次；共同硬上限仍为人民币5元；自动重试0次",
            "max_question_requests": 8,
            "new_requests": 2,
            "fact_producer_sha256": load(EVIDENCE / "acceptance-plan.json")["product_sha256"],
            "consumer_app_sha256": producer_digest(),
            "upload_html_sha256": hashlib.sha256(
                (ROOT / "backend/app/api/static/upload.html").read_bytes()
            ).hexdigest(),
            "reuse": (
                "三份原件、9572个向量、206条持久事实及旧核验状态保持原处理身份；"
                "只补验证问答展示与引用选择，不升级旧事实"
            ),
        },
    )


def replay():
    outputs = []
    for source in sorted((EVIDENCE / "first-six-questions").glob("*-answer.json")):
        old = load(source)
        bundle = EvidenceBundleModel.model_validate(old["evidence"])
        result = render_answer(bundle, [i.evidence_id for i in bundle.items[:3]])
        if (
            bundle.sufficiency == "sufficient"
            and bundle.answer_slots
            and result["answer"] != old["answer"]
        ):
            raise ValueError("已合格数字或计算被展示修复改变")
        name = "replay-" + source.name
        save(EVIDENCE / name, result)
        outputs.append(
            {
                "input": "first-six-questions/" + source.name,
                "output": name,
                "mode": "frozen_evidence_replay",
                "sufficiency": result["sufficiency"],
            }
        )
    save(
        EVIDENCE / "followup-replay.json",
        {"consumer_app_sha256": producer_digest(), "cases": outputs},
    )
    print("冻结证据回放完成，既有数值与核验状态未升级")


def actual_text():
    plan = load(EVIDENCE / "followup-plan.json")
    if producer_digest() != plan["consumer_app_sha256"]:
        raise ValueError("追加问答候选源字节变化")
    resources = registered()
    engine = create_engine(make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"))
    with engine.connect() as conn:
        used = conn.execute(text("SELECT count(*) FROM product_questions")).scalar_one()
    engine.dispose()
    if used != 7:
        raise ValueError("仅在完成第七次浏览器问答后消费第八次额度")
    doc = load(EVIDENCE / "rbrk-processing.json")
    token = load(PRIVATE / "tokens.json")["owner"]
    with httpx.Client(
        base_url="http://127.0.0.1:8769", headers={"Authorization": "Bearer " + token}, timeout=240
    ) as client:
        response = client.post(
            "/api/v1/answers",
            json={
                "query": "What does Rubrik do to protect enterprise data?",
                "allowed_doc_ids": [doc["doc_id"]],
            },
        )
        response.raise_for_status()
        result = response.json()["data"]
        save(EVIDENCE / "rbrk-text-answer.json", result)
        if (
            result["sufficiency"] != "insufficient"
            or "仅供核对" not in result["answer"]
            or not result["citations"]
        ):
            raise ValueError("未保留未校准检索的不足状态或没有原文")
        if any("模型证据选择不可用" in w for w in result["warnings"]):
            raise ValueError("DeepSeek证据选择未成功，不能以回退代替实际验收")
    print("第八次问答完成：DeepSeek只选择原文，充分性仍为insufficient")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "replay", "text"])
    args = parser.parse_args()
    {"prepare": prepare, "replay": replay, "text": actual_text}[args.action]()


if __name__ == "__main__":
    main()
