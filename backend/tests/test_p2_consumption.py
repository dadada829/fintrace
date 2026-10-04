"""F-02：真实 v3 四份被用于调参的保留报告不得再次通过未见门。"""

import asyncio
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts import p2_gold_eval as evaluator  # noqa: E402
from scripts.p2_bootstrap_consumption import capture  # noqa: E402
from scripts.p2_consumption import (  # noqa: E402
    BASELINE,
    BASELINE_SHA256,
    LEDGER,
    Baseline,
    Claim,
    ConsumptionRegistry,
    Ledger,
    Report,
    sha,
)
from scripts.p2_gold_contract import load_manifest  # noqa: E402

V3 = ROOT / "docs/reviews/p2-core-labels-v3/manifest.json"
APPROVAL = ROOT / "docs/reviews/p2-core-labels-v3/approval.json"


def v3():
    return load_manifest(V3)[0]


@pytest.fixture
def fresh_registry(tmp_path):
    # 重建真实首跑前的隔离历史视图；不变更仓库消费记录或事实真值。
    baseline = Baseline.model_validate_json((ROOT / BASELINE).read_bytes())
    holdout = {Report.from_document(d).identity for d in v3().documents if d.split == "holdout"}
    before = baseline.model_copy(
        update={"reports": [r for r in baseline.reports if r.report.identity not in holdout]}
    )
    path = tmp_path / BASELINE
    path.parent.mkdir(parents=True)
    raw = before.model_dump_json(indent=2).encode() + b"\n"
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    (tmp_path / LEDGER).write_bytes(
        Ledger(schema_version="p2-consumption-v1", baseline_sha256=digest, events=[])
        .model_dump_json(indent=2)
        .encode()
        + b"\n"
    )
    return ConsumptionRegistry(tmp_path, baseline_sha256=digest)


def begin(registry, mode="acceptance"):
    return registry.begin(
        v3(),
        mode=mode,
        manifest_sha256=load_manifest(V3)[1],
        production_sha256=evaluator.fingerprint(),
        evaluator_sha256=evaluator.evaluator_hash(),
        approval_sha256=hashlib.sha256(APPROVAL.read_bytes()).hexdigest(),
    )


def test_real_v3_holdouts_are_all_consumed_despite_static_freeze_flags():
    manifest = v3()
    assert manifest.readiness(approved=True) == []  # 历史冻结口径仍完整保留。
    assert all(not d.previously_consumed for d in manifest.documents if d.split == "holdout")
    state = ConsumptionRegistry().inspect(manifest)
    assert state["declared"] == 4 and state["fresh"] == []
    assert set(state["consumed"]) == {
        "jnj-2024",
        "nke-2024",
        "ashare-600690-2024",
        "ashare-601633-2024",
    }


def test_consumption_schemas_are_byte_frozen():
    for model, name in ((Baseline, "p2-consumption-baseline-v1"), (Ledger, "p2-consumption-v1")):
        rendered = json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n"
        assert rendered.encode() == (ROOT / f"docs/evaluation/{name}.schema.json").read_bytes()


def test_real_baseline_is_bound_and_contains_both_first_holdout_batches():
    baseline, _ = ConsumptionRegistry().read()
    assert hashlib.sha256((ROOT / BASELINE).read_bytes()).hexdigest() == BASELINE_SHA256
    assert len(baseline.reports) == 46
    members = {r.report.document_id for r in baseline.reports}
    assert {"pg-2024", "pep-2024", "ashare-600887-2024", "ashare-601088-2024"} <= members


def test_real_bootstrap_is_reproducible_when_ignored_raw_evidence_is_available():
    # 原始年报/正式运行日志并不随 Git 分发；已封存历史基线在干净克隆仍可校验。
    if not (ROOT / "backend/var/p2-eval/p2-gold-v3-formal-acceptance-ocr/details.json").exists():
        return
    baseline, proof = capture()
    assert baseline == Baseline.model_validate_json((ROOT / BASELINE).read_bytes())
    assert proof == json.loads(
        (ROOT / "docs/reviews/p2-f02-consumption-v1/historical-runs.json").read_bytes()
    )


