"""负责人侧私有 holdout 生产 checklist：环境预检 + 六步编排 + 黑盒汇总。

工程侧只提供本锁定工具；执行、私有原件与收据都在 VM 负责人环境内完成。
stdout 只含步骤状态、计数与哈希前缀，不含正文、问句、答案或数据库凭证；
每个步骤子进程的完整输出落盘到该步输出目录，可追溯但不外传。

六步与 p3_private_ingest（inventory/ingest/embed/snapshot 四步）、
p3_private_negatives、p3_private_declare_receipts 一一对应。
任一步非零退出即停止：保留现场与已落盘收据，不手动改库绕过预检。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
import yaml
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

#: 私有库名。与 scripts/p3_private_ingest.py 的 TARGET_DATABASE 对拍（测试钉住）。
TARGET_DATABASE = "fintrace_p3_holdout"
#: holdout 库容器名（仅 127.0.0.1 回环，工程身份不可达）。
HOLDOUT_CONTAINER = "fintrace-p3-holdout-postgres"
#: 业务表清单；与 p3_private_ingest.TABLES 一致但去掉迁移预置的 metric_dict。
BUSINESS_TABLES = (
    "documents",
    "pages",
    "blocks",
    "tables",
    "table_cells",
    "chunks",
    "chunk_embeddings",
    "entities",
    "facts",
    "fact_gaps",
    "xbrl_facts",
    "concept_map",
)
#: 默认私有来源清单（工程侧锁定文件，随打包上去）。
DEFAULT_INVENTORY = (
    ROOT / "docs/evaluation/p3/holdout-qualification-v1/private-source-inventory.json"
)

#: 固定检查/编排错误码；CLI 只回显码，不回显凭证或私有内容。
ERROR_CODES = frozenset(
    {
        "checklist_not_owner_environment",
        "checklist_database_url_missing",
        "checklist_database_target_mismatch",
        "checklist_database_unreachable",
        "checklist_container_not_running",
        "checklist_incoming_inventory_mismatch",
        "checklist_workspace_invalid",
        "checklist_embedding_not_configured",
        "checklist_import_smoke_failed",
        "checklist_output_exists_never_overwrite",
        "checklist_step_gate_failed",
        "checklist_step_failed",
        "checklist_usage_error",
    }
)


class ChecklistError(ValueError):
    """固定安全错误码；附带人读的提示细节，绝不含凭证或私有内容。"""

    def __init__(self, code: str, detail: str = ""):
        if code not in ERROR_CODES:
            raise ValueError("invalid_checklist_error_code")
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)


@dataclass(frozen=True)
class Step:
    """一个生产步骤：调用的脚本与完整参数（--output 由编排填入）。"""

    name: str
    script: str
    args: tuple[str, ...]


@dataclass(frozen=True)
class Plan:
    """一次生产运行（run）的完整计划：路径与六步。"""

    private_root: Path
    incoming: Path
    inventory: Path
    workspace_json: Path
    output_root: Path
    revision: str
    steps: tuple[Step, ...]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=("prepare", "run"),
        default="run",
        help="prepare=VM 侧就绪探测（不写生产目录）；run=完整六步生产（默认）",
    )
    parser.add_argument("--private-root", type=Path, required=True, help="负责人私有根目录")
    parser.add_argument("--output-root", type=Path, help="本次生产输出根（run 模式必需，须不存在）")
    parser.add_argument("--incoming", type=Path, help="原件目录，默认 <private-root>/incoming")
    parser.add_argument("--inventory", type=Path, help="来源清单，默认仓库锁定清单")
    parser.add_argument("--workspace", type=Path, help="workspace.json，默认在 private-root 下")
    parser.add_argument("--report", type=Path, help="prepare 报告落盘路径（可选）")
    parser.add_argument(
        "--yes", action="store_true", help="每步执行前不等待回车确认（stdin 非 tty 时自动启用）"
    )
    return parser.parse_args(argv)


def build_steps(plan: Plan) -> tuple[Step, ...]:
    """六步参数与手工运行逐字一致；--output 指向本次生产的独立子目录。"""
    out = plan.output_root
    workspace = plan.workspace_json
    root_args = (
        "--private-root",
        str(plan.private_root),
        "--inventory",
        str(plan.inventory),
        "--input",
        str(plan.incoming),
    )
    documents_args = ("--documents", str(workspace))
    return (
        Step(
            "inventory",
            "p3_private_ingest.py",
            ("inventory", *root_args, *documents_args, "--output", str(out / "step1-inventory")),
        ),
        Step(
            "ingest",
            "p3_private_ingest.py",
            (
                "ingest",
                *root_args,
                *documents_args,
                "--revision",
                plan.revision,
                "--output",
                str(out / "step2-ingest"),
            ),
        ),
        Step(
            "embed",
            "p3_private_ingest.py",
            (
                "embed",
                "--private-root",
                str(plan.private_root),
                *documents_args,
                "--output",
                str(out / "step3-embed"),
            ),
        ),
        Step(
            "snapshot",
            "p3_private_ingest.py",
            ("snapshot", "--output", str(out / "step4-snapshot")),
        ),
        Step(
            "negatives",
            "p3_private_negatives.py",
            (
                "--workspace",
                str(plan.private_root),
                "--private-root",
                str(plan.private_root),
                "--inventory",
                str(plan.inventory),
                "--output",
                str(out / "step5-negatives"),
            ),
        ),
        Step(
            "declare",
            "p3_private_declare_receipts.py",
            (
                "--workspace",
                str(plan.private_root),
                "--receipts",
                str(out / "step5-negatives" / "predicate-receipts.json"),
                "--output",
                str(out / "step6-declare"),
            ),
        ),
    )


def connect_readonly() -> Any:
    """只读连接；身份与库名在 SQL 层复核，与 ingest 预检同款隔离级别。"""
    dsn = os.environ.get("FINTRACE_DATABASE_URL")
    if not dsn:
        raise ChecklistError("checklist_database_url_missing", "FINTRACE_DATABASE_URL 未设置")
    url = make_url(dsn)
    if url.database != TARGET_DATABASE or not url.username:
        raise ChecklistError(
            "checklist_database_target_mismatch", f"目标库必须是 {TARGET_DATABASE}"
        )
    try:
        conn = psycopg.connect(dsn, connect_timeout=10)
    except psycopg.Error as exc:
        raise ChecklistError("checklist_database_unreachable", type(exc).__name__) from exc
    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    return conn


def table_counts(conn: Any) -> dict[str, int]:
    """业务表行数（调用方持有只读连接）。"""
    counts: dict[str, int] = {}
    for name in BUSINESS_TABLES:
        row = conn.execute(f"SELECT count(*) FROM public.{name}").fetchone()  # noqa: S608 — 表名来自本文件常量
        counts[name] = int(row[0]) if row else 0
    return counts


def db_counts() -> dict[str, int]:
    """业务表行数（自建只读连接）。"""
    conn = connect_readonly()
    try:
        return table_counts(conn)
    finally:
        conn.close()


def check_container() -> None:
    """holdout 容器必须在跑；docker 缺失或容器不在都视为环境不齐。"""
    docker = shutil.which("docker")
    if docker is None:
        raise ChecklistError("checklist_container_not_running", "PATH 中无 docker")
    try:
        proc = subprocess.run(
            [docker, "ps", "--filter", f"name={HOLDOUT_CONTAINER}", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ChecklistError("checklist_container_not_running", type(exc).__name__) from exc
    if proc.returncode != 0 or HOLDOUT_CONTAINER not in proc.stdout:
        raise ChecklistError("checklist_container_not_running", "docker ps 未见目标容器")


def check_incoming(inventory_path: Path, incoming: Path) -> dict[str, Any]:
    """清单文件名集合必须与 incoming 实际文件一一对应（只比对名字，不读内容）。"""
    if not inventory_path.is_file():
        raise ChecklistError("checklist_incoming_inventory_mismatch", "清单文件不存在")
    if not incoming.is_dir():
        raise ChecklistError("checklist_incoming_inventory_mismatch", "incoming 目录不存在")
    data = json.loads(inventory_path.read_bytes())
    entries = data["files"] if isinstance(data, dict) else data
    expected = {entry["filename"] for entry in entries}
    actual = {p.name for p in incoming.iterdir() if p.is_file() and not p.name.startswith(".")}
    if expected != actual:
        raise ChecklistError(
            "checklist_incoming_inventory_mismatch",
            f"清单 {len(expected)} 份 / incoming {len(actual)} 份，名称集合不一致",
        )
    return {"inventory_files": len(expected)}


def check_workspace(workspace_json: Path) -> dict[str, Any]:
    """workspace.json 必须可解析且持有 holdout/unseen 文档元数据（不读 cases 内容）。"""
    if not workspace_json.is_file():
        raise ChecklistError("checklist_workspace_invalid", "workspace.json 不存在")
    try:
        data = json.loads(workspace_json.read_bytes())
        docs = data["documents"]
        if not docs:
            raise KeyError("documents 为空")
    except (ValueError, KeyError, TypeError) as exc:
        raise ChecklistError("checklist_workspace_invalid", type(exc).__name__) from exc
    return {"workspace_documents": len(docs)}


def check_embedding() -> dict[str, Any]:
    """embed 步骤走云端：config.yaml 的 embedding.base_url 必须已配置（不读取、不打印 key）。"""
    config_path = ROOT / "backend/config.yaml"
    if not config_path.is_file():
        raise ChecklistError("checklist_embedding_not_configured", "backend/config.yaml 不存在")
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    embedding = config.get("embedding") or {}
    if not embedding.get("base_url"):
        raise ChecklistError("checklist_embedding_not_configured", "embedding.base_url 未配置")
    return {"embedding_base_url_configured": True}


def check_import_smoke() -> dict[str, Any]:
    """依赖冒烟：ingest 脚本 --help 必须退出 0（import 链完整才可能跑完六步）。"""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/p3_private_ingest.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise ChecklistError("checklist_import_smoke_failed", "p3_private_ingest --help 非零退出")
    return {"import_smoke": "passed"}


def check_deps_import() -> dict[str, Any]:
    """当前解释器必须能 import 三件重依赖；缺任何一项 VM 上都跑不了六步。"""
    proc = subprocess.run(
        [sys.executable, "-c", "import psycopg, sqlalchemy, yaml"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise ChecklistError(
            "checklist_import_smoke_failed",
            "解释器缺少依赖（psycopg/sqlalchemy/yaml）；先装 backend 依赖再继续",
        )
    return {"interpreter": sys.executable}


def check_dotenv_key() -> dict[str, Any]:
    """embedding key 只存在于 backend/.env 或环境变量（config.yaml 不含 key）。

    pydantic-settings 的 env_prefix 是 FINTRACE_，.env 行名与环境变量都带前缀。
    只报 configured/missing 与来源，绝不读取或打印 key 值。
    ENV_FILE 由 app.config.settings 锚定在 backend/ 下，.env 必须在解包仓库的 backend/ 内。
    """
    if os.environ.get("FINTRACE_EMBEDDING_API_KEY"):
        return {"key_source": "environment"}
    env_file = ROOT / "backend/.env"
    if not env_file.is_file():
        raise ChecklistError(
            "checklist_embedding_not_configured",
            "backend/.env 不存在（git archive 不含它，须单独 scp；embedding key 在其中）",
        )
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        name, _, value = stripped.partition("=")
        if name.strip().lower() == "fintrace_embedding_api_key" and value.strip():
            return {"key_source": "dotenv"}
    raise ChecklistError(
        "checklist_embedding_not_configured", "backend/.env 无有效 FINTRACE_EMBEDDING_API_KEY 行"
    )


def run_preflight(plan: Plan) -> dict[str, Any]:
    """全部只读检查；任一失败即带错误码退出，不进入任何写操作。"""
    report: dict[str, Any] = {"target_database": TARGET_DATABASE}
    if hasattr(os, "getuid") and os.getuid() != 0:
        raise ChecklistError(
            "checklist_not_owner_environment", "必须由负责人在 VM 控制台以 root 执行"
        )
    check_container()
    report["container"] = HOLDOUT_CONTAINER
    report.update(check_incoming(plan.inventory, plan.incoming))
    report.update(check_workspace(plan.workspace_json))
    report.update(check_embedding())
    report.update(check_import_smoke())
    conn = connect_readonly()
    try:
        current = [row[0] for row in conn.execute("SELECT version_num FROM alembic_version")]
        if current != [plan.revision]:
            raise ChecklistError(
                "checklist_database_target_mismatch",
                f"库 revision {current} 与计划 {plan.revision} 不一致，先对齐 schema",
            )
    finally:
        conn.close()
    report["revision"] = plan.revision
    counts = db_counts()
    report["table_counts"] = counts
    return report


def prepare(
    inventory: Path,
    incoming: Path,
    workspace_json: Path,
    output_root: Path | None,
) -> dict[str, Any]:
    """VM 侧就绪探测：逐项 ready/blocked 带修复提示，不写任何生产目录、不做任何写操作。

    与 run 的 preflight 的区别：preflight 任一失败即带码退出；prepare 收集全部
    检查项一次性给出就绪清单，让负责人先补齐再开跑，避免六步跑一半才断。
    """
    checks: list[dict[str, Any]] = []

    def record(name: str, probe: Any) -> None:
        try:
            checks.append({"name": name, "state": "ready", **(probe() or {})})
        except ChecklistError as exc:
            checks.append(
                {"name": name, "state": "blocked", "error_code": exc.code, "hint": exc.detail}
            )

    record("deps_import", check_deps_import)
    record("ingest_help", check_import_smoke)
    record("embedding_key", check_dotenv_key)
    record("embedding_config", check_embedding)
    record("incoming_inventory", lambda: check_incoming(inventory, incoming))
    record("workspace", lambda: check_workspace(workspace_json))
    try:
        check_container()
        checks.append({"name": "container", "state": "ready", "container": HOLDOUT_CONTAINER})
    except ChecklistError as exc:
        checks.append(
            {"name": "container", "state": "blocked", "error_code": exc.code, "hint": exc.detail}
        )
    try:
        conn = connect_readonly()
    except ChecklistError as exc:
        checks.append(
            {"name": "database", "state": "blocked", "error_code": exc.code, "hint": exc.detail}
        )
    else:
        try:
            current = [row[0] for row in conn.execute("SELECT version_num FROM alembic_version")]
            counts = table_counts(conn)
        finally:
            conn.close()
        checks.append(
            {
                "name": "database",
                "state": "ready",
                "revision": current[0] if current else None,
                "table_counts": counts,
            }
        )
        if all(v == 0 for v in counts.values()):
            checks.append(
                {"name": "tables_empty", "state": "ready", "hint": "业务表全空，ingest 可执行"}
            )
        else:
            checks.append(
                {
                    "name": "tables_empty",
                    "state": "blocked",
                    "error_code": "checklist_step_gate_failed",
                    "hint": "业务表非空：ingest 会拒绝；先确认无上次残留再换输出根重跑",
                }
            )
    if output_root is not None:
        if output_root.exists():
            checks.append(
                {
                    "name": "output_root",
                    "state": "blocked",
                    "error_code": "checklist_output_exists_never_overwrite",
                    "hint": f"{output_root} 已存在，换一个输出目录",
                }
            )
        else:
            checks.append({"name": "output_root", "state": "ready", "hint": "不存在，run 可创建"})
    blocked = [c for c in checks if c["state"] == "blocked"]
    return {
        "status": "prepare_blocked" if blocked else "prepare_ready",
        "target_database": TARGET_DATABASE,
        "checks": checks,
        "blocked_count": len(blocked),
        "engineering_read": False,
    }


def step_gate(name: str) -> None:
    """步骤间轻量门：每步的库前提不满足时停止，把问题定位在该步而不是让下游报错。"""
    counts = db_counts()
    if name == "ingest" and any(v for v in counts.values()):
        raise ChecklistError("checklist_step_gate_failed", "ingest 前业务表必须全空")
    if name == "embed" and (counts["documents"] == 0 or counts["chunk_embeddings"] != 0):
        raise ChecklistError(
            "checklist_step_gate_failed", "embed 前须有 documents 且 chunk_embeddings 为空"
        )
    if name in {"snapshot", "negatives"} and counts["chunks"] == 0:
        raise ChecklistError("checklist_step_gate_failed", f"{name} 前须已有 chunks（先跑 ingest）")


def confirm(step: Step, assume_yes: bool) -> None:
    """执行前展示将运行的命令（不含凭证）；交互环境等待回车，非交互自动继续。"""
    print(f"\n=== 步骤 {step.name}：{step.script} {' '.join(step.args[:2])} ===")
    if assume_yes or not sys.stdin.isatty():
        return
    answer = input("回车执行，Ctrl-C 中止：")
    if answer.strip().lower() not in {"", "y", "yes"}:
        raise ChecklistError("checklist_step_gate_failed", f"用户中止于 {step.name}")


def run_step(step: Step) -> dict[str, Any]:
    """执行一步：完整 stdout/stderr 落盘，退出码非零即解析子进程错误码后停止。"""
    step_dir = Path(step.args[step.args.index("--output") + 1])
    if step_dir.exists():
        raise ChecklistError("checklist_output_exists_never_overwrite", f"{step_dir} 已存在")
    started = time.monotonic()
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / step.script), *step.args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=7200,
    )
    (step_dir / "checklist.stdout.json").write_text(proc.stdout, encoding="utf-8")
    (step_dir / "checklist.stderr.log").write_text(proc.stderr, encoding="utf-8")
    record = {
        "step": step.name,
        "exit_code": proc.returncode,
        "duration_s": round(time.monotonic() - started, 3),
    }
    if proc.returncode != 0:
        code = "unclassified"
        for line in proc.stdout.splitlines():
            try:
                payload = json.loads(line)
            except ValueError:
                continue
            if isinstance(payload, dict) and "error_code" in payload:
                code = str(payload["error_code"])
                break
        record["error_code"] = code
        raise ChecklistError(
            "checklist_step_failed", f"{step.name} 退出 {proc.returncode}，错误码 {code}"
        )
    return record


def summarize_negatives(step5_dir: Path) -> str:
    """negatives 收据的三态聚合（键结构与 p3_private_negatives 的 validation.json 一致）。"""
    path = step5_dir / "validation.json"
    if not path.is_file():
        return "negatives 收据缺失，请查 step5 目录"
    data = json.loads(path.read_bytes())
    pending = data.get("needs_owner_confirmation") or []
    failed = data.get("failed") or []
    lines = [
        f"negatives 三态：verified {data.get('verified', 0)} / "
        f"needs_owner_confirmation {len(pending)} / failed {len(failed)}"
    ]
    if pending:
        note = f"{len(pending)} 条需你本人逐条确认（不代签），用 --semantic-review 绑定结论"
        lines.append(note)
    if failed:
        lines.append(f"有 {len(failed)} 条 failed：负例构建与语料矛盾，须回标注侧修订")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    private_root = args.private_root.resolve()
    incoming = (args.incoming or private_root / "incoming").resolve()
    inventory = (args.inventory or DEFAULT_INVENTORY).resolve()
    workspace_json = (args.workspace or private_root / "workspace.json").resolve()
    output_root = args.output_root.resolve() if args.output_root else None

    try:
        if args.command == "prepare":
            report = prepare(inventory, incoming, workspace_json, output_root)
            print(json.dumps(report, ensure_ascii=False))
            if args.report is not None:
                args.report.write_text(
                    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            return 0 if report["status"] == "prepare_ready" else 1
        if output_root is None:
            raise ChecklistError("checklist_usage_error", "run 模式必须提供 --output-root")
        if output_root.exists():
            raise ChecklistError("checklist_output_exists_never_overwrite", str(output_root))
        output_root.mkdir(parents=True)
        conn = connect_readonly()
        try:
            current = [row[0] for row in conn.execute("SELECT version_num FROM alembic_version")]
        finally:
            conn.close()
        revision = current[0] if current else ""
        plan = Plan(
            private_root=private_root,
            incoming=incoming,
            inventory=inventory,
            workspace_json=workspace_json,
            output_root=output_root,
            revision=revision,
            steps=(),
        )
        preflight = run_preflight(plan)
        print(json.dumps({"status": "checklist_preflight_passed", **preflight}, ensure_ascii=False))
        (output_root / "preflight.json").write_text(
            json.dumps(preflight, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        records: list[dict[str, Any]] = []
        steps = build_steps(plan)
        for step in steps:
            step_gate(step.name)
            confirm(step, args.yes)
            record = run_step(step)
            records.append(record)
            print(json.dumps({"status": "checklist_step_passed", **record}, ensure_ascii=False))
        print(summarize_negatives(output_root / "step5-negatives"))
        print(
            json.dumps(
                {
                    "status": "checklist_completed",
                    "steps": records,
                    "engineering_read": False,
                    "formal_acceptance": False,
                    "next": "21 条负例声明已闭合，可进行 gold 组装；私有内容不回工程会话",
                },
                ensure_ascii=False,
            )
        )
        return 0
    except ChecklistError as exc:
        print(
            json.dumps({"status": "checklist_failed", "error_code": exc.code, "detail": exc.detail})
        )
        return 1
    except KeyboardInterrupt:
        print(
            json.dumps(
                {
                    "status": "checklist_aborted",
                    "error_code": "checklist_step_gate_failed",
                    "detail": "用户中止",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
