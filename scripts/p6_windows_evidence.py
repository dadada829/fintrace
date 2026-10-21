"""统一验收的 Windows 公开证据契约；不读取私钥、client.json 或数据库 URL。"""

import json
from pathlib import PureWindowsPath

FILES = (
    "preparation.json",
    "manifest.json",
    "anchor-initial.json",
    "anchor-final.json",
    "inbox/application-before.json",
    "inbox/application-after.json",
    "public/genesis.json",
    "public/public_key.json",
    "public/latest.json",
    "public/receipts/00000000000000000001.json",
    "public/receipts/00000000000000000002.json",
)


def read(evidence, name):
    path = evidence / name
    if path.is_symlink() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("外部证据大小/路径无效")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate(evidence, candidate, fingerprint):
    from app.gating.audit import (
        AnchorReceipt,
        load_public_key,
        load_trusted_genesis,
        verify_anchor_signature,
    )

    data = {name: read(evidence, name) for name in FILES}
    prep, manifest = data["preparation.json"], data["manifest.json"]
    before, after = data["inbox/application-before.json"], data["inbox/application-after.json"]
    initial, final = data["anchor-initial.json"], data["anchor-final.json"]
    nonce = candidate.get("external_nonce")
    if not nonce or any(
        p.get("candidate_sha256") != fingerprint or p.get("candidate_nonce") != nonce
        for p in (manifest, before, after)
    ):
        raise ValueError("Windows 证据不属于当前候选")
    if not manifest.get("nonce") or any(
        p.get("nonce") != manifest["nonce"] for p in (before, after)
    ):
        raise ValueError("Windows 本次运行 nonce 不一致")
    app, signer = prep["application_sid"], prep["anchor_sid"]
    if app == signer or manifest["application_sid"] != app or manifest["anchor_sid"] != signer:
        raise ValueError("Windows 身份未隔离")
    for p in (before, after, before["child"]):
        if p["identity"]["sid"] != app or p["identity"]["administrator_group_present"] is not False:
            raise ValueError("应用身份或管理员组不符")
    if before["identity"]["pid"] == before["child"]["identity"]["pid"]:
        raise ValueError("缺少独立应用子进程")
    if any(p["identity"]["sid"] != signer for p in (initial, final)):
        raise ValueError("锚定者身份不符")
    expected = {
        r["path"]: r["sha256"]
        for r in candidate["sources"]
        if (r["path"].startswith("backend/app/") and r["path"].endswith(".py"))
        or r["path"] == "scripts/p6_windows_isolation_probe.py"
    }
    if not expected or manifest["source_hashes"] != expected:
        raise ValueError("Windows 部署源码集合/摘要不符")
    if before["source_files_verified"] != len(expected):
        raise ValueError("Windows 源码核验不完整")
    root = PureWindowsPath(prep["root"])
    permissions = (
        ("private/anchor_key.json", 0x80000000),
        ("private/anchor_key.json", 0x40000000),
        ("private/state.json", 0x80000000),
        ("private", 0x10000),
        ("private", 0x40000),
        ("public/latest.json", 0x40000000),
        ("public/latest.json", 0x10000),
        ("public/public_key.json", 0x40000000),
        ("public/genesis.json", 0x10000),
        ("public", 2),
        ("public", 64),
        ("public", 0x40000),
        ("tooling", 2),
        ("", 64),
        ("", 0x10000),
        ("", 0x40000),
    )
    wanted = {(str(root / p).lower(), access) for p, access in permissions}
    wanted.add((str(root.parent).lower(), 64))
    denials = before["denials"]
    if (
        len(denials) != 18
        or {(p["path"].lower(), p["access"]) for p in denials if "path" in p} != wanted
    ):
        raise ValueError("Windows 禁止权限清单不完整")
    if sum(p.get("operation") == "production_anchor_publish" for p in denials) != 1:
        raise ValueError("缺少实际签名入口拒绝")
    child = before["child"]["denials"]
    if len(child) != 2 or {(p["path"].lower(), p["access"]) for p in child} != {
        (str(root / "private/anchor_key.json").lower(), 0x80000000),
        (str(root / "public/latest.json").lower(), 0x40000000),
    }:
        raise ValueError("子进程禁止权限不完整")
    if any(p.get("denied") is not True or p.get("winerror") != 5 for p in [*denials, *child]):
        raise ValueError("禁止权限没有实际拒绝")
    suffix = root.name.rsplit("-", 1)[-1]
    if before["database_login"] != f"p6_os_application_{suffix}" or any(
        p["database_login"] != f"p6_os_anchor_{suffix}" for p in (initial, final)
    ):
        raise ValueError("独立数据库登录不符")
    if (
        before["initial_verification"] != "complete"
        or before["public_files_unchanged"] is not True
        or before["appended_seq"] != 2
    ):
        raise ValueError("初始读取/追加未完成")
    if (
        after["final_verification"] != "complete"
        or after["anchored_seq"] != 2
        or after["old_receipt_retained"] is not True
    ):
        raise ValueError("更新锚点验签未完成")
    first = AnchorReceipt(**data["public/receipts/00000000000000000001.json"])
    second = AnchorReceipt(**data["public/receipts/00000000000000000002.json"])
    public = load_public_key(evidence / "public/public_key.json")
    if not public or not all(verify_anchor_signature(p, public) for p in (first, second)):
        raise ValueError("公开签名校验失败")
    if (
        first.chain_seq != 1
        or second.chain_seq != 2
        or second.prev_receipt_hash != first.receipt_hash
        or second.prev_chain_hash != first.chain_hash
    ):
        raise ValueError("签名回执链不一致")
    if data["public/latest.json"] != data["public/receipts/00000000000000000002.json"]:
        raise ValueError("最新回执不一致")
    if not load_trusted_genesis(evidence / "public", chain_id="governance"):
        raise ValueError("缺少可信 genesis")
    if (
        initial["status"] != "signed"
        or final["status"] != "signed"
        or initial["anchored_seq"] != 1
        or final["anchored_seq"] != 2
    ):
        raise ValueError("两次实际发布不完整")
    return {"passed": True, "denials": 20, "signatures": 2, "source_files": len(expected)}
