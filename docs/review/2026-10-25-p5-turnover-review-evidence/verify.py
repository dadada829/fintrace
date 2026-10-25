"""独立解读 iXBRL 金额和上下文，并检查候选及原文块没有冒充复核/准入。"""

from __future__ import annotations

import html
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import (
    BASE,
    calculation,
    encoded,
    freeze,
    historical,
    load_raw,
    sha,
    walk_cells,
    write_new,
)

from app.ingest.layout import html_blocks


def attributes(text):
    return {k.casefold(): html.unescape(v) for k, v in re.findall(r'([\w:]+)="([^"]*)"', text)}


def inline(raw, issuer):
    text = raw.decode("utf-8")
    contexts = {}
    for header, body in re.findall(
        r"<xbrli:context\b([^>]*)>(.*?)</xbrli:context>", text, re.I | re.S
    ):
        entity = re.search(r"<xbrli:identifier\b[^>]*>(.*?)</xbrli:identifier>", body, re.I | re.S)
        if (
            not entity
            or entity[1].strip().lstrip("0") != issuer
            or re.search(r"xbrldi:(explicitmember|typedmember)", body, re.I)
        ):
            continue
        dates = {}
        for tag in ("instant", "startdate", "enddate"):
            found = re.search(rf"<xbrli:{tag}>\s*(\d{{4}}-\d\d-\d\d)\s*</", body, re.I)
            dates[tag] = found[1] if found else None
        contexts[attributes(header)["id"]] = (
            dates["startdate"],
            dates["enddate"] or dates["instant"],
        )
    units = set()
    for header, body in re.findall(r"<xbrli:unit\b([^>]*)>(.*?)</xbrli:unit>", text, re.I | re.S):
        values = re.findall(r"<xbrli:measure\b[^>]*>(.*?)</xbrli:measure>", body, re.I | re.S)
        if [s.strip() for s in values] == ["iso4217:USD"] and "divide" not in body.casefold():
            units.add(attributes(header)["id"])
    values = set()
    for header, body in re.findall(
        r"<ix:nonfraction\b([^>]*)>(.*?)</ix:nonfraction>", text, re.I | re.S
    ):
        a = attributes(header)
        if (
            a.get("contextref") not in contexts
            or a.get("unitref") not in units
            or a.get("xsi:nil") == "true"
        ):
            continue
        number = (
            html.unescape(re.sub(r"<[^>]+>", "", body)).replace(",", "").replace("\xa0", "").strip()
        )
        if not re.fullmatch(r"-?\d+(\.\d+)?", number):
            continue
        value = Fraction(number) * Fraction(10) ** int(a.get("scale", "0"))
        if a.get("sign") == "-":
            value = -value
        values.add((a["name"].split(":")[-1], *contexts[a["contextref"]], value))
    return values


def validate(cases, contexts, manifest, indexes, blocks):
    chosen, _ = historical()
    if len(cases) != 5 or len(contexts) != 5:
        raise ValueError("固定五案分母不符")
    verified = 0
    for index, (case, context, (_, old)) in enumerate(zip(cases, contexts, chosen, strict=True), 1):
        if (
            case["display_id"] != f"T{index}"
            or case["case_id"] != old["case_id"]
            or case["issuer"] != chosen[index - 1][0]
            or case["dependency_group"] != f"{chosen[index - 1][0]}:annual-turnover-overlap"
            or case["original_case_sha256"] != sha(encoded(old))
            or case["rule_code"] != old["rule_code"]
            or case["period"] != old["period"]
            or case["prior_period"] != old["prior_period"]
            or case["source_cells"] != old["source_cells"]
            or case["proposed_label"] is not None
            or case["review_actor"] is not None
            or case["runtime_admitted"]
        ):
            raise ValueError("候选、原格或未取得资格被改写")
        if calculation(old) != case["calculation"]:
            raise ValueError("算式或期间不符")
        for cell in walk_cells(case):
            key = (
                cell["concept"],
                cell["period"]["start"],
                cell["period"]["end"],
                Fraction(cell["value"]) * cell["scale"],
            )
            if (
                cell["currency"] != "USD"
                or cell["scale"] != 1_000_000
                or key not in indexes[cell["source_sha256"]]
            ):
                raise ValueError("独立 iXBRL 金额、期间或单位不符")
            verified += 1
        source = context["source"]
        if context["display_id"] != case["display_id"] or not source["source_id"].endswith(
            case["period"]["end"][:4]
        ):
            raise ValueError("语境年度或案例不符")
        expected_source = next(
            s for s in manifest["sources"] if s["source_sha256"] == source["source_sha256"]
        )
        if source != expected_source:
            raise ValueError("语境原件不属于固定清单")
        for block in context["blocks"]:
            actual = blocks[source["source_sha256"]][block["ordinal"]]
            if (
                actual.text != block["text"]
                or actual.source_anchor != block["source_anchor"]
                or sha(actual.text.encode()) != block["sha256"]
            ):
                raise ValueError("完整原文块、锚点或摘要不符")
    return {
        "comparisons": len(cases),
        "independent_inline_amounts": verified,
        "context_blocks": sum(len(c["blocks"]) for c in contexts),
        "originals": len(indexes),
        "protected_overlap": 0,
        "new_gold_from_verifier": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
    }


def inputs():
    manifest = freeze()
    raws = load_raw(manifest)
    sources = {s["source_sha256"]: s for s in manifest["sources"]}
    return (
        json.loads((BASE / "candidates.json").read_bytes()),
        json.loads((BASE / "contexts.json").read_bytes()),
        manifest,
        {digest: inline(raw, sources[digest]["entity_key"]) for digest, raw in raws.items()},
        {digest: html_blocks(raw.decode("utf-8")) for digest, raw in raws.items()},
    )


if __name__ == "__main__":
    result = validate(*inputs())
    write_new(BASE / "verification.json", encoded(result))
    sys.stdout.write(encoded(result).decode())
