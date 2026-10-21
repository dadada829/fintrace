"""受限追加千条真实 PG 审计，已锚定历史的三类攻击各三十次。"""

import asyncio
import hashlib
import json
import os
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.settings import EnvSettings
from app.gating.anchor import AnchorError, init_anchor, publish_once
from app.gating.repository import append_audit
from app.gating.verification import verify_audit_chain
from tests.p6_support import make_p6_config
from tests.test_p6_audit_permissions_integration import isolated as isolated

pytestmark = pytest.mark.integration


async def test_real_database_thousand_events_and_ninety_anchored_attacks(isolated, tmp_path):
    schema = isolated["schema"]
    engine = create_async_engine(
        isolated["urls"]["application"].set(drivername="postgresql+asyncpg"),
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    env = EnvSettings(
        database_url=isolated["urls"]["anchor"]
        .set(drivername="postgresql+asyncpg", query={"options": f"-c search_path={schema},public"})
        .render_as_string(hide_password=False)
    )
    config = ConfigManager(env, file_config=make_p6_config(tmp_path))
    anchor = tmp_path / "anchor"
    records = []

    async def verify(directory=anchor):
        return await verify_audit_chain(
            factory,
            chain_id="governance",
            anchor_dir=str(directory),
            public_key_file=str(anchor / "public_key.json"),
        )

    def admin(statements, parameters=None):
        # 仅模拟本夹具数据库所有者篡改，不提高真实应用/锚定登录权限。
        with isolated["admin"].begin() as connection:
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            for statement in statements:
                connection.execute(text(statement), parameters or {})

    disable = [
        "ALTER TABLE audit_logs DISABLE TRIGGER tr_audit_logs_append_only",
        "ALTER TABLE audit_heads DISABLE TRIGGER tr_audit_heads_guard",
    ]
    enable = [
        "ALTER TABLE audit_logs ENABLE TRIGGER tr_audit_logs_append_only",
        "ALTER TABLE audit_heads ENABLE TRIGGER tr_audit_heads_guard",
    ]
    restore = [
        *disable,
        "DELETE FROM audit_logs",
        "INSERT INTO audit_logs SELECT * FROM audit_scale_original_rows",
        "UPDATE audit_heads h SET seq=o.seq,hash=o.hash,anchored_seq=o.anchored_seq,"
        "anchored_hash=o.anchored_hash FROM audit_scale_original_head o "
        "WHERE h.chain_id=o.chain_id",
        "DELETE FROM audit_anchor_jobs WHERE seq>1000",
        *enable,
    ]
    rewrite = """
    DO $$ DECLARE r record; previous text := repeat('0',64); digest text; body jsonb;
    BEGIN
      FOR r IN SELECT * FROM audit_logs ORDER BY seq LOOP
        IF r.seq=0 THEN previous:=r.hash; CONTINUE; END IF;
        body:=r.payload || jsonb_build_object('replacement',current_setting('p6.attack_variant'));
        digest:=ft_audit_material(r.chain_id,r.canonicalization_version,r.seq,previous,r.event_type,body);
        UPDATE audit_logs SET payload=body,prev_hash=previous,hash=digest
          WHERE chain_id=r.chain_id AND seq=r.seq;
        previous:=digest;
      END LOOP;
      UPDATE audit_heads SET hash=previous;
    END $$
    """
    try:
        async with factory() as session:
            login = (await session.execute(text("SELECT current_user,session_user"))).one()
            assert login[0] == login[1] == isolated["roles"]["application"]
            for number in range(1, 1001):
                seq, _ = await append_audit(
                    session,
                    chain_id="governance",
                    event_type="governance.scale-proof",
                    payload={"sample": number},
                )
                assert seq == number
            await session.commit()
        init_anchor(config)
        published = publish_once(config)
        assert published["anchored_seq"] == 1000
        clean = await verify()
        assert clean["status"] == "complete" and clean["verified_events"] == 1001
        admin(
            [
                "CREATE TABLE audit_scale_original_rows AS SELECT * FROM audit_logs",
                "CREATE TABLE audit_scale_original_head AS SELECT * FROM audit_heads",
            ]
        )
        original_receipt = (anchor / "latest.json").read_bytes()
        for kind in ("payload", "truncation", "replacement"):
            for index in range(30):
                admin(restore)
                if kind == "payload":
                    admin(
                        [
                            *disable,
                            "UPDATE audit_logs SET payload=payload || "
                            "jsonb_build_object('tamper',:variant) WHERE seq=:seq",
                            *enable,
                        ],
                        {"variant": index, "seq": 1 + index * 31},
                    )
                elif kind == "truncation":
                    admin(
                        [*disable, "DELETE FROM audit_logs WHERE seq>:upto", *enable],
                        {"upto": 1000 - (index + 1) * 13},
                    )
                else:
                    admin(
                        [
                            *disable,
                            "SELECT set_config('p6.attack_variant',:variant,true)",
                            rewrite,
                            *enable,
                        ],
                        {"variant": str(index)},
                    )
                    internal = await verify(tmp_path / "no-trust")
                    assert internal["status"] == "internal_only" and not internal["errors"]
                result = await verify()
                assert result["status"] == "failed" and result["errors"], (kind, index, result)
                records.append(
                    {
                        "kind": kind,
                        "variant": index + 1,
                        "status": result["status"],
                        "errors": result["errors"],
                    }
                )
        # 旧历史重写但追加更大序号，独立锚定发布也必须拒绝。
        admin(restore)
        admin(
            [*disable, "SELECT set_config('p6.attack_variant','larger-seq',true)", rewrite, *enable]
        )
        async with factory() as session:
            seq, _ = await append_audit(
                session, chain_id="governance", event_type="forged-extension"
            )
            await session.commit()
        assert seq == 1001
        with pytest.raises(AnchorError):
            publish_once(config)
        assert (anchor / "latest.json").read_bytes() == original_receipt
        admin(restore)
        assert (await verify())["status"] == "complete"
        (anchor / "latest.json").unlink()
        missing = await verify()
        assert missing["status"] == "internal_only"
        (anchor / "latest.json").write_bytes(original_receipt)
        async with factory() as session:
            await append_audit(session, chain_id="governance", event_type="unanchored-tail")
            await session.commit()
        lagging = await verify()
        assert lagging["status"] == "internal_only" and lagging["unanchored_tail"] == 1
        assert publish_once(config)["anchored_seq"] == 1001
        assert (await verify())["status"] == "complete"
        output = os.environ.get("P6_AUDIT_SCALE_EVIDENCE_DIR")
        if output:
            directory = Path(output)
            await asyncio.to_thread(directory.mkdir, parents=True, exist_ok=True)
            result = {
                "clean_events": 1000,
                "clean_rows_with_genesis": 1001,
                "attacks": records,
                "detection_count": len(records),
                "replacement_internal_controls": 30,
                "larger_seq_publish_rejected": True,
                "missing_anchor": missing["status"],
                "lagging_anchor": lagging["status"],
                "final_anchor_seq": 1001,
                "application_login": login[0],
                "anchor_login": isolated["roles"]["anchor"],
                "os_identity_isolation": False,
                "original_receipt_sha256": hashlib.sha256(original_receipt).hexdigest(),
            }
            (directory / "audit-scale.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            # 仅公开信任材料，绝不复制同目录下的签名私钥。
            for name in ("genesis.json", "public_key.json", "latest.json"):
                (directory / name).write_bytes((anchor / name).read_bytes())
            (directory / "initial-receipt.json").write_bytes(original_receipt)
    finally:
        await engine.dispose()
