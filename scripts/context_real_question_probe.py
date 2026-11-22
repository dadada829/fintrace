"""单次真实上传问答探针；只运行一次，模型请求与结果留档，凭据不输出。"""

import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import httpx
import psycopg
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.api.product_budget import BudgetSender
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.main import create_app
from scripts.upload_processing_acceptance import cases


def run_once() -> None:
    private = ROOT / "backend/var/context-real-question-20261029"
    private.mkdir(exist_ok=True)
    out = ROOT / "docs/review/2026-10-29-context-real-question-evidence"
    out.mkdir(exist_ok=True)
    if (private / "resources.json").exists():
        raise RuntimeError("本批已执行；拒绝重复创建或新增付费问答")
    old = ROOT / "backend/var/upload-processing-20261027/final"

    def save(name, data):
        (out / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )

    admin = make_url(EnvSettings().database_url).set(drivername="postgresql", database="postgres")
    resources = json.loads((old / "resources.json").read_text())
    db = "fintrace_context_" + uuid.uuid4().hex[:12]
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                sql.Identifier(db), sql.Identifier(resources["database"])
            )
        )
    target = admin.set(database=db)
    (private / "resources.json").write_text(
        json.dumps(
            {
                "database": db,
                "url": target.set(drivername="postgresql+asyncpg").render_as_string(
                    hide_password=False
                ),
            }
        )
    )
    engine = create_engine(target.set(drivername="postgresql+psycopg"))
    with engine.connect() as c:
        count = c.execute(text("select count(*) from product_questions")).scalar_one()
        used = c.execute(
            text(
                "select coalesce(sum(greatest(reserved, coalesce(actual, reserved))), 0) "
                "from (select reserved, actual from index_batches union all "
                "select reserved, actual from product_model_calls) as calls"
            )
        ).scalar_one()
    engine.dispose()
    payload = json.loads((old / "ingest-config.json").read_text())
    payload.update(
        product_max_questions=count + 1,
        indexing_total_budget=str(used + 1),
        indexing_max_attempts=1,
    )
    config = ConfigFile(
        ingest=IngestSection.model_validate(payload),
        storage=StorageSection(data_dir=str(private / "data"), min_free_mb=0),
        http={"request_timeout_s": 180},
        embedding={"max_retries": 0},
        rerank={"max_retries": 0},
    )
    env = EnvSettings().model_copy(
        update={
            "database_url": target.set(drivername="postgresql+asyncpg").render_as_string(
                hide_password=False
            ),
            "redis_enabled": False,
            "log_level": "ERROR",
            "env": "test",
        }
    )
    app = create_app(
        env,
        config=ConfigManager(env, file_config=config),
        configure_logging=True,
        load_db_overrides=False,
    )
    requests = []
    orig = BudgetSender.bind

    def capture(self, endpoint, body):
        requests.append({"role": self.role, "body": body})
        save("model-requests.json", requests)
        return orig(self, endpoint, body)

    BudgetSender.bind = capture
    case = next(c for c in cases() if c["ticker"] == "RBRK")
    question = "Rubrik 如何描述网络安全事件对业务的风险？请给出原文依据。"
    save(
        "plan.json",
        {
            "database": db,
            "source": case,
            "question": question,
            "new_questions": 1,
            "additional_reservation_cap_cny": "1",
            "automatic_retries": 0,
            "reuses_existing_index": True,
        },
    )

    async def main():
        token = json.loads((old / "tokens.json").read_text())["owner"]
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://context-test",
                headers={"Authorization": "Bearer " + token},
                timeout=200,
            ) as client,
        ):
            source = ROOT / case["source_path"]
            response = await client.post(
                "/api/v1/documents",
                files={"file": (source.name, source.read_bytes(), "application/pdf")},
            )
            save("upload.json", {"status": response.status_code, "body": response.json()})
            response.raise_for_status()
            data = response.json()["data"]
            job = data.get("job_id")
            if job:
                for _ in range(600):
                    r = await client.get("/api/v1/ingest-jobs/" + job)
                    state = r.json()["data"]
                    if state["status"] not in ("pending", "running"):
                        break
                    await asyncio.sleep(1)
                save("ingest.json", state)
                doc = state.get("doc_id")
            else:
                doc = data.get("doc_id")
            if not doc:
                raise RuntimeError("upload returned no document")
            r = await client.post(
                "/api/v1/answers", json={"query": question, "allowed_doc_ids": [doc]}
            )
            save("answer.json", {"status": r.status_code, "body": r.json()})
            budget = await client.get("/api/v1/product-budget")
            save("budget.json", budget.json())
            print(
                json.dumps(
                    {
                        "status": r.status_code,
                        "doc_id": doc,
                        "model_requests": len(requests),
                        "sufficiency": r.json().get("data", {}).get("sufficiency"),
                    },
                    ensure_ascii=False,
                )
            )

    asyncio.run(main())


if __name__ == "__main__":
    run_once()
