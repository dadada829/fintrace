"""One official HTTP boundary and one durable budget for discovery and download."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import os
import re
import socket
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path
from typing import Any, Literal

import anyio
import httpcore
import httpx

from app.acquisition.contracts import AcquisitionIntent, Candidate, digest, observed_now
from app.acquisition.source_store import SourceLimitError, SourceStore

ATTACHMENT = re.compile(r"finalpage/\d{4}-\d{2}-\d{2}/[0-9]+\.PDF", re.I)


class OfficialNetworkBackend(httpcore.AnyIOBackend):
    """Connect to a checked address; httpcore retains the official TLS hostname."""

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109 - httpcore backend protocol; bounded below
        local_address: str | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        if host not in {"www.cninfo.com.cn", "static.cninfo.com.cn"} or port != 443:
            raise httpcore.ConnectError("未登记的来源网络目标")
        with anyio.fail_after(timeout):
            records = await anyio.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            addresses = list(dict.fromkeys(str(row[4][0]) for row in records))
            if not addresses or any(
                not ipaddress.ip_address(address).is_global
                or ipaddress.ip_address(address).is_multicast
                for address in addresses
            ):
                raise httpcore.ConnectError("来源解析结果不符合公网目标政策")
            stream = await super().connect_tcp(
                addresses[0], port, timeout, local_address, socket_options
            )
            peer = stream.get_extra_info("server_addr")
            if peer is None or ipaddress.ip_address(peer[0]) != ipaddress.ip_address(addresses[0]):
                await stream.aclose()
                raise httpcore.ConnectError("来源实际连接与核对地址不一致")
            return stream


def source_client() -> httpx.AsyncClient:
    # httpx has no public network_backend parameter. Keep this single adapter
    # against its pinned httpcore 1.x pool; no request has used the original pool.
    transport = httpx.AsyncHTTPTransport(trust_env=False, retries=0)
    transport._pool = httpcore.AsyncConnectionPool(
        ssl_context=httpcore.default_ssl_context(),
        max_connections=1,
        max_keepalive_connections=1,
        network_backend=OfficialNetworkBackend(),
        retries=0,
    )
    return httpx.AsyncClient(transport=transport, trust_env=False, follow_redirects=False)


class SourceHTTP:
    def __init__(self, store: SourceStore, client: httpx.AsyncClient) -> None:
        self.store, self.client = store, client
        self.policy = store.manifest.policy

    def validate_target(self, method: str, url: str) -> Literal["metadata", "files"]:
        if method == "POST" and url in (self.policy.issuer_url, self.policy.query_url):
            return "metadata"
        if method == "GET" and url.startswith(self.policy.attachment_origin + "/"):
            path = url[len(self.policy.attachment_origin) + 1 :]
            if ATTACHMENT.fullmatch(path):
                return "files"
        raise ValueError("请求不属于已登记的官方端点或附件路径")

    def read_body(self, receipt: dict[str, Any]) -> bytes:
        folder = self.validate_target(receipt["method"], receipt["url"])
        path: Path = self.store.root / folder / receipt["sha256"]
        body = path.read_bytes()
        if (
            len(body) != receipt["byte_count"]
            or hashlib.sha256(body).hexdigest() != receipt["sha256"]
        ):
            raise ValueError("已完成来源证据不完整，禁止自动重取")
        return body

    async def request(
        self,
        task_id: str,
        request_key: str,
        method: Literal["POST", "GET"],
        url: str,
        *,
        payload: dict[str, str] | None = None,
        before_send: Callable[[], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        folder = self.validate_target(method, url)
        limit = (
            self.policy.max_metadata_bytes if folder == "metadata" else self.policy.max_file_bytes
        )
        request_sha = digest({"method": method, "url": url, "payload": payload})
        async with self.store.transfer_lock():
            self.store.require_enabled()
            # Capacity preflight before charging a new HTTP request. Completed
            # receipts still replay when staging is full or their bytes expired.
            with self.store.connect() as conn:
                prior = conn.execute(
                    "SELECT 1 FROM requests WHERE request_key=?", (request_key,)
                ).fetchone()
            staged = self.store.staging_bytes()
            if prior is None and staged >= self.policy.max_staging_bytes:
                raise SourceLimitError("来源暂存总量已达上限")
            receipt = self.store.reserve(task_id, request_key, folder, url, request_sha)
            if receipt is not None:
                return receipt
            partial = self.store.root / "partial" / digest(request_key)
            received = 0
            sha = hashlib.sha256()
            await self.store.pace()
            try:
                self.store.require_enabled()
                if before_send is not None:
                    await before_send()
                async with (
                    asyncio.timeout(self.policy.timeout_s),
                    self.client.stream(
                        method,
                        url,
                        data=payload,
                        headers={
                            "User-Agent": self.policy.user_agent,
                            "Accept-Encoding": "identity",
                        },
                        timeout=self.policy.timeout_s,
                        follow_redirects=False,
                    ) as response,
                ):
                    # Raw bytes make the byte budget independent of decompression.
                    # This source is explicitly requested to return identity bytes.
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ValueError("来源返回不受支持的压缩编码")
                    with partial.open("xb") as stream:
                        async for part in response.aiter_raw():
                            received += len(part)
                            self.store.observe(request_key, received)
                            if (
                                received > limit
                                or staged + received > self.policy.max_staging_bytes
                            ):
                                raise SourceLimitError("来源响应超过冻结文件或暂存容量")
                            stream.write(part)
                            sha.update(part)
                        stream.flush()
                        os.fsync(stream.fileno())
                    target = self.store.root / folder / sha.hexdigest()
                    if target.exists():
                        if target.read_bytes() != partial.read_bytes():
                            raise ValueError("同摘要来源证据内容不一致")
                        partial.unlink()
                    else:
                        os.replace(partial, target)
                    network = response.extensions.get("network_stream")
                    peer = network.get_extra_info("server_addr") if network is not None else None
                    tls = network.get_extra_info("ssl_object") if network is not None else None
                    receipt = {
                        "version": "acquisition-http-receipt-v1",
                        "deployment_id": self.store.manifest.deployment_id,
                        "policy_sha256": self.policy.sha256,
                        "task_id": task_id,
                        "request_key": request_key,
                        "method": method,
                        "url": url,
                        "status_code": response.status_code,
                        "content_type": response.headers.get("content-type", "")
                        .split(";")[0]
                        .lower(),
                        "byte_count": received,
                        "sha256": sha.hexdigest(),
                        "finished_at": observed_now().isoformat(),
                        "peer_address": list(peer) if peer is not None else None,
                        "tls_version": tls.version() if tls is not None else None,
                    }
                    self.store.finish(request_key, receipt)
                    return receipt
            finally:
                self.store.finish_interval()

    async def post(self, task_id: str, url: str, payload: dict[str, str]) -> tuple[Any, str]:
        key = digest({"task_id": task_id, "url": url, "payload": payload})
        receipt = await self.request(task_id, key, "POST", url, payload=payload)
        if receipt["status_code"] != 200:
            raise ValueError(f"官方元数据响应状态异常：{receipt['status_code']}")
        return json.loads(self.read_body(receipt)), receipt["sha256"]


class QualifiedReportDownloader:
    def __init__(self, http: SourceHTTP) -> None:
        self.http = http

    async def download(
        self,
        task_id: str,
        action_fingerprint: str,
        intent: AcquisitionIntent,
        candidate: Candidate,
        *,
        before_send: Callable[[], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        if (
            candidate.issuer != intent.issuer
            or candidate.fiscal_year != intent.fiscal_year
            or candidate.report_type != "annual_full"
            or candidate.language != "zh"
            or not candidate.available_at(intent.as_of)
        ):
            raise ValueError("获选公告与冻结的年报获取意图不一致")
        url = self.http.policy.attachment_origin + "/" + candidate.attachment_id
        receipt = await self.http.request(
            task_id, action_fingerprint, "GET", url, before_send=before_send
        )
        return self.verify_receipt(receipt, candidate)

    def verify_receipt(self, receipt: dict[str, Any], candidate: Candidate) -> dict[str, Any]:
        if receipt["url"] != self.http.policy.attachment_origin + "/" + candidate.attachment_id:
            raise ValueError("原下载回执与获选附件身份不一致")
        if receipt["status_code"] != 200 or receipt["content_type"] != "application/pdf":
            raise ValueError("官方附件状态或文件类型不符合 PDF 来源契约")
        body = self.http.read_body(receipt)
        if not body.startswith(b"%PDF-") or b"%%EOF" not in body[-1024:]:
            raise ValueError("官方附件未完整形成 PDF；不进入摄取")
        # Structural parsing and report identity remain P1 / content verification.
        return {
            **receipt,
            "candidate_id": candidate.candidate_id,
            "attachment_id": candidate.attachment_id,
        }

    def path(self, receipt: dict[str, Any]) -> Path:
        path: Path = self.http.store.root / "files" / receipt["sha256"]
        return path
