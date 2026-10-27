"""同一固定版本、声明联络UA、每案一次的受控获取；历史403不改写。"""

# ruff: noqa: E402, T201
import gzip
import hashlib
import importlib.util
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-control-resume-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts.p1_fetch_samples import UA


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    previous = module(
        "r10_previous_fixed_fetch",
        ROOT / "docs/review/2026-10-26-p5-r10-proxy-source-evidence/collect.py",
    )
    previous.guard()
    metadata = previous.load(previous.PREP / "filing-metadata.json")
    receipts = []
    for ticker in ("OKTA", "CRWD", "S", "RBRK"):
        filing = metadata[ticker]["proxy_candidates"]
        if len(filing) != 1:
            raise ValueError("代理版本不唯一")
        filing = filing[0]
        url = previous.checked_url(ticker, filing)
        output = BASE / f"{ticker.lower()}-acquisition.json"
        if output.exists():
            receipt = previous.load(output)
            if receipt["url"] != url:
                raise ValueError("冻结获取版本变化")
            if receipt.get("complete_original"):
                local = ROOT / receipt["local_path"]
                if local.exists():
                    cached = local.read_bytes()
                else:
                    with gzip.open(BASE / f"{ticker.lower()}-def14a.htm.gz", "rb") as stream:
                        cached = stream.read(12000001)
                if len(cached) > 12000000 or digest(cached) != receipt["sha256"]:
                    raise ValueError("冻结原件字节变化")
            receipts.append(receipt)
            continue
        historical = previous.load(previous.BASE / f"{ticker.lower()}-receipt.json")
        if historical["status"] != 403 or historical["url"] != url:
            raise ValueError("历史收据与受控获取前提不同")
        receipt = {
            "ticker": ticker,
            "entity_key": previous.ROSTER[ticker],
            "url": url,
            "form": filing["form"],
            "accession": filing["accession"],
            "filing_date": filing["filing_date"],
            "captured_at": datetime.now(UTC).isoformat(),
            "attempts": 1,
            "automatic_retries": 0,
            "prior_receipt_sha256": digest(
                (previous.BASE / f"{ticker.lower()}-receipt.json").read_bytes()
            ),
            "prior_status": 403,
            "request_profile": "existing_project_declared_contact_UA_identity_encoding",
            "user_agent_sha256": digest(UA.encode()),
            "basis": "fixed_SEC_page_readable_by_web_and_previous_request_UA_differs",
            "complete_original": False,
            "runtime_ingested": False,
            "profile_approved": False,
        }
        try:
            request = urllib.request.Request(  # noqa: S310 - checked_url只允许固定HTTPS SEC路径
                url,
                headers={"User-Agent": UA, "Accept": "text/html", "Accept-Encoding": "identity"},
            )
            with urllib.request.build_opener(previous.NoRedirect()).open(
                request, timeout=30
            ) as response:
                body = response.read(12000001)
                receipt["status"] = response.status
            if len(body) > 12000000:
                raise ValueError("响应超过12MB上限")
            path = PRIVATE / f"{ticker.lower()}-def14a-contact-ua.htm"
            with path.open("xb") as stream:
                stream.write(body)
            text = previous.document_text(body)
            if (
                "SCHEDULE" not in text
                or previous.NAMES[ticker].lower() not in text.lower()
                or "2026" not in text
            ):
                raise ValueError("代理表单／名称／年份无法核对")
            receipt.update(
                complete_original=True,
                local_path=path.relative_to(ROOT).as_posix(),
                sha256=digest(body),
                bytes=len(body),
                text_sha256=digest(text.encode()),
            )
            (BASE / f"{ticker.lower()}-def14a.htm.gz").write_bytes(gzip.compress(body, mtime=0))
        except urllib.error.HTTPError as exc:
            receipt.update(status=exc.code, error_type=type(exc).__name__)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            receipt.update(status="error", error_type=type(exc).__name__)
        previous.save(output, receipt)
        receipts.append(receipt)
    previous.save(BASE / "acquisition.json", receipts)
    print(
        json.dumps(
            {
                "fixed_candidates": 4,
                "complete_originals": sum(r["complete_original"] for r in receipts),
                "status": {r["ticker"]: r["status"] for r in receipts},
                "automatic_retries": 0,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
