"""Build the bounded M3a disclosure plan from verified inputs."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from typing import Literal
from uuid import UUID

from app.answer.composite import CompositeNumber
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest, SourceFragmentModel
from app.diligence.contracts import AnalysisPeriod
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY
from app.rag.models import QueryConstraints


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


class DisclosureAspect(StrEnum):
    TOPIC = "topic"
    RECOGNITION_TIMING = "recognition_timing"
    MEASUREMENT_METHOD = "measurement_method"
    APPLICABILITY = "applicability"
    ITEMIZED_DETAIL = "itemized_detail"
    ATTRIBUTED_REASON = "attributed_reason"


_CLASSIFICATION_REQUEST = re.compile(
    r"(?:算作|视为|认定为|构成|列为)(?P<explicit>[\u3400-\u9fff]{2,12}?)(?:的)?适用条件"
    r"|(?:如何|怎么)认定(?P<direct>[\u3400-\u9fff]{2,12})(?=[，,。！？?!；;]|$)"
)


def disclosure_classification_target(query: str) -> str | None:
    match = _CLASSIFICATION_REQUEST.search(query)
    return (match["explicit"] or match["direct"]) if match else None


_ASPECTS = {
    DisclosureAspect.RECOGNITION_TIMING: r"确认(?:时点|时间|时机)|何时确认|什么时候确认",
    DisclosureAspect.MEASUREMENT_METHOD: (
        r"计量(?:方法|方式|口径)|(?:如何|怎么|怎样)(?:初始)?计量"
        r"|(?:如何|怎么|怎样)(?:确定|估计)交易价格"
        r"|交易价格(?:是|应)?(?:如何|怎么|怎样)(?:确定|估计)"
        r"|(?:计入|纳入)交易价格[^。！？；，]{0,12}(?:什么|哪些|何种)(?:限制|约束|条件)"
    ),
    DisclosureAspect.APPLICABILITY: r"适用(?:条件|范围|[\u3400-\u9fff]{2,12}的条件)|在什么条件下",
    DisclosureAspect.ITEMIZED_DETAIL: r"逐(?:项|笔|个|合同)|各项明细",
    DisclosureAspect.ATTRIBUTED_REASON: r"为什么|为何|(?:增长|下降|变动|变化)(?:的)?原因",
}
_EVIDENCE_CUES = {
    DisclosureAspect.RECOGNITION_TIMING: re.compile(
        r"(?:收入|履约义务)[^。！？；]{0,16}时点"
        r"|时点[^。！？；]{0,16}(?:确认收入|履约义务)"
        r"|时段内[^。！？；]{0,16}履行"
        r"|控制权(?:转移|转让)|履约义务[^。！？；]{0,36}确认"
        r"|(?:验收|签收|实际交付)(?:完成|合格|通过)?(?:后|时)(?:即)?确认(?:销售|营业|服务)?收入"
    ),
    DisclosureAspect.MEASUREMENT_METHOD: re.compile(r"计量|交易价格|公允价值|完工进度|履约进度"),
    DisclosureAspect.APPLICABILITY: re.compile(r"适用|满足.*条件|除外|仅当|同时满足"),
    DisclosureAspect.ITEMIZED_DETAIL: re.compile(r"分项|明细|其中|分别为"),
    DisclosureAspect.ATTRIBUTED_REASON: re.compile(r"主要系|主要由于|主要原因|所致|变动原因"),
}


def has_disclosure_aspect_cue(aspect: DisclosureAspect, quote: str) -> bool:
    """Use lexical cues for candidate ordering and lookup only."""
    pattern = _EVIDENCE_CUES.get(aspect)
    return pattern is not None and pattern.search("".join(quote.split())) is not None


@dataclass(frozen=True, slots=True)
class DisclosureQuestion:
    query: str
    aspects: tuple[DisclosureAspect, ...]

    @classmethod
    def parse(cls, query: str) -> DisclosureQuestion:
        return cls(
            query,
            (
                DisclosureAspect.TOPIC,
                *(
                    aspect
                    for aspect, cue in _ASPECTS.items()
                    if re.search(cue, query)
                    or (
                        aspect is DisclosureAspect.APPLICABILITY
                        and disclosure_classification_target(query) is not None
                    )
                ),
            ),
        )


@dataclass(frozen=True, slots=True)
class JointQuestion:
    numeric_query: str
    disclosure: DisclosureQuestion


_CLAUSE_BOUNDARY = r"[。！？?!；;]"
_JOINT_QUERY = re.compile(
    rf"(?P<numeric>[^。！？?!；;\n]+?)"
    rf"(?:{_CLAUSE_BOUNDARY}\s*(?:(?:并|再)(?:请)?)?|[，,]\s*(?:并|再)(?:请)?)\s*"
    rf"(?P<disclosure>(?:同一份|同一|同份|该份?|本份?)(?:年报|报告)"
    rf"(?:中|里)?[^。！？?!；;\n]+){_CLAUSE_BOUNDARY}?"
)


def split_joint_question(query: str) -> JointQuestion | None:
    """Recognize one explicit same-report clause following a complete numeric clause."""
    match = _JOINT_QUERY.fullmatch(query.strip())
    if match is None:
        return None
    return JointQuestion(match["numeric"].strip(), DisclosureQuestion.parse(match["disclosure"]))


@dataclass(frozen=True, slots=True)
class ReportSource:
    doc_id: str
    sha256: str
    source_version: int
    parser_version: str
    locator_version: str

    @classmethod
    def from_fragment(cls, fragment: SourceFragmentModel) -> ReportSource:
        return cls(
            fragment.doc_id,
            fragment.document_hash,
            fragment.source_version,
            fragment.parser_version,
            fragment.locator_version,
        )


@dataclass(frozen=True, slots=True)
class NumericRequirement:
    requirement_ref: str
    kind: Literal["numeric_value", "calc_inputs"]
    entity_id: str | None
    metric_code: str | None
    scope: str | None
    currency: str | None
    period_type: str | None
    periods: tuple[tuple[str | None, str | None], ...]
    source_ids: tuple[str, ...]
    dependencies: tuple[str, ...]
    policy: str
    sources: tuple[ReportSource, ...] = ()


@dataclass(frozen=True, slots=True)
class DisclosureRequirement:
    requirement_ref: str
    entity_id: str
    doc_id: str
    source_sha256: str
    source_version: int
    parser_version: str
    locator_version: str
    topic_sha256: str
    aspects: tuple[DisclosureAspect, ...]
    dependencies: tuple[str, ...]
    policy: str
    kind: Literal["text_support"] = "text_support"
    activation: Literal["after_verified_numeric"] = "after_verified_numeric"

    @property
    def aspect_refs(self) -> tuple[str, ...]:
        return tuple(f"{self.requirement_ref}.{aspect.value}" for aspect in self.aspects)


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


def validate_requirements(
    steps: tuple[Step, ...],
    requirements: tuple[NumericRequirement | DisclosureRequirement, ...],
) -> None:
    """Enforce the dependency shape of the registered joint template."""
    calculated = any(step.operation is Operation.COMPUTE for step in steps)
    numeric_refs = ("V01", "V02") if calculated else ("V01",)
    if tuple(req.requirement_ref for req in requirements) != (*numeric_refs, "R01"):
        raise ValueError("analysis plan must retain every required evidence reference")
    for index, req in enumerate(requirements[:-1]):
        if (
            not isinstance(req, NumericRequirement)
            or req.kind != ("calc_inputs" if calculated and index == 0 else "numeric_value")
            or req.dependencies != (() if index == 0 else ("V01",))
            or len(req.periods) != (2 if calculated else 1)
            or not req.source_ids
            or not req.sources
            or set(req.source_ids) != {source.doc_id for source in req.sources}
        ):
            raise ValueError("invalid numeric requirement identity or dependencies")
    disclosure = requirements[-1]
    if (
        not isinstance(disclosure, DisclosureRequirement)
        or disclosure.dependencies != ("V01",)
        or disclosure.activation != "after_verified_numeric"
        or not disclosure.aspects
        or len(set(disclosure.aspects)) != len(disclosure.aspects)
        or not all(isinstance(aspect, DisclosureAspect) for aspect in disclosure.aspects)
    ):
        raise ValueError("invalid disclosure requirement or activation")
    facts = requirements[0]
    if (
        calculated
        and isinstance(facts, NumericRequirement)
        and requirements[1]
        != replace(
            facts,
            requirement_ref="V02",
            kind="numeric_value",
            dependencies=("V01",),
            policy=next(step.version for step in steps if step.operation is Operation.COMPUTE),
        )
    ):
        raise ValueError("calculation may only consume the frozen Fact inputs")
    if not isinstance(facts, NumericRequirement) or (
        disclosure.entity_id != facts.entity_id
        or ReportSource(
            disclosure.doc_id,
            disclosure.source_sha256,
            disclosure.source_version,
            disclosure.parser_version,
            disclosure.locator_version,
        )
        not in facts.sources
    ):
        raise ValueError("disclosure must use the frozen numeric report")
    expected = {
        Operation.FACT: ("V01",),
        Operation.COMPUTE: numeric_refs,
        Operation.TEXT_RETRIEVAL: ("R01",),
        Operation.SYNTHESIZE: (*numeric_refs, "R01"),
        Operation.VERIFY: (*numeric_refs, "R01"),
    }
    paths = {Operation.FACT, Operation.TEXT_RETRIEVAL, Operation.SYNTHESIZE, Operation.VERIFY}
    if calculated:
        paths.add(Operation.COMPUTE)
    if {step.operation for step in steps} != paths or any(
        step.requirement_refs != expected[step.operation] for step in steps
    ):
        raise ValueError("analysis steps do not cover the frozen requirements")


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
    requirements: tuple[NumericRequirement | DisclosureRequirement, ...]

    @property
    def disclosure_requirement(self) -> DisclosureRequirement:
        requirement = self.requirements[-1]
        if not isinstance(requirement, DisclosureRequirement):
            raise ValueError("analysis plan is missing its disclosure requirement")
        return requirement

    def __post_init__(self) -> None:
        validate_steps(self.steps)
        validate_requirements(self.steps, self.requirements)
        disclosure = self.requirements[-1]
        if not isinstance(disclosure, DisclosureRequirement) or (
            disclosure.doc_id,
            disclosure.entity_id,
            disclosure.source_sha256,
            disclosure.source_version,
            disclosure.parser_version,
            disclosure.topic_sha256,
        ) != (
            str(self.doc_id),
            str(self.entity_id),
            self.source_sha256,
            self.source_version,
            self.parser_version,
            hashlib.sha256(self.disclosure_query.encode()).hexdigest(),
        ):
            raise ValueError("disclosure requirement does not match the frozen report and topic")
        if disclosure.aspects != DisclosureQuestion.parse(self.disclosure_query).aspects:
            raise ValueError("disclosure requirements must retain all registered aspects")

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
            "version": "number-disclosure-plan-v2",
            "entity_id": str(self.entity_id),
            "source": {
                "doc_id": str(self.doc_id),
                "sha256": self.source_sha256,
                "version": self.source_version,
                "parser_version": self.parser_version,
            },
            "input_fact_ids": list(self.input_fact_ids),
            "query_sha256": hashlib.sha256(self.disclosure_query.encode()).hexdigest(),
            "requirements": [asdict(requirement) for requirement in self.requirements],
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


R06_INPUT_REFS = ("current_revenue", "prior_revenue", "current_cfo", "prior_cfo")
_R06_STEPS = (
    Step("facts", Operation.FACT, (), Output.FACTS, "committed-facts-v1", R06_INPUT_REFS),
    Step("rule", Operation.RULE_CHECK, ("facts",), Output.RULE_RESULT, "R06:2", ("R06",)),
    Step(
        "verify",
        Operation.VERIFY,
        ("rule", "facts"),
        Output.VERIFIED_CLAIMS,
        "r06-v1",
        (*R06_INPUT_REFS, "R06"),
    ),
)


@dataclass(frozen=True, slots=True)
class RuleFactInput:
    requirement_ref: str
    metric_code: str
    period: AnalysisPeriod
    source_column: Literal["current", "comparative"] | None = None


@dataclass(frozen=True, slots=True)
class R06Plan:
    constraints: QueryConstraints
    inputs: tuple[RuleFactInput, ...]
    policy_sha256: str

    def __post_init__(self) -> None:
        validate_steps(_R06_STEPS)
        if tuple(item.requirement_ref for item in self.inputs) != R06_INPUT_REFS:
            raise ValueError("R06 requires all four committed Fact inputs")
        first, previous, cash, previous_cash = self.inputs
        if (
            first.metric_code != previous.metric_code
            or cash.metric_code != "cfo_operating"
            or previous_cash.metric_code != "cfo_operating"
            or first.period != cash.period
            or previous.period != previous_cash.period
            or previous.period.end >= first.period.end
        ):
            raise ValueError("R06 inputs must retain both metrics and periods")

    def receipt(self) -> dict:
        body = {
            "version": "r06-evidence-plan-v2",
            "policy_sha256": self.policy_sha256,
            "steps": [asdict(step) for step in _R06_STEPS],
            "requirements": [
                {
                    "requirement_ref": requirement.requirement_ref,
                    "kind": "committed_fact",
                    "entity_id": str(self.constraints.entity_id)
                    if self.constraints.entity_id
                    else None,
                    "scope": self.constraints.scope,
                    "currency": self.constraints.currency,
                    "source_ids": sorted(map(str, self.constraints.allowed_doc_ids)),
                    "metric_code": requirement.metric_code,
                    "period": requirement.period.model_dump(mode="json"),
                    "dependencies": [],
                    **(
                        {"source_column": requirement.source_column}
                        if requirement.source_column is not None
                        else {}
                    ),
                }
                for requirement in self.inputs
            ]
            + [
                {
                    "requirement_ref": "R06",
                    "kind": "rule_check",
                    "dependencies": list(R06_INPUT_REFS),
                    "activation": "after_all_inputs_verified",
                }
            ],
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        return {**body, "plan_sha256": hashlib.sha256(encoded).hexdigest()}


def plan_r06(
    constraints: QueryConstraints,
    revenue_metric: str,
    current: AnalysisPeriod,
    prior: AnalysisPeriod,
    policy_sha256: str,
    *,
    same_report: bool = False,
) -> R06Plan:
    columns: tuple[Literal["current", "comparative"] | None, ...] = (
        ("current", "comparative", "current", "comparative") if same_report else (None,) * 4
    )
    return R06Plan(
        constraints,
        tuple(
            RuleFactInput(ref, metric, period, column)
            for ref, metric, period, column in zip(
                R06_INPUT_REFS,
                (revenue_metric, revenue_metric, "cfo_operating", "cfo_operating"),
                (current, prior, current, prior),
                columns,
                strict=True,
            )
        ),
        policy_sha256,
    )


def plan_disclosure(
    number: CompositeNumber, question: str | DisclosureQuestion, allowed: set[UUID]
) -> DisclosurePlan:
    """Freeze the report scope and dependencies of the registered template."""
    anchor = number.current.source_fragments[0]
    doc_id = UUID(anchor.doc_id)
    sources = tuple(
        dict.fromkeys(
            ReportSource.from_fragment(fragment)
            for fact in number.facts
            for fragment in fact.source_fragments
        )
    )
    if any(UUID(source.doc_id) not in allowed for source in sources):
        raise ValueError("analysis source outside authorized documents")
    entity_id = number.current.entity_id
    fact_ids = tuple(fact.fact_id for fact in number.facts)
    if not entity_id or any(fact_id is None for fact_id in fact_ids):
        raise ValueError("analysis plan needs verified fact identities")
    requirements = ("V01", "V02") if number.formula else ("V01",)
    topic = DisclosureQuestion.parse(question) if isinstance(question, str) else question
    current = number.current
    numeric_requirement = NumericRequirement(
        "V01",
        "calc_inputs" if number.formula else "numeric_value",
        entity_id,
        current.metric_code,
        current.scope,
        current.currency,
        current.period_type,
        tuple((fact.period_start, fact.period_end) for fact in number.facts),
        tuple(dict.fromkeys(source.doc_id for source in sources)),
        (),
        "committed-facts-v1",
        sources,
    )
    typed_requirements: list[NumericRequirement | DisclosureRequirement] = [numeric_requirement]
    steps = [Step("facts", Operation.FACT, (), Output.FACTS, "committed-facts-v1", ("V01",))]
    numeric = "facts"
    if number.formula:
        typed_requirements.append(
            replace(
                numeric_requirement,
                requirement_ref="V02",
                kind="numeric_value",
                dependencies=("V01",),
                policy=number.derivation_version,
            )
        )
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
    typed_requirements.append(
        DisclosureRequirement(
            "R01",
            entity_id,
            anchor.doc_id,
            anchor.document_hash,
            anchor.source_version,
            anchor.parser_version,
            anchor.locator_version,
            hashlib.sha256(topic.query.encode()).hexdigest(),
            topic.aspects,
            ("V01",),
            COMPOSITE_COVERAGE_POLICY,
        )
    )
    return DisclosurePlan(
        tuple(steps),
        doc_id,
        UUID(entity_id),
        anchor.document_hash,
        anchor.source_version,
        anchor.parser_version,
        tuple(fact_id for fact_id in fact_ids if fact_id is not None),
        topic.query,
        tuple(typed_requirements),
    )
