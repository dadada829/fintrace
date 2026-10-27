"""本批第六个实际问答：验证 Rubrik 毛利率；会写问答记录，不是只读探针。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from scripts.upload_processing_acceptance import EVIDENCE, PRIVATE, load, registered, save


def main():
    destination = EVIDENCE / "rbrk-calculation-answer.json"
    if destination.exists():
        raise ValueError("该问答已有回执，不自动重复实际请求")
    resources = registered()
    engine = create_engine(make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"))
    with engine.connect() as connection:
        used = connection.execute(text("SELECT count(*) FROM product_questions")).scalar_one()
    engine.dispose()
    if used != 5:
        raise ValueError("只在已完成四个API问答和一个浏览器问答后消费第六次额度")
    document = load(EVIDENCE / "rbrk-processing.json")
    token = load(PRIVATE / "tokens.json")["owner"]
    with httpx.Client(
        base_url="http://127.0.0.1:8769", headers={"Authorization": "Bearer " + token}, timeout=200
    ) as client:
        response = client.post(
            "/api/v1/answers",
            json={
                "query": "2026年毛利率是多少",
                "allowed_doc_ids": [document["doc_id"]],
                "metric_code": "gross_margin",
                "scope": "consolidated",
                "period_start": "2025-02-01",
                "period_end": "2026-01-31",
                "period_type": "duration",
                "currency": "USD",
            },
        )
        response.raise_for_status()
        result = response.json()["data"]
        save(destination, result)
        if result["sufficiency"] != "sufficient" or not result["evidence"]["answer_slots"]:
            raise ValueError("确定性计算未取得充分证据")
        if not any(
            i["calc_formula"] == "gross_profit / total_revenue" for i in result["evidence"]["items"]
        ):
            raise ValueError("没有交付正确的确定性算式")
    print("真实毛利率计算与输入事实引用已返回")


if __name__ == "__main__":
    main()
