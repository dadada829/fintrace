"""Bounded official CNINFO metadata discovery; no document writes or model calls."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from app.acquisition.http import SourceHTTP

from app.acquisition.contracts import (
    AcquisitionIntent,
    Candidate,
    DiscoveryResult,
    IssuerRecord,
    SourcePolicy,
    annual_title,
    digest,
    observed_now,
)

COLUMNS = {"cn-sse": "sse", "cn-szse": "szse", "cn-bse": "bj"}
ORG_PREFIXES = {"cn-sse": "gssh", "cn-szse": "gssz", "cn-bse": "gfbj"}
CHINA = timezone(timedelta(hours=8))


class CninfoDiscovery:
    def __init__(
        self,
        policy: SourcePolicy,
        evidence_dir: Path,
        client: httpx.AsyncClient,
        *,
        requester: SourceHTTP | None = None,
        task_id: str | None = None,
    ) -> None:
        self.policy, self.evidence_dir, self.client = policy, evidence_dir, client
        self.requester, self.task_id = requester, task_id
        if requester is not None and (task_id is None or requester.policy != policy):
            raise ValueError("共享来源请求器必须绑定同一策略与获取任务")
        self._http_requests = 0
        self.evidence_refs: list[str] = []

    @property
    def http_requests(self) -> int:
        if self.requester is not None and self.task_id is not None:
            return int(self.requester.store.usage(self.task_id)["http_requests"])
        return self._http_requests

    async def _post(self, url: str, payload: dict[str, str]) -> tuple[Any, str]:
        if self.requester is not None and self.task_id is not None:
            body, ref = await self.requester.post(self.task_id, url, payload)
            self.evidence_refs.append(ref)
            return body, ref
        if self.http_requests >= self.policy.max_http_requests:
            raise ValueError("获取任务 HTTP 请求额度已耗尽")
        if self.http_requests:
            await asyncio.sleep(self.policy.request_interval_s)
        self._http_requests += 1
        async with self.client.stream(
            "POST",
            url,
            data=payload,
            headers={"User-Agent": self.policy.user_agent},
            timeout=self.policy.timeout_s,
            follow_redirects=False,
        ) as response:
            response.raise_for_status()
            raw = bytearray()
            async for part in response.aiter_bytes():
                raw.extend(part)
                if len(raw) > self.policy.max_metadata_bytes:
                    raise ValueError("官方元数据响应超过本任务容量上限")
        body = bytes(raw)
        body_sha = hashlib.sha256(body).hexdigest()
        # 内容寻址保存原响应。已有同摘要记录不覆盖。
        target = self.evidence_dir / (body_sha + ".json")
        await asyncio.to_thread(self._write, target, body)
        self.evidence_refs.append(target.name)
        return json.loads(body), target.name

    @staticmethod
    def _write(target: Path, body: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open("xb") as stream:
                stream.write(body)
        except FileExistsError:
            if target.read_bytes() != body:
                raise ValueError("已有元数据证据内容不完整或摘要不符") from None

    async def resolve(self, intent: AcquisitionIntent) -> IssuerRecord:
        records, _ref = await self._post(
            self.policy.issuer_url, {"keyWord": intent.issuer.value, "maxNum": "10"}
        )
        matches = [
            row
            for row in records
            if row.get("code") == intent.issuer.value
            # Newer issuers use opaque numeric orgIds. They carry no exchange
            # evidence; the report body must still prove the requested exchange.
            and (
                str(row.get("orgId", "")).startswith(ORG_PREFIXES[intent.issuer.namespace])
                or (str(row.get("orgId", "")).isascii() and str(row.get("orgId", "")).isdecimal())
                # A/H issuers can share the H-share institution identifier. The
                # exact A-share directory entry locates it; report content must
                # still independently prove the requested exchange and code.
                or (
                    re.fullmatch(r"gshk[0-9]+", str(row.get("orgId", ""))) is not None
                    and row.get("type") == "shj"
                )
            )
            and row.get("category") == "A股"
        ]
        if len(matches) != 1:
            raise ValueError("官方主体目录无法唯一定位 A 股证券代码及机构记录")
        row = matches[0]
        return IssuerRecord(
            issuer=intent.issuer,
            name=row["zwjc"],
            org_id=row["orgId"],
            observed_at=observed_now(),
            source_record_sha256=digest(row),
        )

    async def search(self, intent: AcquisitionIntent, issuer: IssuerRecord) -> DiscoveryResult:
        if intent.issuer != issuer.issuer:
            raise ValueError("主体记录与获取意图不一致")
        records: list[Candidate] = []
        complete = False
        pages = 0
        cutoff = intent.as_of.astimezone(CHINA)
        refs: list[str] = []
        seen_ids: set[str] = set()
        for page in range(1, self.policy.max_pages + 1):
            if self.http_requests >= self.policy.max_http_requests:
                break
            raw, ref = await self._post(
                self.policy.query_url,
                {
                    "pageNum": str(page),
                    "pageSize": str(self.policy.page_size),
                    "column": COLUMNS[intent.issuer.namespace],
                    "tabName": "fulltext",
                    "plate": "",
                    "stock": f"{intent.issuer.value},{issuer.org_id}",
                    "searchkey": "",
                    "secid": "",
                    "category": "category_ndbg_szsh",
                    "trade": "",
                    "seDate": f"{intent.fiscal_year}-01-01~{cutoff:%Y-%m-%d}",
                    "sortName": "",
                    "sortType": "",
                    "isHLtitle": "false",
                },
            )
            pages += 1
            refs.append(ref)
            announcements = raw.get("announcements") or []
            for row in announcements:
                # 同一 orgId 可能返回改代码后的年度；按实际公告代码匹配原请求。
                if row.get("secCode") != intent.issuer.value or row.get("orgId") != issuer.org_id:
                    continue
                year, report_type, language = annual_title(row["announcementTitle"])
                path = row.get("adjunctUrl")
                if not path:
                    continue
                records.append(
                    Candidate(
                        candidate_id=row["announcementId"],
                        attachment_id=path,
                        issuer=intent.issuer,
                        org_id=issuer.org_id,
                        title=row["announcementTitle"],
                        fiscal_year=year,
                        report_type=report_type,
                        language=language,
                        disclosed_at=datetime.fromtimestamp(row["announcementTime"] / 1000, UTC),
                        observed_at=observed_now(),
                        revision_kind="revised"
                        if any(s in row["announcementTitle"] for s in ("更正", "修订", "更新"))
                        else "original",
                        source_record_sha256=digest(row),
                        evidence_ref=ref,
                    )
                )
            ids = {str(row["announcementId"]) for row in announcements}
            # 总量与分页信号必须同时证明已覆盖，不能只依赖第一页 hasMore=False。
            if ids & seen_ids:
                break
            seen_ids.update(ids)
            total = raw.get("totalAnnouncement")
            if type(total) is not int or type(raw.get("hasMore")) is not bool:
                break
            if raw["hasMore"] is False and len(seen_ids) == total:
                complete = True
                break
            if not announcements:
                break
        return DiscoveryResult(
            candidates=tuple(records),
            coverage_complete=complete,
            pages=pages,
            http_requests=self.http_requests,
            observed_at=observed_now(),
            evidence_refs=tuple(refs),
        )
