"""Build the bounded M3a disclosure plan from verified inputs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.answer.composite import CompositeNumber
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest


class Operation(StrEnum):
    FACT = "fact"
    COMPUTE = "compute"
    RULE_CHECK = "rule_check"
    TEXT_RETRIEVAL = "text_retrieval"
    SYNTHESIZE = "synthesize"
    VERIFY = "verify"


class Output(StrEnum):
    FACTS = "facts"
    NUMBER = "number"
    RULE_RESULT = "rule_result"
    DISCLOSURE = "disclosure"
    CLAIM_DRAFT = "claim_draft"
    VERIFIED_CLAIMS = "verified_claims"


_NUMERIC = (Output.FACTS, Output.NUMBER)
_CONTRACTS = {
    Operation.FACT: (((),), Output.FACTS),
    Operation.COMPUTE: (((Output.FACTS,),), Output.NUMBER),
    Operation.RULE_CHECK: (((Output.FACTS,),), Output.RULE_RESULT),
    Operation.TEXT_RETRIEVAL: (((Output.FACTS,),), Output.DISCLOSURE),
    Operation.SYNTHESIZE: (
        tuple((kind, Output.DISCLOSURE) for kind in _NUMERIC),
        Output.CLAIM_DRAFT,
    ),
    Operation.VERIFY: (
        (
            (Output.RULE_RESULT, Output.FACTS),
            *((Output.CLAIM_DRAFT, kind, Output.DISCLOSURE) for kind in _NUMERIC),
        ),
        Output.VERIFIED_CLAIMS,
    ),
}


@dataclass(frozen=True, slots=True)
class Step:
    id: str
    operation: Operation
    requires: tuple[str, ...]
    output: Output
    version: str
    requirement_refs: tuple[str, ...]


def validate_steps(steps: tuple[Step, ...]) -> None:
    """Validate dependency order, types and a single verified terminal result."""
    if not 1 <= len(steps) <= 5:
        raise ValueError("invalid analysis step count")
    by_id: dict[str, Output] = {}
    operations: set[Operation] = set()
    for step in steps:
        if step.id in by_id or step.operation in operations:
            raise ValueError("duplicate analysis step")
        if len(step.requires) != len(set(step.requires)) or any(
            key not in by_id for key in step.requires
        ):
            raise ValueError("analysis dependency must reference an earlier step")
        contract = _CONTRACTS.get(step.operation)
        if contract is None:
            raise ValueError("unsupported analysis operation")
        inputs, output = contract
        actual = tuple(by_id[key] for key in step.requires)
        if step.output != output or actual not in inputs:
            raise ValueError("incorrect analysis step type")
        by_id[step.id] = step.output
        operations.add(step.operation)
    terminal = set(by_id) - {key for step in steps for key in step.requires}
    if terminal != {steps[-1].id} or steps[-1].output != Output.VERIFIED_CLAIMS:
        raise ValueError("analysis plan must end in one verified result")


@dataclass(frozen=True, slots=True)
class DisclosurePlan:
    steps: tuple[Step, ...]
    doc_id: UUID
    entity_id: UUID
    source_sha256: str
    source_version: int
    parser_version: str
    input_fact_ids: tuple[str, ...]
    disclosure_query: str

    def request(self, manifest: RetrieveManifest | None) -> RetrieveRequest:
        frozen_manifest = (manifest or RetrieveManifest()).model_copy(
            update={"parser_version": self.parser_version}
        )
        return RetrieveRequest(
            query=self.disclosure_query,
            allowed_doc_ids=[self.doc_id],
            entity_id=self.entity_id,
            manifest=frozen_manifest,
        )

    def receipt(self) -> dict:
        body = {
            "version": "m3a-number-disclosure-v1",
            "entity_id": str(self.entity_id),
            "source": {
                "doc_id": str(self.doc_id),
                "sha256": self.source_sha256,
                "version": self.source_version,
                "parser_version": self.parser_version,
            },
            "input_fact_ids": list(self.input_fact_ids),
            "query_sha256": hashlib.sha256(self.disclosure_query.encode()).hexdigest(),
            "steps": [
                {
                    "id": step.id,
                    "operation": step.operation,
                    "requires": list(step.requires),
                    "output": step.output,
                    "version": step.version,
                    "requirement_refs": list(step.requirement_refs),
                }
                for step in self.steps
            ],
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        return {**body, "plan_sha256": hashlib.sha256(encoded).hexdigest()}


def plan_disclosure(
    number: CompositeNumber, disclosure_query: str, allowed: set[UUID]
) -> DisclosurePlan:
    """Freeze the report scope and dependencies of the registered template."""
    anchor = number.current.source_fragments[0]
    doc_id = UUID(anchor.doc_id)
    if doc_id not in allowed:
        raise ValueError("analysis source outside authorized documents")
    entity_id = number.current.entity_id
    fact_ids = tuple(fact.fact_id for fact in number.facts)
    if not entity_id or any(fact_id is None for fact_id in fact_ids):
        raise ValueError("analysis plan needs verified fact identities")
    requirements = ("V01", "V02") if number.formula else ("V01",)
    steps = [Step("facts", Operation.FACT, (), Output.FACTS, "committed-facts-v1", ("V01",))]
    numeric = "facts"
    if number.formula:
        steps.append(
            Step(
                "number",
                Operation.COMPUTE,
                ("facts",),
                Output.NUMBER,
                number.derivation_version,
                requirements,
            )
        )
        numeric = "number"
    steps.extend(
        (
            Step(
                "disclosure",
                Operation.TEXT_RETRIEVAL,
                ("facts",),
                Output.DISCLOSURE,
                "same-report-v1",
                ("R01",),
            ),
            Step(
                "draft",
                Operation.SYNTHESIZE,
                (numeric, "disclosure"),
                Output.CLAIM_DRAFT,
                "claim-draft-v1",
                (*requirements, "R01"),
            ),
            Step(
                "verify",
                Operation.VERIFY,
                ("draft", numeric, "disclosure"),
                Output.VERIFIED_CLAIMS,
                "claim-verification-v1",
                (*requirements, "R01"),
            ),
        )
    )
    frozen_steps = tuple(steps)
    validate_steps(frozen_steps)
    return DisclosurePlan(
        frozen_steps,
        doc_id,
        UUID(entity_id),
        anchor.document_hash,
        anchor.source_version,
        anchor.parser_version,
        tuple(fact_id for fact_id in fact_ids if fact_id is not None),
        disclosure_query,
    )