def test_v3_formal_cli_fails_before_parser_or_database_and_does_not_consume(monkeypatch, tmp_path):
    before = (ROOT / LEDGER).read_bytes()

    def forbidden(*args, **kwargs):
        pytest.fail("已消费保留集被送入生产/数据库")

    monkeypatch.setattr(evaluator, "evaluate", forbidden)
    monkeypatch.setattr(evaluator, "init_engine", forbidden)
    monkeypatch.setattr(evaluator, "parse_document", forbidden)
    out = tmp_path / "blocked"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p2_gold_eval.py",
            "--manifest",
            str(V3),
            "--approval",
            str(APPROVAL),
            "--out-dir",
            str(out),
        ],
    )
    assert evaluator.main() == 1
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary["status"] == "failed" and "保留报告已消费" in summary["reason"]
    assert len(summary["environment"]["consumption"]["consumed"]) == 4
    assert json.loads((out / "details.json").read_bytes())["cases"] == []
    assert before == (ROOT / LEDGER).read_bytes()


def test_check_only_reports_consumed_and_never_writes_history(monkeypatch, tmp_path):
    before = (ROOT / LEDGER).read_bytes()
    out = tmp_path / "checked"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p2_gold_eval.py",
            "--manifest",
            str(V3),
            "--approval",
            str(APPROVAL),
            "--check-only",
            "--out-dir",
            str(out),
        ],
    )
    assert evaluator.main() == 2
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary["status"] == "validated_only"
    assert any("0/20" in reason for reason in summary["readiness"])
    assert before == (ROOT / LEDGER).read_bytes()


def test_first_fresh_claim_persists_and_second_attempt_cannot_restore_unseen(fresh_registry):
    claim = begin(fresh_registry)
    assert len(claim.fresh_holdout_ids) == 4
    fresh_registry.verify(claim, v3(), evaluator.fingerprint(), evaluator.evaluator_hash())
    assert fresh_registry.inspect(v3())["fresh"] == []
    with pytest.raises(ValueError, match="保留报告已消费"):
        begin(fresh_registry)
    assert len(fresh_registry.read()[1].events) == 1


def test_failed_production_keeps_consumption_before_database(monkeypatch, fresh_registry):
    monkeypatch.setattr(evaluator, "ConsumptionRegistry", lambda: fresh_registry)
    claim = begin(fresh_registry)
    result = {"consumption": claim.model_dump()}

    def broken(url):
        raise RuntimeError("真实依赖故障的边界回归")

    monkeypatch.setattr(evaluator, "init_engine", broken)
    with pytest.raises(RuntimeError, match="依赖故障"):
        asyncio.run(evaluator.evaluate(v3(), result))
    assert len(fresh_registry.inspect(v3())["consumed"]) == 4


def test_direct_core_evaluate_and_summary_cannot_bypass_consumption():
    with pytest.raises(ValueError, match="先登记消费"):
        asyncio.run(evaluator.evaluate(v3(), {}))
    with pytest.raises(ValueError, match="持久消费证明"):
        evaluator.summarize(v3(), {}, [])


def test_pilot_probe_also_consumes_new_reports_before_failed_production(
    monkeypatch, fresh_registry
):
    monkeypatch.setattr(evaluator, "ConsumptionRegistry", lambda: fresh_registry)
    pilot = v3().model_copy(update={"purpose": "pilot"})
    result = {}

    def broken(url):
        raise RuntimeError("生产尚未启动")

    monkeypatch.setattr(evaluator, "init_engine", broken)
    with pytest.raises(RuntimeError, match="生产尚未启动"):
        asyncio.run(evaluator.evaluate(pilot, result))
    assert result["consumption"]["mode"] == "regression"
    with pytest.raises(ValueError, match="保留报告已消费"):
        begin(fresh_registry)


def test_committed_consumption_cannot_be_truncated_even_with_valid_chain(
    monkeypatch, fresh_registry
):
    import subprocess

    begin(fresh_registry)
    old = (fresh_registry.root / LEDGER).read_bytes()
    (fresh_registry.root / ".git").mkdir()
    monkeypatch.setattr(
        "scripts.p2_consumption.subprocess.run",
        lambda *a, **kw: subprocess.CompletedProcess([], 0, stdout=old, stderr=b""),
    )
    data = json.loads(old)
    data["events"] = []
    (fresh_registry.root / LEDGER).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="已提交的消费历史"):
        fresh_registry.inspect(v3())


