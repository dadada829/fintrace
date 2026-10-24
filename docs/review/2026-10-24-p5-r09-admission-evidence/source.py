"""R09 五案 Gold 的三案原生规则抽取准入；两案原有资格缺口不放宽。"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r09-admission-20261024"
PACKET = ROOT / "docs/review/2026-10-24-p5-r09-counterclass-candidates"
sys.path[:0] = [str(PACKET), str(ROOT), str(ROOT / "backend")]

from app.diligence.evaluation import RuleGold
from app.facts.extractor import extract_facts
from preflight import expected as preflight
from verify_gold import payloads as gold_payloads

from scripts.p5_development_data import json_bytes, write_new


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load():
    pre = preflight()
    if json_bytes(pre) != (PACKET / "preflight.json").read_bytes():
        raise ValueError("原生 P2 预检或实现绑定变化")
    for name, raw in gold_payloads().items():
        if (PACKET / name).read_bytes() != raw:
            raise ValueError("本人意见与开发 Gold 后继不一致")
    eligible = [
        s["display_id"] for s in pre["sources"] if s["offline_preflight_eligible"]
    ]
    if eligible != ["N1", "N3", "N4"]:
        raise ValueError("本批只准入预检合格的 N1/N3/N4")
    specs = {}
    for spec in json.loads((PACKET / "sources.json").read_bytes()):
        if spec["id"] in eligible:
            specs[spec["id"]] = spec | {
                "entity_key": spec["cik"],
                "source_sha256": spec["sha256"],
            }
    gold = {
        g["case_id"]: RuleGold.model_validate(g)
        for g in json.loads((PACKET / "development-gold.json").read_bytes())
    }
    return pre["sources"], specs, gold


def read_original(spec):
    path = ROOT / "backend/var/p5-r09-research-20261024" / spec["file"]
    if (
        path.parent.resolve()
        != (ROOT / "backend/var/p5-r09-research-20261024").resolve()
    ):
        raise ValueError("原件超出登记目录")
    raw = path.read_bytes()
    if sha(raw) != spec["sha256"] or len(raw) != spec["bytes"]:
        raise ValueError("已核对原件字节变化")
    return raw


def rows_for_source(cases, source_id):
    case = next(c for c in cases if c["display_id"] == source_id)
    if not case["offline_preflight_eligible"] or case["blockers"]:
        raise ValueError("不合格预检来源不能进入摄取候选")
    return [(f["metric_code"], f) for f in case["current_r09_candidates"]]


def candidate(parsed, raw, spec, role, cell):
    if sha(raw) != spec["sha256"] or spec["id"] not in ("N1", "N3", "N4"):
        raise ValueError("原件身份或准入范围不符")
    facts, _ = extract_facts(parsed.tables, parsed.blocks)
    selected = []
    for fact in facts:
        actual = json.loads(json.dumps(asdict(fact), default=str))
        if actual == cell:
            selected.append(fact)
    if (
        len(selected) != 1
        or selected[0].metric_code != role
        or selected[0].source_authority != "statement"
        or str(selected[0].scope) != "consolidated"
        or selected[0].currency != "USD"
        or selected[0].scale != 1_000_000
    ):
        raise ValueError("原生抽取候选与已核对的唯一合并主表事实不符")
    return selected[0]


def implementation():
    folders = ("ingest", "chunking", "facts", "diligence", "rules")
    paths = [
        p
        for name in folders
        for p in sorted((ROOT / "backend/app" / name).glob("*.py"))
    ]
    paths += sorted((ROOT / "backend/migrations/versions").glob("*.py"))
    paths += sorted(OUT.glob("*.py"))
    return {
        "implementation": {
            p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths
        },
        "gold_sha256": sha((PACKET / "development-gold.json").read_bytes()),
        "preflight_sha256": sha((PACKET / "preflight.json").read_bytes()),
    }


def freeze_implementation():
    write_new(OUT / "input-manifest.json", json_bytes(implementation()))


def verify_implementation():
    if (OUT / "input-manifest.json").read_bytes() != json_bytes(implementation()):
        raise ValueError("摄取、抽取、快照或本批实现绑定变化")
