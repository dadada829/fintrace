"""尽调模型请求的上下文组装、保护与审计。

本模块刻意把“能否压缩”与“压缩后质量”分开：

- 受保护区块（system、candidates、facts、citations、sources）从不改写；
- 只有显式标记为 `narrative` / `phase_summary` 且语义安全的区块，才做确定性
  去重/空白规整；含数字、否定、条件或范围词的叙述保持原文；
- 每个产物记录策略/模板版本、输入输出 hash、字节数与（可选）token 数、删除
  片段摘要与来源引用；token 计数器未注入时 `token_metrics_available=false`，
  不把字符数冒充 token；
- 当前 P5 归因请求经实际输入盘点为“无显式可压缩叙述”，因此本模块先交付
  组装/审计与可行性证据，不启用会改变 P5 发送体的在线压缩。

真正的 40% 压缩门与业务质量门仍需冻结 tokenizer 和正式数据后再验。
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    ContextAuditPage,
    ContextAuditView,
    ContextRemovedView,
)
from app.db.models.diligence import DiligenceArtifact
from app.db.models.runs import RunStep
from app.diligence import store
from app.diligence.online import attribution_request_body
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.gating.identity import Principal
from app.gating.run_access import load_run_for_view
from app.runs import repository as runs_repository
from app.runs.canonical import canonical_json

CONTEXT_POLICY_VERSION = "p7-context-v1"
COMPRESSION_POLICY_VERSION = "context-compression-v2"
CONTEXT_TEMPLATE_VERSION = "p5-attribution-context-v1"

_NEGATION_OR_CONDITION = re.compile(
    r"(?:\bnot\b|\bno\b|\bexcept\b|\bunless\b|\bif\b|\bsubject to\b|\bexcluding\b|"
    r"\bwithout\b|非|不|未|除|除非|如果|若|仅|限于)",
    re.IGNORECASE,
)


class TokenCounter(Protocol):
    """由调用方注入的真实 tokenizer；未注入时禁止用字符数替代。"""

    id: str
    version: str

    def count(self, text: str) -> int: ...


@dataclass(frozen=True)
class ContextPolicy:
    policy_version: str = CONTEXT_POLICY_VERSION
    template_version: str = CONTEXT_TEMPLATE_VERSION
    protected_kinds: frozenset[str] = frozenset(
        {"system", "task", "candidate", "facts", "citations", "sources"}
    )
    compressible_kinds: frozenset[str] = frozenset({"narrative", "phase_summary"})


@dataclass(frozen=True)
class ContextSection:
    item_id: str
    kind: str
    text: str
    protected: bool = False
    source_refs: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CompressedContext:
    """实际可发送的上下文与对应审计；调用方无需凭摘要重建输出。"""

    sections: tuple[ContextSection, ...]
    text: str
    audit: ContextAuditView


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _render(sections: list[ContextSection]) -> str:
    return canonical_json(
        [
            {
                "item_id": section.item_id,
                "kind": section.kind,
                "text": section.text,
                "source_refs": list(section.source_refs),
            }
            for section in sections
        ]
    )


def _reduction(before: int, after: int) -> str:
    if before <= 0:
        return "0.000000"
    ratio = (Decimal(before) - Decimal(after)) / Decimal(before)
    return format(ratio, ".6f")


def _semantics_safe(text: str) -> bool:
    """含数字/否定/条件/范围词的叙述不做压缩，宁可保留原文。"""
    return not bool(re.search(r"\d", text)) and not bool(_NEGATION_OR_CONDITION.search(text))


def _token_fields(
    before_text: str, after_text: str, counter: TokenCounter | None
) -> tuple[int | None, int | None, str | None, str | None, bool]:
    if counter is None:
        return None, None, None, None, False
    before = counter.count(before_text)
    after = before if before_text == after_text else counter.count(after_text)
    if any(type(value) is not int or value < 0 for value in (before, after)):
        raise ValidationError("token 计数器必须返回非负整数")
    return (
        before,
        after,
        counter.id,
        counter.version,
        True,
    )


def compress_context(
    sections: list[ContextSection],
    *,
    run_id: uuid.UUID,
    step_id: uuid.UUID | None,
    state_id: uuid.UUID | None = None,
    policy: ContextPolicy | None = None,
    counter: TokenCounter | None = None,
) -> CompressedContext:
    policy = policy or ContextPolicy(policy_version=COMPRESSION_POLICY_VERSION)
    notes: list[str] = []
    before_text = _render(sections)
    after_sections: list[ContextSection] = []
    removed: list[ContextRemovedView] = []
    protected_fields: list[str] = []
    seen_narrative: set[tuple[str, str, tuple[str, ...]]] = set()
    if len({section.item_id for section in sections}) != len(sections):
        raise ValidationError("上下文区块 item_id 必须唯一")

    for section in sections:
        is_protected = section.protected or section.kind in (
            ContextPolicy().protected_kinds | policy.protected_kinds
        )
        if is_protected:
            protected_fields.append(section.item_id)
            after_sections.append(section)
            continue
        if section.kind not in policy.compressible_kinds:
            protected_fields.append(section.item_id)
            after_sections.append(section)
            continue
        # 多行、缩进、Markdown 表格/代码的空白有结构意义，不能当普通叙述规整。
        structured = (
            "\n" in section.text
            or "\r" in section.text
            or section.text.startswith((" ", "\t"))
            or any(marker in section.text for marker in ("`", "|"))
        )
        if structured:
            protected_fields.append(section.item_id)
            after_sections.append(section)
            continue
        normalized = re.sub(r"[ \t]+", " ", section.text).strip()
        if not _semantics_safe(normalized):
            protected_fields.append(section.item_id)
            notes.append(f"区块 {section.item_id} 含数字/否定/条件，保留原文，不做语义压缩")
            after_sections.append(section)
            continue
        # 相同文字在不同来源或不同职责下不等价，不能跨来源删除证据关联。
        identity = (section.kind, normalized, section.source_refs)
        if identity in seen_narrative:
            removed.append(
                ContextRemovedView(
                    item_id=section.item_id,
                    digest=_digest(section.text),
                    chars=len(section.text),
                    source_refs=list(section.source_refs),
                )
            )
            notes.append(f"区块 {section.item_id} 与已保留叙述重复，已移除")
            continue
        seen_narrative.add(identity)
        if normalized != section.text:
            notes.append(f"区块 {section.item_id} 仅做空白规整")
        after_sections.append(
            ContextSection(
                item_id=section.item_id,
                kind=section.kind,
                text=normalized,
                protected=False,
                source_refs=section.source_refs,
            )
        )

    after_text = _render(after_sections)
    before_bytes = len(before_text.encode("utf-8"))
    after_bytes = len(after_text.encode("utf-8"))
    before_tokens, after_tokens, counter_id, counter_version, tokens_available = _token_fields(
        before_text, after_text, counter
    )
    fallback = (
        before_tokens is not None and after_tokens is not None and after_tokens > before_tokens
    )
    if fallback:
        after_sections = list(sections)
        after_text = before_text
        after_bytes = before_bytes
        after_tokens = before_tokens
        removed = []
        notes = ["压缩候选增加 token，已回退到完整原文"]
    status = "compressed" if after_bytes < before_bytes else "unchanged"
    if not tokens_available:
        notes.append("未注入模型 tokenizer；token 指标不可用，不以字符数冒充")
    if before_bytes == after_bytes:
        notes.append("完整输入未缩短，保留原文")
    audit = ContextAuditView(
        run_id=run_id,
        state_id=state_id,
        step_id=step_id,
        policy_version=policy.policy_version,
        template_version=policy.template_version,
        input_sha256=_digest(before_text),
        output_sha256=_digest(after_text),
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        before_tokens=before_tokens,
        after_tokens=after_tokens,
        token_counter_id=counter_id,
        token_counter_version=counter_version,
        token_metrics_available=tokens_available,
        reduction_ratio=_reduction(before_bytes, after_bytes),
        status="fallback" if fallback else status,
        protected_fields=protected_fields,
        removed=removed,
        notes=list(dict.fromkeys(notes)),
    )
    return CompressedContext(tuple(after_sections), after_text, audit)


def compress_sections(
    sections: list[ContextSection],
    *,
    run_id: uuid.UUID,
    step_id: uuid.UUID | None,
    state_id: uuid.UUID | None = None,
    policy: ContextPolicy | None = None,
    counter: TokenCounter | None = None,
) -> ContextAuditView:
    """兼容既有仅消费审计的调用；实际压缩输出使用 compress_context。"""
    return compress_context(
        sections,
        run_id=run_id,
        step_id=step_id,
        state_id=state_id,
        policy=policy,
        counter=counter,
    ).audit


def analyze_model_body(
    body: dict[str, Any],
    *,
    run_id: uuid.UUID,
    step_id: uuid.UUID | None = None,
    policy: ContextPolicy | None = None,
    counter: TokenCounter | None = None,
    extra_notes: list[str] | None = None,
) -> ContextAuditView:
    """分析一个完整 P5 模型请求；当前没有显式可压缩区块时保持原文。"""
    policy = policy or ContextPolicy()
    before_text = canonical_json(body)
    messages = body.get("messages")
    protected_fields = ["system"]
    if isinstance(messages, list):
        for index, message in enumerate(messages):
            if isinstance(message, dict) and message.get("role") == "user":
                protected_fields.append(f"messages[{index}].content")
    protected_fields.extend(["candidates", "sources"])
    before_tokens, after_tokens, counter_id, counter_version, tokens_available = _token_fields(
        before_text, before_text, counter
    )
    notes = [
        "完整 P5 归因请求没有显式的 narrative/phase_summary 区块，保持原文",
        *([] if extra_notes is None else extra_notes),
    ]
    if not tokens_available:
        notes.append("未注入模型 tokenizer；token 指标不可用，不以字符数冒充")
    return ContextAuditView(
        run_id=run_id,
        step_id=step_id,
        policy_version=policy.policy_version,
        template_version=policy.template_version,
        input_sha256=_digest(before_text),
        output_sha256=_digest(before_text),
        before_bytes=len(before_text.encode("utf-8")),
        after_bytes=len(before_text.encode("utf-8")),
        before_tokens=before_tokens,
        after_tokens=after_tokens,
        token_counter_id=counter_id,
        token_counter_version=counter_version,
        token_metrics_available=tokens_available,
        reduction_ratio="0.000000",
        status="unchanged",
        protected_fields=protected_fields,
        removed=[],
        notes=list(dict.fromkeys(notes)),
    )


def attribution_audit(
    *,
    run_id: uuid.UUID,
    step_id: uuid.UUID | None,
    inputs: Any,
    draft: Any,
    model: str | None = None,
    max_output_tokens: int | None = None,
    policy: ContextPolicy | None = None,
    counter: TokenCounter | None = None,
) -> ContextAuditView:
    """用与在线发送相同的构造器分析 P5 归因请求，不发送任何请求。"""
    settings = getattr(inputs, "attribution", None)
    selected_model = model or (settings.profile.model if settings is not None else "unknown")
    max_tokens = max_output_tokens or (settings.max_output_tokens if settings is not None else 1)
    candidates = {
        hypothesis.hypothesis_id: hypothesis.statement
        for hypothesis in draft.hypotheses
        if str(hypothesis.kind) == "cause"
    }
    sources = {
        uuid.uuid5(uuid.NAMESPACE_URL, "p5-source:" + source.sha256): source
        for source in [
            *(item.source for item in getattr(inputs, "disclosures", ())),
            *(
                evidence.source
                for revision in getattr(inputs, "evidence_revisions", ())
                for evidence in revision.evidence
            ),
        ]
    }
    body = attribution_request_body(
        model=selected_model,
        max_output_tokens=max_tokens,
        candidates=candidates,
        sources=sources,
    )
    notes = []
    if settings is None:
        notes.append("输入未冻结归因设置；仅分析候选/来源形状，不构成可发送请求")
    return analyze_model_body(
        body,
        run_id=run_id,
        step_id=step_id,
        policy=policy,
        counter=counter,
        extra_notes=notes,
    )


async def save_context_audit(
    session: AsyncSession,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    audit: ContextAuditView,
) -> DiligenceArtifact:
    if audit.run_id != run_id or audit.step_id != step_id:
        raise ValidationError("审计身份与 run/step 不一致")
    key = f"p7-context/{step_id}/{audit.policy_version}/{audit.input_sha256[:16]}"
    payload = {"audit": audit.model_dump(mode="json")}
    return await store.save_artifact(session, run_id, key, payload, step_id=step_id)


async def record_attribution_audit(
    factory: Any,
    *,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    body: dict[str, Any],
    policy_version: str,
    worker_instance: str,
    fencing_token: int,
    counter: TokenCounter | None = None,
) -> ContextAuditView:
    """在有效 lease 的写事务内保存发送前审计；失败时不返回、发送方不得继续。"""
    if not policy_version:
        raise ValidationError("上下文策略版本不能为空")
    policy = ContextPolicy(policy_version=policy_version)
    audit = analyze_model_body(body, run_id=run_id, step_id=step_id, policy=policy, counter=counter)
    async with factory() as session:
        await runs_repository.lock_run(
            session,
            run_id,
            worker_instance=worker_instance,
            fencing_token=fencing_token,
        )
        step = await session.get(RunStep, step_id)
        if step is None or step.run_id != run_id:
            raise NotFoundError("模型调用步骤不存在", details={"step_id": str(step_id)})
        await save_context_audit(session, run_id, step_id, audit)
        await session.commit()
    return audit


async def load_context_audits(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
) -> ContextAuditPage:
    await load_run_for_view(session, principal, run_id)
    rows = list(
        (
            await session.scalars(
                select(DiligenceArtifact)
                .where(
                    DiligenceArtifact.run_id == run_id,
                    DiligenceArtifact.business_key.like(f"p7-context/{step_id}/%"),
                )
                .order_by(DiligenceArtifact.business_key)
            )
        ).all()
    )
    items: list[ContextAuditView] = []
    for row in rows:
        payload = store.checked(row)
        raw = payload.get("audit") if isinstance(payload, dict) else None
        if not isinstance(raw, dict):
            raise RunStateConflictError("上下文审计产物缺少 audit 对象")
        items.append(ContextAuditView.model_validate(raw))
    if not items:
        raise NotFoundError(
            "该步骤没有上下文审计",
            details={"run_id": str(run_id), "step_id": str(step_id)},
        )
    return ContextAuditPage(run_id=run_id, step_id=step_id, items=items)


__all__ = [
    "COMPRESSION_POLICY_VERSION",
    "CONTEXT_POLICY_VERSION",
    "CONTEXT_TEMPLATE_VERSION",
    "CompressedContext",
    "ContextPolicy",
    "ContextSection",
    "TokenCounter",
    "analyze_model_body",
    "attribution_audit",
    "compress_context",
    "compress_sections",
    "load_context_audits",
    "record_attribution_audit",
    "save_context_audit",
]
