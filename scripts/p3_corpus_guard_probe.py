"""在公开写入角色的临时表上回放真实切片，证明同数量内容变化触发 guard。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import shlex
import shutil
import subprocess

from psycopg import sql

from scripts.p3_build_corpus_manifest import RowInventory
from scripts.p3_corpus_guard import CorpusInvalidError, require_same
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_public_runtime import ACTIVE as RUNTIME
from scripts.p3_split_gold import write_new


def probe() -> dict:
    if RUNTIME.name != "public-v4-complete-source-20261011":
        raise ValueError("guard_probe_target_not_registered")

    def snapshot(label: str) -> str:
        return (
            "SELECT json_build_object('phase','" + label + "','rows',count(*),'hashes',"
            "json_agg(encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex'))) "
            "FROM pg_temp.guard_probe t;"
        )

    statements = [
        "BEGIN;",
        "CREATE TEMP TABLE guard_probe ON COMMIT DROP AS "
        "SELECT chunk_id,text,content_tsv FROM public.chunks ORDER BY chunk_id LIMIT 2;",
        snapshot("before"),
    ]
    for field in ("text", "content_tsv"):
        statements.extend(
            [
                "SAVEPOINT change;",
                sql.SQL(
                    "UPDATE pg_temp.guard_probe SET {}=(SELECT {} FROM pg_temp.guard_probe "
                    "ORDER BY chunk_id DESC LIMIT 1) WHERE chunk_id=(SELECT chunk_id "
                    "FROM pg_temp.guard_probe ORDER BY chunk_id LIMIT 1);"
                )
                .format(sql.Identifier(field), sql.Identifier(field))
                .as_string(),
                snapshot(field),
                "ROLLBACK TO SAVEPOINT change;",
            ]
        )
    statements.extend([snapshot("restored"), "ROLLBACK;"])
    # 公开写入角色没有 TEMP 权限；不扩大其权限。管理员仅在实际公开容器临时表中
    # 回放两条真实行，运行结束回滚。凭证始终留在容器内部。
    shell = 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d fintrace_eval_20261011_v4 -Atq'
    command = "docker exec -i fintrace-eval-postgres sh -c " + shlex.quote(shell)
    result = subprocess.run(
        [
            shutil.which("ssh") or "C:/Windows/System32/OpenSSH/ssh.exe",
            "-i",
            str(Path.home() / ".ssh/fintrace_vm"),
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ConnectTimeout=8",
            "-o",
            "ForwardAgent=no",
            "root@192.168.100.128",
            command,
        ],
        input="\n".join(statements).encode(),
        capture_output=True,
        timeout=30,
        check=True,
    )
    samples = {
        r["phase"]: RowInventory(
            rows=r["rows"], row_content_sha256=canonical_sha256(sorted(r["hashes"]))
        )
        for r in map(json.loads, result.stdout.splitlines())
    }
    before = samples["before"]
    if before.rows != 2:
        raise ValueError("guard_probe_real_source_missing")
    results = []
    for field in ("text", "content_tsv"):
        after = samples[field]
        rejected = False
        try:
            require_same(before, after)
        except CorpusInvalidError:
            rejected = True
        if not rejected or before.rows != after.rows:
            raise ValueError("guard_same_count_change_not_rejected")
        results.append(
            {
                "field": field,
                "before_rows": before.rows,
                "after_rows": after.rows,
                "before_sha256": before.row_content_sha256,
                "after_sha256": after.row_content_sha256,
                "rejected": rejected,
            }
        )
    require_same(before, samples["restored"])
    return {
        "schema_version": "p3-real-corpus-negative-probe-v1",
        "probes": results,
        "business_tables_mutated": False,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    try:
        report = probe()
        write_new(a.output, report)
    except Exception as exc:  # noqa: BLE001 — 驱动异常禁止泄漏凭证。
        print(json.dumps({"status": "guard_probe_failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
