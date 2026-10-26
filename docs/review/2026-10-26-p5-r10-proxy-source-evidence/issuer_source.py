"""独立取得官网明确链接的 CrowdStrike 代理 PDF；不替换 SEC 失败收据。"""
# ruff: noqa: T201

import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect import BASE, PRIVATE, ROOT, NoRedirect, guard, load, save, sha

URL = "https://ir.crowdstrike.com/static-files/911c3b05-1646-47d5-b087-74267825a1cd"
LANDING = "https://ir.crowdstrike.com/annual-meeting/"
PDF = PRIVATE / "crwd-proxy-issuer.pdf"
RECEIPT = BASE / "crwd-issuer-receipt.json"


def collect_issuer():
    guard()
    if RECEIPT.exists():
        result = load(RECEIPT)
        if result["url"] != URL or result["landing_url"] != LANDING:
            raise ValueError("发行人缓存来源变化")
        if result["validated_complete_original"] and sha(PDF.read_bytes()) != result["sha256"]:
            raise ValueError("发行人原件摘要变化")
        return result
    result = {
        "ticker": "CRWD",
        "entity_key": "1535527",
        "url": URL,
        "landing_url": LANDING,
        "landing_link_label": "2026 Proxy Statement",
        "captured_at": datetime.now(UTC).isoformat(),
        "attempts": 1,
        "automatic_retries": 0,
        "validated_complete_original": False,
        "runtime_ingested": False,
        "profile_approved": False,
        "sec_byte_equivalence_verified": False,
        "sec_accession_metadata_context": "0001104659-26-055599",
    }
    try:
        request = urllib.request.Request(
            URL, headers={"User-Agent": "Fintrace development source audit"}
        )
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(12000001)
            result["status"] = response.status
        if len(raw) > 12000000:
            raise ValueError("原件超过12MB上限")
        PDF.parent.mkdir(parents=True, exist_ok=True)
        with PDF.open("xb") as stream:
            stream.write(raw)
        result.update(
            bytes=len(raw),
            sha256=sha(raw),
            local_path=PDF.relative_to(ROOT).as_posix(),
            content_exposed=True,
        )
        with pymupdf.open(PDF) as document:
            text = "\n".join(page.get_text() for page in document)
            if (
                not raw.startswith(b"%PDF-")
                or len(document) != 88
                or any(
                    s not in text
                    for s in (
                        "CrowdStrike",
                        "2026",
                        "Proxy Statement",
                        "April 24, 2026",
                        "May 5, 2026",
                    )
                )
            ):
                raise ValueError("代理原件身份、页数或日期不符")
            result.update(
                pages=len(document),
                characters=len(text),
                text_sha256=sha(text.encode()),
                validated_complete_original=True,
                family="SEC-1535527-fy2026",
                split="dev",
                exposure_document_id=str(uuid5(NAMESPACE_URL, URL + ":" + sha(raw))),
            )
    except urllib.error.HTTPError as exc:
        result.update(status=exc.code, error_type="HTTPError", content_exposed=False)
    except urllib.error.URLError as exc:
        result.update(
            status="transport_failed", error_type=type(exc.reason).__name__, content_exposed=False
        )
    except ValueError as exc:
        result.update(error_type="source_validation_failed", error=str(exc))
    save(RECEIPT, result)
    return result


if __name__ == "__main__":
    result = collect_issuer()
    print({k: result.get(k) for k in ("status", "validated_complete_original", "bytes", "pages")})
