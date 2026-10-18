"""一步复合检索的发送守卫：每次实际发送记账，重放已确认的逐次响应。"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import uuid
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import httpx

from app.db.models.runs import BudgetDimension, RunStep
from app.runs import repository
from app.runs.canonical import canonical_json
from app.runs.crash_hook import crash
from app.runs.usage import ProviderProfile, UsageError, receipt_json
from app.utils.model_request import BoundModelRequest


class MeteringUnknownError(RuntimeError):
    """可能已消耗，必须保留预留并等待对账。"""


class MeteringDeniedError(RuntimeError):
    """预算、能力或冻结配置拒绝发送；没有据此推断既有调用未收费。"""


class ConfirmedNotSent(httpx.TransportError):
    """仅可信发送层明确证明未发出时使用；普通 ConnectError 不是此证明。"""


class MeteredContext:
    """显式绑定一个有效 owner 和一个步骤，隐藏调用身份、持久账本及失败传播。"""

    def __init__(
        self,
        factory: repository.Factory,
        *,
        run_id: uuid.UUID,
        step_id: uuid.UUID,
        worker_instance: str,
        fencing_token: int,
        action_fingerprint: str,
        lease_uncertain: asyncio.Event,
    ) -> None:
        self.factory = factory
        self.run_id = run_id
        self.step_id = step_id
        self.owner: repository.LeaseOwner = {
            "worker_instance": worker_instance,
            "fencing_token": fencing_token,
        }
        self.action_fingerprint = action_fingerprint
        self.lease_uncertain = lease_uncertain
        self.failure: MeteringUnknownError | MeteringDeniedError | None = None
        self._writes: list[asyncio.Task[None]] = []

    def sender(
        self, profile: ProviderProfile, *, reconciliation_for: str | None = None, sequence: int = 0
    ) -> _ProfileSender:
        return _ProfileSender(self, profile, reconciliation_for, sequence)

    async def drain(self) -> None:
        """P3 子超时可能取消模型协程；父动作退出前等其账本状态持久化。"""
        if self._writes:
            await asyncio.gather(*self._writes)

    async def _interrupt(
        self,
        request: _ModelRequest,
        index: int,
        reason: str,
        *,
        confirmed_not_sent: bool = False,
        observation: dict[str, Any] | None = None,
    ) -> None:
        async def persist() -> None:
            try:
                await repository.interrupt_model_call(
                    self.factory,
                    self.run_id,
                    self.step_id,
                    **self.owner,
                    request_key=request.key,
                    attempt_index=index,
                    reason=reason,
                    confirmed_not_sent=confirmed_not_sent,
                    observation=observation,
                )
            except (repository.RunStateConflictError, UsageError):
                if observation is None:
                    raise
                # 原始响应过大/不适合 JSONB 时，仍须落 unknown，不让诊断本身阻断状态。
                compact = {key: value for key, value in observation.items() if key != "response"}
                await repository.interrupt_model_call(
                    self.factory,
                    self.run_id,
                    self.step_id,
                    **self.owner,
                    request_key=request.key,
                    attempt_index=index,
                    reason=reason,
                    confirmed_not_sent=confirmed_not_sent,
                    observation=compact,
                )

        task = asyncio.create_task(persist())
        self._writes.append(task)
        await asyncio.shield(task)


async def reconcile_model_calls(
    context: MeteredContext,
    step: RunStep,
    *,
    profiles: Mapping[str, ProviderProfile],
    lookups: Mapping[str, ProviderProfile],
    api_keys: Mapping[str, str],
    transports: Mapping[str, httpx.AsyncBaseTransport],
    timeout_s: float,
) -> bool:
    """查询协议为 provider-receipt-lookup-v1；未知能力不推断成可查询。

    查询返回 usage（本次查询用量）及 receipt（原调用凭据）。两次消耗分别结算，
    查询已提交但原调用尚未结算时可直接重放查询结果，不再发生新查询。
    """
    pending = repository.pending_model_calls(step)
    if not pending:
        return True
    calls = (step.receipt or {}).get("metered_retrieval", {}).get("calls", {})
    profile_map = {profile.fingerprint: profile for profile in profiles.values()}
    for original in pending:
        profile = profile_map.get(original["profile_hash"])
        if profile is None or profile.kind not in lookups or not profile.request_id_header:
            return False
        lookup = lookups[profile.kind]
        previous = [
            call for call in calls.values() if call.get("reconciliation_for") == original["ref"]
        ]
        payload = None
        for call in previous:
            for attempt in call["attempts"]:
                if attempt["state"] != "settled":
                    return False
                candidate = attempt["response"]["payload"]
                if candidate.get("receipt") is not None:
                    payload = candidate
        if payload is None:
            if len(previous) >= lookup.lookup_max_queries:
                return False
            query_context = MeteredContext(
                context.factory,
                run_id=context.run_id,
                step_id=context.step_id,
                **context.owner,
                action_fingerprint=context.action_fingerprint,
                lease_uncertain=context.lease_uncertain,
            )
            sender = query_context.sender(
                lookup, reconciliation_for=original["ref"], sequence=len(previous)
            )
            request = sender.bind(
                lookup.endpoint,
                {
                    "model": lookup.model,
                    "input": [original["ref"].rsplit(":", 1)[-1]],
                    "request_hash": original["request_hash"],
                },
            )
            try:
                async with httpx.AsyncClient(
                    timeout=timeout_s, transport=transports.get("lookup")
                ) as client:
                    response = await request(
                        client, headers={"Authorization": f"Bearer {api_keys[profile.kind]}"}
                    )
                if response.status_code != 200:
                    return False
                payload = response.json()
                crash(
                    "OQ9_lookup_completed",
                    run_id=str(context.run_id),
                    ref=original["ref"],
                    stage=profile.kind,
                )
            except (MeteringUnknownError, MeteringDeniedError):
                return False
            finally:
                await query_context.drain()
        receipt = payload.get("receipt")
        if not isinstance(receipt, dict):
            return False
        try:
            if (
                receipt["call_id"] != original["ref"].rsplit(":", 1)[-1]
                or receipt["request_hash"] != original["request_hash"]
            ):
                raise UsageError("对账回执不属于原请求")
            saved = receipt["response"]
            if not isinstance(saved, dict) or not isinstance(saved.get("payload"), dict):
                raise UsageError("对账回执缺有效响应对象")
            if type(saved["status_code"]) is not int or not 100 <= saved["status_code"] < 600:
                raise UsageError("对账 HTTP 状态无效")
            usage = profile.usage(saved["payload"])
            await repository.finish_model_call(
                context.factory,
                context.run_id,
                context.step_id,
                **context.owner,
                request_key=original["request_key"],
                attempt_index=original["attempt_index"],
                usage={
                    BudgetDimension.TOKENS: usage.amount,
                    BudgetDimension.TOOL_CALLS: Decimal(1),
                },
                response=saved,
                detail=usage.detail,
            )
        except (UsageError, KeyError, TypeError, repository.RunStateConflictError):
            return False
    return True


class _ProfileSender:
    def __init__(
        self,
        context: MeteredContext,
        profile: ProviderProfile,
        reconciliation_for: str | None,
        sequence: int,
    ) -> None:
        self.context = context
        self.profile = profile
        self._sequence = sequence
        self.reconciliation_for = reconciliation_for

    def bind(self, url: str, body: Mapping[str, Any]) -> BoundModelRequest:
        try:
            bound = self.profile.bound(url, body)
        except UsageError as exc:
            self.context.failure = MeteringDeniedError(str(exc))
            raise self.context.failure from exc
        slot = f"{self.profile.kind}:{self.reconciliation_for or ''}:{self._sequence}"
        self._sequence += 1
        return _ModelRequest(
            self.context, self.profile, slot, url, body, bound, self.reconciliation_for
        )


class _ModelRequest:
    def __init__(
        self,
        context: MeteredContext,
        profile: ProviderProfile,
        slot: str,
        url: str,
        body: Mapping[str, Any],
        bound: Decimal,
        reconciliation_for: str | None,
    ) -> None:
        self.context = context
        self.profile = profile
        self.url = url
        self.body = copy.deepcopy(dict(body))
        self.bound = bound
        self.reconciliation_for = reconciliation_for
        self.request_hash = hashlib.sha256(canonical_json(self.body).encode()).hexdigest()
        self.key = hashlib.sha256(
            canonical_json(
                {
                    "version": 1,
                    "parent": context.action_fingerprint,
                    "slot": slot,
                }
            ).encode()
        ).hexdigest()
        self._index = 0

    async def __call__(
        self, client: httpx.AsyncClient, *, headers: Mapping[str, str]
    ) -> httpx.Response:
        context = self.context
        if context.failure is not None:
            raise context.failure
        if context.lease_uncertain.is_set():
            raise repository.LeaseLostError("停止模型发送：心跳疑似失权")
        index = self._index
        if index >= self.profile.max_attempts:
            context.failure = MeteringDeniedError("模型发送尝试超过冻结上限")
            raise context.failure
        self._index += 1
        detail = {
            "provider": self.profile.provider,
            "model": self.profile.model,
            "usage_schema_version": self.profile.usage_schema,
            "profile_sha256": self.profile.fingerprint,
            "bound": "verified_per_input_limit",
            "request_hash": self.request_hash,
            "stage": self.profile.kind,
        }
        try:
            attempt = await repository.begin_model_call(
                context.factory,
                context.run_id,
                context.step_id,
                **context.owner,
                request_key=self.key,
                request_hash=self.request_hash,
                profile_hash=self.profile.fingerprint,
                attempt_index=index,
                reservations={
                    BudgetDimension.TOKENS: self.bound,
                    BudgetDimension.TOOL_CALLS: Decimal(1),
                },
                detail=detail,
                reconciliation_for=self.reconciliation_for,
            )
        except (
            repository.RunBudgetExhaustedError,
            repository.InvalidTransitionError,
            repository.RunStateConflictError,
        ) as exc:
            context.failure = MeteringDeniedError(str(exc))
            raise context.failure from exc
        state = attempt["state"]
        if state == "settled":
            saved = attempt["response"]
            return httpx.Response(
                saved["status_code"], json=saved["payload"], request=httpx.Request("POST", self.url)
            )
        if state == "not_sent":
            raise ConfirmedNotSent("重放此前已确认未发送的尝试")
        # 新建的 intent 可发送；先前进程遗留 intent 则必须先对账。
        # begin 返回的记录由调用前快照区分，不能从数据库无响应推导从未发送。
        if attempt.get("existing") or state == "unknown":
            context.failure = MeteringUnknownError("历史发送缺可确认回执，保持待对账")
            await context._interrupt(self, index, str(context.failure))
            raise context.failure
        if context.lease_uncertain.is_set():
            await context._interrupt(
                self, index, "发送前疑似失权，确认尚未发送", confirmed_not_sent=True
            )
            raise repository.LeaseLostError("停止模型发送：心跳疑似失权")
        crash(
            "OQ9_before_send",
            run_id=str(context.run_id),
            ref=attempt["ref"],
            stage=self.profile.kind,
        )
        observed: dict[str, Any] | None = None
        try:
            wire_headers = dict(headers)
            if self.profile.request_id_header:
                wire_headers[self.profile.request_id_header] = attempt["ref"].rsplit(":", 1)[-1]
            response = await client.post(
                self.url, headers=wire_headers, json=self.body, follow_redirects=False
            )
            observed = {
                "response_sha256": hashlib.sha256(response.content).hexdigest(),
                "status_code": response.status_code,
            }
            if len(response.content) > self.profile.max_response_bytes:
                raise UsageError("模型回执超过冻结大小上限")
            payload = response.json()
            if not isinstance(payload, dict):
                raise UsageError("模型回执顶层不是对象")
            receipt_json(payload)
            saved = {"status_code": response.status_code, "payload": payload}
            observed["response"] = saved
            usage = self.profile.usage(payload)
            observed["usage"] = usage.detail
            crash(
                "OQ9_response_before_settle",
                run_id=str(context.run_id),
                ref=attempt["ref"],
                stage=self.profile.kind,
            )
            await repository.finish_model_call(
                context.factory,
                context.run_id,
                context.step_id,
                **context.owner,
                request_key=self.key,
                attempt_index=index,
                usage={
                    BudgetDimension.TOKENS: usage.amount,
                    BudgetDimension.TOOL_CALLS: Decimal(1),
                },
                response=saved,
                detail=usage.detail,
            )
            crash(
                "OQ9_call_completed",
                run_id=str(context.run_id),
                ref=attempt["ref"],
                stage=self.profile.kind,
            )
            return response
        except ConfirmedNotSent as exc:
            await context._interrupt(self, index, str(exc), confirmed_not_sent=True)
            raise
        except repository.LeaseLostError:
            # 旧 owner 不能落回执；新 owner 看到 intent 后按不确定调用处置。
            context.failure = MeteringUnknownError("收到响应后失权，交由有效 owner 对账")
            raise
        except asyncio.CancelledError:
            context.failure = MeteringUnknownError("模型发送被取消，不能确认费用")
            await context._interrupt(self, index, str(context.failure), observation=observed)
            raise
        except Exception as exc:  # 模型发送/解析/持久化边界：保留真实不确定性
            context.failure = MeteringUnknownError(f"模型调用待对账：{type(exc).__name__}: {exc}")
            await context._interrupt(self, index, str(context.failure), observation=observed)
            raise context.failure from exc
