"""真实报告组的同候选元数据证据；不读取数据库、Chrome profile 或报告正文。"""

import hashlib
import json

AUTH_NAMES = (
    "withdraw-before-dispatch",
    "dispatch-before-withdraw",
    "inline-sorted-principal-locks",
    "global-view-preserves-nonexistence",
    "revoked-principal_disabled",
    "revoked-principal_permissions",
    "revoked-report_grant",
    "revoked-signer_disabled",
    "revoked-signer_permissions",
    "revoked-signer_report_grant",
)
RECOVERY_NAMES = (
    "restore-created-old",
    "restore-created-current",
    "restore-rejected_not_executed-old",
    "restore-rejected_not_executed-current",
    "unconfirmed-rollback-repair",
    "approved-unsent",
    "foreign-deployment",
)


def validate(attempt, candidate, fingerprint):
    evidence = attempt / "evidence"
    paths = [evidence / "browser/report-signoff-export-browser.json"]
    paths += [evidence / "authorization" / f"{name}.json" for name in AUTH_NAMES]
    paths += [evidence / "recovery" / f"{name}.json" for name in RECOVERY_NAMES]
    body_paths = list((evidence / "body-boundary").glob("body-boundary-*.json"))
    if len(body_paths) != 1:
        raise ValueError("真实报告正文边界证据数量不符")
    paths += body_paths
    rows, hashes = {}, {}
    for path in paths:
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(attempt.resolve())
            or path.stat().st_size > 2 * 1024 * 1024
        ):
            raise ValueError("报告证据路径或大小非法")
        raw = path.read_bytes()
        row = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(row, dict):
            raise ValueError("报告证据必须是元数据对象")
        if (
            row.get("candidate_sha256") != fingerprint
            or row.get("candidate_nonce") != candidate["external_nonce"]
        ):
            raise ValueError("报告证据不属于当前候选")
        name = path.relative_to(attempt).as_posix()
        rows[path.stem] = row
        hashes[name] = hashlib.sha256(raw).hexdigest()
    browser = rows["report-signoff-export-browser"]
    if (
        browser.get("schema") != "p6-report-browser-proof-v1"
        or not browser.get("browser", "").startswith(("Chrome/", "HeadlessChrome/"))
        or any(
            browser.get(key) is not True
            for key in (
                "full_report_rendered",
                "refresh_token_cleared",
                "browser_storage_empty",
                "approval_preview_excludes_body",
            )
        )
        or browser.get("final_call_status") != "succeeded"
        or browser.get("signoff_version") != 3
        or browser.get("errors") != []
        or browser.get("unauthenticated_download_status") != 401
        or not 70_000 <= browser.get("source_bytes", 0) <= 1_048_576
        or browser["download"]["bytes"] != browser["source_bytes"]
        or browser["download"]["sha256"] != browser["source_bytes_sha256"]
        or browser["download"]["status"] != 200
    ):
        raise ValueError("真实浏览器报告链路不完整")
    body = rows[body_paths[0].stem]
    if (
        body.get("body_base64_absent") is not True
        or body.get("report_body_marker_absent") is not True
        or not 70_000 <= body.get("published_bytes", 0) <= 1_048_576
        or len(body.get("metadata_row_counts", {})) != 5
        or any(
            type(value) is not int or value <= 0 for value in body["metadata_row_counts"].values()
        )
    ):
        raise ValueError("正文边界证据不完整")
    for name in ("withdraw-before-dispatch", "dispatch-before-withdraw"):
        if rows[name]["wait"]["wait_event_type"] != "Lock" or not rows[name]["wait"]["blockers"]:
            raise ValueError("撤回竞争缺少真实 PG 阻塞")
    for name in RECOVERY_NAMES:
        row = rows[name]
        if row.get("scenario") != name:
            raise ValueError("恢复证据身份不符")
        if name.startswith("restore-"):
            if row.get("startup_ready") is not name.endswith("-current"):
                raise ValueError("旧备份未阻止或完整备份未恢复")
            if row.get("known_receipts") != 1:
                raise ValueError("恢复缺少独立主库回执核对")
        elif name == "unconfirmed-rollback-repair":
            if (
                any(
                    row.get(key) is not True
                    for key in (
                        "startup_blocked",
                        "repaired_ready",
                        "pin_preserved",
                    )
                )
                or row.get("original_status") != "unknown"
            ):
                raise ValueError("恢复改变了 unknown 或释放了 pin")
        elif row.get("ready") is not True or row.get("checked_receipts") != 0:
            raise ValueError("未发送或异源部署资格不符")
    return hashes
