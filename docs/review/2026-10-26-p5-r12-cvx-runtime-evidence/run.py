"""真实工程账户登记冻结输入，原生 R12 定向执行；负责人只读独立重放。"""

# 固定代码根须先进入模块路径；标准输出仅报告不含凭证的阶段状态。
# ruff: noqa: E402, T201

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[3] / "backend"),
    str(Path(__file__).resolve().parents[3]),
]
from common import (
    BASE,
    ENGINEERING_SID,
    OWNER_SID,
    actor,
    database_network_only,
    load,
    plan,
    save,
    sha,
    url,
    verify_package,
)
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.chunks import Chunk
from app.db.models.diligence import DiligenceInput
from app.db.models.ingest import Block
from app.diligence.contracts import AnalysisScope
from app.diligence.inputs import BusinessPolicy, DiligenceInputs, Disclosure, TextNumber
from app.diligence.narrative import NUMBER
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.diligence.store import load_inputs, register_inputs
from app.grounding.text import reference_number_spans, verify_text_numbers
from app.rules.engine import evaluate_rules
from app.runs.isolation import EnvironmentBinding, verify_environment


def number_annotations(disclosure):
    source = disclosure.source
    refs = reference_number_spans(source.raw_text)
    dates = set()
    for match in re.finditer(r"\bDecember (?P<day>15), (?P<year>2024)\b", source.raw_text):
        dates.update(match.span(k) for k in ("day", "year"))
    actual = {m.span() for m in NUMBER.finditer(source.raw_text)}
    if actual != refs | dates or refs & dates or len(refs) != 4 or len(dates) != 2:
        raise ValueError("本案完整原文的六次数字未能唯一对应编号和具体日期")
    return tuple(
        TextNumber(
            source_sha256=source.raw_sha256,
            start=a,
            end=b,
            kind="reference" if (a, b) in refs else "date",
        )
        for a, b in sorted(actual)
    )


def resources(disclosure):
    value = load(BASE / "resource-base.json")
    value.update(
        profile="cvx-r12-single-source-readonly-v1",
        basis=[
            "只限已冻结 Chevron 原件及本案原块；不代表生产容量或业务阈值",
            "原件 6061423 字节；文本界限按已绑定三个完整原块 UTF-8 字节总数",
            "快照及产物各沿用 1MiB 工程上限；只执行 R12，无模型、检索或报告发布",
        ],
        max_facts=2,
        max_original_bytes=6061423,
        max_text_bytes=sum(
            len(r["raw_text"].encode())
            for r in load(BASE / "prior-source-readback.json")["source_records"]
        ),
    )
    return ResourcePolicy.model_validate(value)


