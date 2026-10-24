"""离线复核 Rubrik 完整原件、两案 XBRL 完整期间与曝光后继。"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import runpy
import socket
import sys
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-24-p5-r10-peer-admission-research"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.diligence.datasets import DatasetManifest  # noqa: E402

X = {"x": "http://www.xbrl.org/2003/instance"}
PERIOD = {"start": "2025-02-01", "end": "2026-01-31"}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(source):
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件缓存路径越界")
    raw = path.read_bytes()
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("原件字节或摘要漂移")
    return raw


def pdf_case(raw):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 127:
            raise ValueError("Rubrik 完整 PDF 页数变化")
        page = doc[83]
        text = " ".join(page.get_text().split())
        if (
            "CONSOLIDATED STATEMENTS OF OPERATIONS (in thousands, except per share amounts)"
            not in text
            or "Year Ended January 31, 2026 2025 2024" not in text
            or not text.endswith("2026 Form 10-K 84")
        ):
            raise ValueError("Rubrik 主表、年度列、量级或页码变化")
        cells = []
        for metric, label in (
            ("total_revenue", "Total revenue"),
            ("cost_of_revenue", "Total cost of revenue"),
            ("gross_profit", "Gross profit"),
        ):
            matches = re.findall(re.escape(label) + r" ([\d,]+) ([\d,]+) ([\d,]+)", text)
            if len(matches) != 1:
                raise ValueError("Rubrik 源行缺失或多义")
            words = [w for w in page.get_text("words") if w[4].strip() == matches[0][0]]
            if len(words) != 1:
                raise ValueError("Rubrik 当前年度数字位置不唯一")
            cells.append(
                {
                    "metric": metric,
                    "label": label,
                    "annual_columns": list(matches[0]),
                    "current_display_value": matches[0][0].replace(",", ""),
                    "scale": 1000,
                    "bbox": list(words[0][:4]),
                }
            )
        values = [Decimal(c["current_display_value"]) for c in cells]
        if values[0] - values[1] != values[2]:
            raise ValueError("Rubrik 毛利算式不成立")
        contexts = {n: " ".join(doc[n - 1].get_text().split()) for n in (68, 69, 89, 90, 91)}
        joined = " ".join(contexts.values())
        anchors = (
            "Subscription term-based licenses provide",
            "includes upfront revenue recognized",
            "cost of Rubrik-branded Appliances",
            "material rights",
            "accounting principles generally accepted in the United States",
        )
        if any(a not in joined for a in anchors):
            raise ValueError("Rubrik 收入确认/成本/GAAP 完整上下文变化")
        return {
            "ticker": "RBRK",
            "source_id": "rbrk-annual",
            "source_sha256": sha(raw),
            "pdf_page": 84,
            "printed_page": "84",
            "page_text_sha256": sha(text.encode()),
            "source_cells": cells,
            "context_page_text_sha256": {str(n): sha(t.encode()) for n, t in contexts.items()},
            "context_anchors": list(anchors),
            "assistant_recommendation": (
                "暂缓共同 SaaS 画像；期限许可证、客户重大权利及硬件混合影响需补证。"
            ),
            "profile_review_receipt": None,
            "rule_gold": None,
        }


def xbrl_case(source, raw, cells):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = [n for n in archive.namelist() if n.endswith("_htm.xml")]
        if len(entries) != 1 or archive.getinfo(entries[0]).file_size > 8_000_000:
            raise ValueError("XBRL 实例缺失、多义或超过读取界限")
        xml = archive.read(entries[0])
    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper() or b"\x00" in xml:
        raise ValueError("本批 XML 禁止 DTD、实体声明及非 UTF-8 字节")
    # 字节摘要已核验，并在解析前拒绝 DTD/实体及 UTF-16/32；不引入研究专用依赖。
    root = ET.fromstring(xml)  # noqa: S314
    contexts = {c.attrib["id"]: c for c in root.findall("x:context", X)}
    qualified = {}
    for key, context in contexts.items():
        entity = context.find("x:entity/x:identifier", X)
        if entity is None or str(int(entity.text or "0")) != source["entity_key"]:
            raise ValueError("实例主体与已排除保护源的候选不符")
        if (
            context.find("x:entity/x:segment", X) is None
            and context.find("x:scenario", X) is None
            and context.findtext("x:period/x:startDate", namespaces=X) == PERIOD["start"]
            and context.findtext("x:period/x:endDate", namespaces=X) == PERIOD["end"]
        ):
            qualified[key] = context
    if not qualified:
        raise ValueError("实例没有准确完整年度的合并上下文")
    evidence = []
    for concept, cell in zip(
        ("RevenueFromContractWithCustomerExcludingAssessedTax", "CostOfRevenue", "GrossProfit"),
        cells,
        strict=True,
    ):
        facts = [
            f
            for f in root
            if f.tag.startswith("{http://fasb.org/us-gaap/")
            and f.tag.split("}")[-1] == concept
            and f.attrib.get("contextRef") in qualified
        ]
        expected = Decimal(cell["current_display_value"]) * cell["scale"]
        if not facts or any(Decimal(f.text or "NaN") != expected for f in facts):
            raise ValueError("同一标准概念的合并年度事实冲突，或与 PDF 金额不一致")
        for fact in facts:
            unit = root.find(f"x:unit[@id='{fact.attrib.get('unitRef')}']", X)
            if unit is None or unit.findtext("x:measure", namespaces=X) != "iso4217:USD":
                raise ValueError("实例币种不是已披露的 USD")
        evidence.append(
            {
                "concept": concept,
                "usd_value": str(expected),
                "matching_occurrences": len(facts),
                "fact_ids": [f.attrib["id"] for f in facts],
                "context_ids": sorted({f.attrib["contextRef"] for f in facts}),
            }
        )
    return {
        "entity_key": source["entity_key"],
        "source_id": source["source_id"],
        "source_sha256": source["sha256"],
        "instance_entry": entries[0],
        "instance_sha256": sha(xml),
        "complete_period": PERIOD,
        "period_days": 365,
        "pdf_xbrl_matches": evidence,
        "same_source_confirmation": True,
        "independent_official_crosscheck": False,
        "business_peer_admitted": False,
    }


def build():
    previous = runpy.run_path(str(PRIOR / "verify.py"))["build"]()
    for name, raw in previous.items():
        if raw != (PRIOR / name).read_bytes():
            raise ValueError("前一阶段证据已变化")
    old_cases = json.loads(previous["cases.json"])
    sources = json.loads((BASE / "sources.json").read_bytes())
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if protected.intersection(s["entity_key"] for s in sources):
        raise ValueError("保护主体禁止读取")
    raw = {s["source_id"]: read(s) for s in sources}
    old_sources = json.loads((PRIOR / "sources.json").read_bytes())
    s_index = next(s for s in old_sources if s["source_id"] == "s-ir")
    metadata = {"rbrk": raw["rbrk-index"], "s": read(s_index)}
    for source in sources:
        if source["kind"] == "metadata":
            continue
        key = source["source_id"].split("-")[0]
        if source["url"].encode() not in metadata[key] or b"03/19/2026" not in metadata[key]:
            raise ValueError("发行人原件链接或截止日前申报日期未绑定")
    rubrik = pdf_case(raw["rbrk-annual"])
    native = json.loads((BASE / "native-probe.json").read_bytes())
    current_bindings = runpy.run_path(str(BASE / "probe_native.py"))["bindings"]()
    if (
        native["source_sha256"] != rubrik["source_sha256"]
        or native["implementation_sha256"] != current_bindings
    ):
        raise ValueError("原流程探针的来源或代码绑定变化，须补跑探针")
    diagnosis = json.loads((BASE / "period-diagnosis.json").read_bytes())
    if (
        diagnosis["source_sha256"] != rubrik["source_sha256"]
        or diagnosis["implementation_sha256"] != current_bindings
        or diagnosis["diagnostic_script_sha256"] != sha((BASE / "diagnose_period.py").read_bytes())
        or diagnosis["production_input"]
    ):
        raise ValueError("单页诊断来源/代码变化或错误用于生产")
    sentinel = next(c for c in old_cases if c["ticker"] == "S")
    xbrl = []
    for key, cells in (("rbrk", rubrik["source_cells"]), ("s", sentinel["source_cells"])):
        source = next(s for s in sources if s["source_id"] == key + "-xbrl")
        xbrl.append(xbrl_case(source, raw[source["source_id"]], cells))
    dataset = json.loads(previous["dataset-with-research.json"])
    for source in sources:
        if source["kind"] == "metadata":
            continue
        dataset["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, source["url"] + "#sha256=" + source["sha256"])),
                "file_sha256": source["sha256"],
                "family": source["family"],
                "split": "dev",
                "roles": ["peer", "annotation"] if source["kind"] == "annual" else ["annotation"],
                "content_exposed": True,
                "public_source_url": source["url"],
                "license_basis": "发行人公开申报，原件及同源 XBRL 附件仅本地开发核对。",
                "dependency_keys": [
                    source["family"],
                    f"entity:{source['entity_key']}:development-consumed",
                ],
            }
        )
    manifest = DatasetManifest.model_validate(dataset)
    families = {d.family for d in manifest.documents}
    web = json.loads((PRIOR / "web-exposure.json").read_bytes())
    remaining = [w for w in web if w["family"] not in families]
    summary = {
        "new_full_annual_files": 1,
        "new_xbrl_packages": len(xbrl),
        "new_pdf_source_cells": len(rubrik["source_cells"]),
        "new_gaap_equations": 1,
        "exact_complete_periods_verified": len(xbrl),
        "pdf_xbrl_numeric_matches": sum(len(x["pdf_xbrl_matches"]) for x in xbrl),
        "same_source_confirmation_only": True,
        "consumed_files_with_original_hash": len(manifest.documents),
        "report_families_with_original_hash": len(families),
        "remaining_web_only_exposed_families": len(remaining),
        "total_exposed_families": len(families | {w["family"] for w in web}),
        "business_peers_admitted": 0,
        "new_gold": 0,
        "cumulative_development_gold": json.loads(previous["summary.json"])[
            "cumulative_development_gold"
        ],
        "database_writes": 0,
        "model_send_attempts": 0,
        "protected_overlap": 0,
        "financial_policy_changed": False,
        "native_probe_tables": native["tables"],
        "native_probe_warning_count": len(native["parser_warnings"]),
        "native_probe_exact_annual_candidates": native["three_metrics_exact_annual_candidates"],
        "diagnostic_year_precision_candidates": sum(
            c["period_precision"] == "year" for c in diagnosis["candidates"]
        ),
    }
    bindings = {
        "pymupdf_version": pymupdf.VersionBind,
        "inputs": {
            p.name: sha(p.read_bytes())
            for p in (BASE / "sources.json", BASE / "acquisition.json", BASE / "verify.py")
        },
        "prior_bindings_sha256": sha(previous["bindings.json"]),
        "native_probe_sha256": sha((BASE / "native-probe.json").read_bytes()),
        "period_diagnosis_sha256": sha((BASE / "period-diagnosis.json").read_bytes()),
    }
    return {
        name: encoded(value)
        for name, value in {
            "rubrik-source.json": rubrik,
            "xbrl-confirmation.json": xbrl,
            "dataset-with-completion.json": manifest.model_dump(mode="json"),
            "remaining-web-exposure.json": remaining,
            "summary.json": summary,
            "bindings.json": bindings,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本批重放禁止网络")):
        result = build()
    for name, raw in result.items():
        if args.write:
            (BASE / name).write_bytes(raw)
        elif (BASE / name).read_bytes() != raw:
            raise ValueError(f"R10 来源后继证据变化：{name}")
    sys.stdout.write(result["summary.json"].decode())


if __name__ == "__main__":
    main()
