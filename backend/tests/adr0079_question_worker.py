"""Start one real annual-question worker in a disposable process for crash tests."""

import asyncio
import json
import os
import sys
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.answer.question_runs import AnnualQuestionRuns
from app.api.product_access import AccessEntry, allowed_documents, lock_allowed_documents
from app.config.models import AShareProfile
from app.runs import repository
from app.runs.crash_hook import crash

AFTER_COMMIT = "adr0079_question_after_commit"


async def main() -> None:
    config = json.load(sys.stdin)
    profile = AShareProfile.model_validate(config["profile"])
    run_id = UUID(config["run_id"])
    entry = AccessEntry(
        principal="alice",
        token_sha256="a" * 64,
        doc_ids=[report.doc_id for report in profile.reports],
    )
    engine = create_async_engine(
        config["database_url"],
        connect_args={"server_settings": {"search_path": config["search_path"]}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def authorize(db, principal, ids, lock):
        if principal != entry.principal:
            return set()
        if lock:
            return await lock_allowed_documents(db, entry, ids)
        return await allowed_documents(factory, entry, db=db)

    publish = repository.mark_step_succeeded

    async def publish_then_probe(*args, **kwargs) -> None:
        await publish(*args, **kwargs)
        crash(AFTER_COMMIT, run_id=str(run_id))

    repository.mark_step_succeeded = publish_then_probe
    try:
        sys.stdout.write(f"WORKER_PID={os.getpid()}\n")
        sys.stdout.flush()
        completed = await AnnualQuestionRuns(factory, profile, authorize).run_once(
            run_id, worker="publication-crash-probe"
        )
        if not completed:
            raise RuntimeError("Crash probe did not acquire the question Run")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