async def source_bundle():
    disclosure = Disclosure.model_validate(load(BASE / "disclosure.json"))
    binding = EnvironmentBinding.model_validate(load(BASE / "source-binding.json"))
    prior = load(BASE / "source-snapshot.json")["snapshot"]["analysis"]
    analysis = AnalysisScope.model_validate(
        {**prior, "periods": [disclosure.period.model_dump(mode="json")]}
    )
    engine = create_async_engine(
        url("source"),
        echo=False,
        hide_parameters=True,
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    factory = async_sessionmaker(engine)
    resource = resources(disclosure)
    policy_data = load(BASE / "business-policy-base.json")
    from app.diligence.contracts import DecimalPolicy

    try:
        read = await read_snapshot(
            factory,
            binding=binding,
            analysis=analysis,
            parser_version=analysis.documents[0].parser_version,
            decimal_policy=DecimalPolicy.model_validate(policy_data["equations"]["decimal"]),
            resources=resource,
        )
        if read.candidate_count != 0 or read.artifact.snapshot.facts or read.artifact.snapshot.gaps:
            raise ValueError("R12 本案年度范围不应借用旧 R09 时点事实或制造金额")
        async with factory() as session:
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            for record in load(BASE / "prior-source-readback.json")["source_records"]:
                from uuid import UUID

                block = await session.get(Block, UUID(record["block_id"]))
                chunk = await session.get(Chunk, UUID(record["chunk_id"]))
                if (
                    block is None
                    or chunk is None
                    or (
                        str(block.doc_id),
                        str(chunk.doc_id),
                        block.text,
                        block.source_anchor,
                        sha(chunk.text.encode()),
                        chunk.min_block_order,
                        chunk.max_block_order,
                    )
                    != (
                        record["doc_id"],
                        record["doc_id"],
                        record["raw_text"],
                        record["source_anchor"],
                        record["chunk_text_sha256"],
                        record["chunk_min_block_order"],
                        record["chunk_max_block_order"],
                    )
                    or chunk.text.count(block.text) != 1
                ):
                    raise ValueError("当前完整原块与覆盖切片未能重现前继真实身份")
        await verify_environment(factory, binding)
    finally:
        await engine.dispose()
    numbers = number_annotations(disclosure)
    policy_data.update(
        revenue_metric=None,
        policy_change_scope="current_and_announced_future",
        qualification_hashes=[disclosure.receipt.sha256, *(n.sha256 for n in numbers)],
        threshold_basis="沿用中性工程分档；仅本案原意见及六个技术数字分类取得资格；未选择任何比较阈值或训练风险分档",
    )
    bundle = DiligenceInputs(
        target=read.artifact,
        disclosures=(disclosure,),
        text_numbers=numbers,
        policy=BusinessPolicy.model_validate(policy_data),
        resources=resource,
    )
    verify_text_numbers(disclosure.source, bundle)
    return bundle


def checked_result(bundle):
    results = evaluate_rules(bundle, codes=("R12",))
    if (
        len(results) != 1
        or results[0].outcome != "triggered"
        or (results[0].qualification_hashes != (bundle.disclosures[0].receipt.sha256,))
    ):
        raise ValueError("实际登记输入未产生预期唯一 R12 观察及原意见引用")
    return results[0]


async def execute():
    identity = actor()
    if identity["sid"] != ENGINEERING_SID:
        raise ValueError("登记写入必须由真实工程 Windows 身份执行")
    bundle = await source_bundle()
    engine = create_async_engine(url("writer"), echo=False, hide_parameters=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            actual = (await session.execute(text("SELECT current_database(),current_user"))).one()
            if tuple(actual) != (plan()["database"], plan()["writer_role"]):
                raise ValueError("实际登记数据库和角色不符")
            count = await session.scalar(select(func.count()).select_from(DiligenceInput))
            if count not in {0, 1}:
                raise ValueError("本案专用业务登记库不是预期单输入状态")
            if count == 1 and await load_inputs(session, bundle.sha256) != bundle:
                raise ValueError("已有不同输入，不覆盖或追加替代品")
            if count == 0:
                await register_inputs(
                    session, bundle, prepared_by=identity["name"] + ";" + identity["sid"]
                )
                await session.commit()
            loaded = await load_inputs(session, bundle.sha256)
            if loaded != bundle:
                raise ValueError("持久化输入与来源复建不一致")
            result = checked_result(loaded)
        save(BASE / "artifacts/inputs.json", loaded.model_dump(mode="json"))
        save(BASE / "artifacts/r12-result.json", result.model_dump(mode="json"))
        save(
            BASE / "artifacts/registration.json",
            {
                "actor": identity,
                "database": plan()["database"],
                "role": plan()["writer_role"],
                "input_sha256": loaded.sha256,
                "policy_sha256": loaded.policy.sha256,
                "registered_input_count": 1,
                "qualification_hashes": list(loaded.policy.qualification_hashes),
                "outcome": result.outcome,
                "rule_result_sha256": result.sha256,
                "source_database_writes": 0,
                "model_send_attempts": 0,
                "new_gold": 0,
            },
        )
    finally:
        await engine.dispose()


async def check():
    identity = actor()
    if identity["sid"] not in {ENGINEERING_SID, OWNER_SID}:
        raise ValueError("未登记的只读检查身份")
    bundle = await source_bundle()
    engine = create_async_engine(
        url("reader"),
        echo=False,
        hide_parameters=True,
        connect_args={"server_settings": {"default_transaction_read_only": "on"}},
    )
    try:
        async with async_sessionmaker(engine)() as session:
            actual = (await session.execute(text("SELECT current_database(),current_user"))).one()
            if tuple(actual) != (plan()["database"], plan()["reader_role"]):
                raise ValueError("独立读回数据库或角色不符")
            loaded = await load_inputs(session, bundle.sha256)
            if loaded != bundle or loaded.model_dump(mode="json") != load(
                BASE / "artifacts/inputs.json"
            ):
                raise ValueError("真实读回输入与原件快照或冻结文件不一致")
            if await session.scalar(select(func.count()).select_from(DiligenceInput)) != 1:
                raise ValueError("本案应恰有一份登记输入")
            result = checked_result(loaded)
            if result.model_dump(mode="json") != load(BASE / "artifacts/r12-result.json"):
                raise ValueError("原生规则重放与工程执行不一致")
        name = "engineering-reader" if identity["sid"] == ENGINEERING_SID else "owner-reader"
        save(
            BASE / f"artifacts/{name}.json",
            {
                "actor": identity,
                "role": plan()["reader_role"],
                "input_sha256": loaded.sha256,
                "rule_result_sha256": result.sha256,
                "outcome": result.outcome,
                "source_and_bundle_rebuilt": True,
                "business_read_only": True,
                "model_send_attempts": 0,
            },
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.execute == args.check:
        parser.error("必须且仅选择 --execute 或 --check")
    verify_package()
    loop = asyncio.new_event_loop()
    try:
        with database_network_only():
            loop.run_until_complete(execute() if args.execute else check())
        print("R12 单案登记／定向执行或只读重放完成；模型发送为 0")
    finally:
        loop.close()
