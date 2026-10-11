"""真实 AsyncSession 非空词法命中；临时 chunks 遮蔽共享表，事务整体回滚。"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config.settings import EnvSettings
from app.rag import lexical
from app.rag.vector import EvidenceSpace

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
@pytest.mark.parametrize("space", [EvidenceSpace.NARRATIVE, EvidenceSpace.TABLE])
async def test_nonempty_rank_column_with_real_async_orm(
    space: EvidenceSpace, monkeypatch: pytest.MonkeyPatch
) -> None:
    dsn = EnvSettings().database_url
    url = make_url(dsn)
    if (url.host, url.port, url.database) != ("192.168.100.128", 5432, "postgres"):
        pytest.skip("需要已授权的开发库；不在其他目标创建临时表")
    # 此项验证 ORM 列映射，不依赖 pg_jieba 扩展；分词规则不属于本回归的变量。
    monkeypatch.setattr(lexical, "JIEBA_CONFIG", "pg_catalog.simple")
    allowed, outside = uuid.uuid4(), uuid.uuid4()
    engine = create_async_engine(dsn, connect_args={"timeout": 10})
    try:
        async with engine.connect() as conn:
            transaction = await conn.begin()
            try:
                await conn.execute(
                    text(
                        "CREATE TEMP TABLE chunks (chunk_id uuid PRIMARY KEY,doc_id uuid NOT NULL,"
                        "chunk_type text NOT NULL,text text NOT NULL,content_tsv tsvector "
                        "GENERATED ALWAYS AS(to_tsvector('pg_catalog.simple',text)) STORED) "
                        "ON COMMIT DROP"
                    )
                )
                expected = {}
                for document in (allowed, outside):
                    for kind in ("text", "row"):
                        identifier = uuid.uuid4()
                        await conn.execute(
                            text(
                                "INSERT INTO chunks(chunk_id,doc_id,chunk_type,text) "
                                "VALUES (:id,:doc,:kind,:body)"
                            ),
                            {
                                "id": identifier,
                                "doc": document,
                                "kind": kind,
                                "body": "scoreprobe scoreprobe",
                            },
                        )
                        if document == allowed:
                            expected[kind] = identifier
                async with AsyncSession(bind=conn) as session:
                    result = await lexical.retrieve_lexical_channel(
                        session, "scoreprobe", allowed_doc_ids={allowed}, space=space, limit=10
                    )
                assert result.returned == 1
                candidate = result.candidates[0]
                assert (
                    candidate.chunk_id
                    == expected["text" if space is EvidenceSpace.NARRATIVE else "row"]
                )
                assert candidate.text == "scoreprobe scoreprobe"
                assert 0 < candidate.score < 1
                assert candidate.channel == lexical.channel_name(space)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()
