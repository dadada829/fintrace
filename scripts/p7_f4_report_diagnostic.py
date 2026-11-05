"""读取自有 F4 失败运行的已持久模型响应；不重发请求，不输出凭据。"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models.runs import Run, RunStep
from app.diligence.analysis import analyze_diligence
from app.diligence.report_writing import (
    _extract_numbers,
    _number_set,
    _resolve_sections,
    build_metrics,
)
from app.diligence.store import load_inputs


def responses(value):
    if isinstance(value, dict):
        if "choices" in value and "usage" in value:
            yield value
        else:
            for item in value.values():
                yield from responses(item)
    elif isinstance(value, list):
        for item in value:
            yield from responses(item)


async def main(args):
    manifest = json.loads(await asyncio.to_thread(Path(args.manifest).read_text, encoding="utf8"))
    schema = manifest["schema"]
    if not schema.startswith("p7_fe_dev_"):
        raise ValueError("仅允许开发 schema")
    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            run = await session.get(Run, UUID(args.run))
            bundle = await load_inputs(session, run.execution_config["diligence_input_sha256"])
            report = analyze_diligence(bundle)
            allowed = _number_set(report, build_metrics(report, bundle))
            result = []
            for step in (
                await session.scalars(select(RunStep).where(RunStep.run_id == run.run_id))
            ).all():
                for response in responses(step.receipt):
                    text = response["choices"][0]["message"]["content"]
                    draft = json.loads(text)
                    unknown = []
                    for section in draft["sections"]:
                        for paragraph in section["paragraphs"]:
                            numbers = _extract_numbers(paragraph["text"]) - allowed
                            if numbers:
                                unknown.append(
                                    {
                                        "section": section["key"],
                                        "numbers": sorted(str(number) for number in numbers),
                                        "text": paragraph["text"],
                                    }
                                )
                    try:
                        _resolve_sections(text, report=report, inputs=bundle)
                        validation = "passed"
                    except ValueError as error:
                        validation = str(error)
                    result.append(
                        {
                            "step_id": str(step.step_id),
                            "response": response,
                            "unknown": unknown,
                            "current_validation": validation,
                        }
                    )
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(
                out.write_text, json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
            )
            print(
                json.dumps(
                    [
                        {
                            "step_id": item["step_id"],
                            "current_validation": item["current_validation"],
                        }
                        for item in result
                    ],
                    ensure_ascii=False,
                )
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--out", required=True)
    asyncio.run(main(parser.parse_args()))