def test_regression_claim_cannot_close_p2_even_when_every_business_gate_passes(
    monkeypatch, fresh_registry
):
    from tests.test_p2_gold_eval import complete_result

    begin(fresh_registry)
    claim = begin(fresh_registry, "regression")
    monkeypatch.setattr(evaluator, "ConsumptionRegistry", lambda: fresh_registry)
    result = complete_result(v3())
    # 这里仅测试状态门；真实 806/806 业务成绩仍使用历史封存结果。
    result["official_eligible_cases"] = [f.case_id for f in v3().facts[:100]]
    result["official_comparisons"] = [
        {"case_id": c, "agreement": "match"} for c in result["official_eligible_cases"]
    ]
    result["consumption"] = claim.model_dump()
    summary = evaluator.summarize(v3(), result, [])
    assert summary["status"] == "incomplete"
    assert summary["metrics"]["end_to_end_exact"] == [806, 806]
    assert "回归运行不能关闭" in "；".join(summary["readiness"])


@pytest.mark.parametrize("damage", ["document_id", "format_hash", "stock_prefix", "cik_padding"])
def test_identity_and_byte_checks_prevent_disguised_unseen(damage):
    manifest = v3()
    docs = []
    for doc in manifest.documents:
        if doc.split != "holdout":
            docs.append(doc)
            continue
        if damage == "document_id":
            doc = doc.model_copy(update={"document_id": "renamed-" + doc.document_id})
        elif damage == "format_hash":
            doc = doc.model_copy(
                update={"artifact": doc.artifact.model_copy(update={"sha256": "0" * 64})}
            )
        elif damage == "stock_prefix" and doc.market == "A_SHARE":
            doc = doc.model_copy(update={"entity_key": doc.entity_key[-6:]})
        elif damage == "cik_padding" and doc.market == "SEC":
            doc = doc.model_copy(update={"entity_key": "000" + doc.entity_key})
        docs.append(doc)
    state = ConsumptionRegistry().inspect(manifest.model_copy(update={"documents": docs}))
    assert state["fresh"] == [] and len(state["consumed"]) == 4


@pytest.mark.parametrize("damage", ["missing_baseline", "missing_ledger", "baseline_hash", "chain"])
def test_missing_or_corrupt_history_fails_closed(fresh_registry, damage):
    if damage == "chain":
        begin(fresh_registry)
        path = fresh_registry.root / LEDGER
        data = json.loads(path.read_bytes())
        data["events"][0]["claim"]["mode"] = "regression"
        path.write_text(json.dumps(data), encoding="utf-8")
    else:
        path = fresh_registry.root / (LEDGER if damage == "missing_ledger" else BASELINE)
        if damage == "baseline_hash":
            path.write_bytes(path.read_bytes() + b" ")
        else:
            path.unlink()
    with pytest.raises(ValueError):
        fresh_registry.inspect(v3())


@pytest.mark.parametrize("damage", ["manifest", "production", "evaluator", "unregistered"])
def test_claim_is_bound_to_same_candidate_and_manifest(fresh_registry, damage):
    claim = begin(fresh_registry)
    manifest, production, evaluator_hash = v3(), evaluator.fingerprint(), evaluator.evaluator_hash()
    if damage == "manifest":
        manifest = manifest.model_copy(update={"frozen_at": "2026-10-01T00:00:00+00:00"})
    elif damage == "production":
        production = "0" * 64
    elif damage == "evaluator":
        evaluator_hash = "0" * 64
    else:
        claim = claim.model_copy(update={"run_id": "not-registered"})
    with pytest.raises(ValueError):
        fresh_registry.verify(claim, manifest, production, evaluator_hash)


def test_concurrent_claims_only_one_can_consume_same_fresh_reports(fresh_registry):
    def attempt():
        try:
            return begin(fresh_registry)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: attempt(), range(2)))
    assert sum(isinstance(c, Claim) for c in claims) == 1
    assert len(fresh_registry.read()[1].events) == 1


def test_interrupted_registry_lock_fails_closed(fresh_registry):
    lock = (fresh_registry.root / LEDGER).with_suffix(".lock")
    lock.write_text("interrupted", encoding="utf-8")
    with pytest.raises(ValueError, match="上次登记中断"):
        begin(fresh_registry)
    assert lock.read_text(encoding="utf-8") == "interrupted"


def test_consumption_canonical_digest_is_order_independent():
    assert sha({"value": "中文", "count": 4}) == sha({"count": 4, "value": "中文"})
