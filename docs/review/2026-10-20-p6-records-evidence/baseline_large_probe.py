"""只在隔离测试 schema 执行 Git 基线网关；验证旧版大结果记录缺口。"""
import json
from pathlib import Path
import subprocess
import types
import pytest
from sqlalchemy import text
from app.db.models.runs import RunStep
from tests.p6_acceptance_support import acceptance as acceptance
from tests.p6_acceptance_support import call_for, create_workflow, execute

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[3]

async def test_baseline_large_result_and_receipt_are_not_minimal(acceptance, tmp_path, monkeypatch):
    ctx = acceptance
    commit = "1a99d26"
    code = subprocess.check_output(["git", "show", f"{commit}:backend/app/gating/gateway.py"], cwd=ROOT).decode("utf-8")
    module = types.ModuleType("p6_baseline_gateway")
    exec(compile(code, "p6_baseline_gateway.py", "exec"), module.__dict__)
    ctx.runtime.gateway.__class__ = module.Gateway
    secret = "fixture-baseline-large-secret"
    path = tmp_path / "baseline-output.json"
    path.write_text(json.dumps({
        "result": {"body": "b" * 30000, "credentials": {"value": secret}},
        "receipt_extra": {"credentials": {"value": secret}, "padding": "r" * 16000},
    }), encoding="utf-8")
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(path))
    await ctx.runtime.client.close()
    run = await create_workflow(ctx, "query_facts")
    await execute(ctx, run)
    call = await call_for(ctx, run)
    async with ctx.factory() as session:
        step = await session.get(RunStep, call.step_id)
        artifacts = await session.scalar(text("SELECT count(*) FROM diligence_artifacts WHERE kind='p6-tool-result'"))
    result_bytes = len(json.dumps(step.result).encode())
    receipt_bytes = len(json.dumps(call.receipt).encode())
    assert call.status.value == "succeeded"
    assert result_bytes > 8192 and receipt_bytes > 16000
    assert secret in json.dumps(step.result) and secret in json.dumps(call.receipt)
    assert call.result_summary["truncated"] is True and artifacts == 0
    (Path(__file__).parent / "baseline-large-observed.json").write_text(json.dumps({
        "baseline": commit, "status": call.status.value, "step_result_bytes": result_bytes,
        "governance_receipt_bytes": receipt_bytes, "step_plaintext_secret": True,
        "governance_plaintext_secret": True, "managed_artifacts": artifacts,
        "preview_only_truncated": True,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
