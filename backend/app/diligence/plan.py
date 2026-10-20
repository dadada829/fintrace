"""Server-owned eight State plan; evidence repairs only insert an immutable suffix."""

from uuid import UUID, uuid5

from app.diligence.inputs import DiligenceInputs
from app.workflow.domain import ActionSpec, Goal, Plan, StateSpec

OPERATION = "p5.local@2"
VERSION = "diligence-v2"
STAGES = ("sources", "facts", "equations", "peers", "screen", "evidence", "rank", "report")


def business_goal(inputs: DiligenceInputs) -> Goal:
    scope = inputs.target.snapshot.analysis
    return Goal(
        subject=str(scope.entity_id),
        periods=tuple(p.sha256 for p in scope.periods),
        peers=tuple(sorted({str(p.snapshot.snapshot.analysis.entity_id) for p in inputs.peers})),
        allowed_doc_ids=tuple(
            sorted(
                (
                    d.doc_id
                    for s in (inputs.target, *(p.snapshot for p in inputs.peers))
                    for d in s.snapshot.analysis.documents
                ),
                key=str,
            )
        ),
        parser_version="p5-frozen-input:" + inputs.sha256,
        manifest_sha256=inputs.sha256,
    )


def state(
    run_id: UUID,
    inputs: DiligenceInputs,
    stage: str,
    *,
    revision: int = 0,
    depends_on: tuple[UUID, ...] = (),
) -> StateSpec:
    label = f"p5/{stage}/{revision}"
    sid = uuid5(run_id, label)
    result = StateSpec(
        state_id=sid,
        kind="repair"
        if revision
        else "evidence"
        if stage in ("sources", "facts", "evidence")
        else "analysis",
        groups=(
            (
                ActionSpec(
                    action_id=uuid5(sid, "action"),
                    operation=OPERATION,
                    canonical_args={
                        "version": VERSION,
                        "input_sha256": inputs.sha256,
                        "stage": stage,
                        "revision": revision,
                    },
                ),
            ),
        ),
        depends_on=depends_on,
        progress_key=label,
    )
    if stage == "evidence":
        if revision >= len(inputs.evidence_revisions):
            raise ValueError("补证修订未在输入中冻结")
        retrieval = inputs.evidence_revisions[revision].retrieval_requests
        if retrieval:
            group = tuple(
                ActionSpec(
                    action_id=uuid5(sid, f"retrieve/{i}"),
                    operation="p3.retrieve@1",
                    canonical_args=q.request().model_dump(mode="json"),
                )
                for i, q in enumerate(retrieval)
            )
            result = result.model_copy(update={"groups": (group, *result.groups)})
    return result


def initial_plan(run_id: UUID, inputs: DiligenceInputs, *, extra_actions: int = 0) -> Plan:
    states: list[StateSpec] = []
    for stage in STAGES:
        states.append(
            state(run_id, inputs, stage, depends_on=(states[-1].state_id,) if states else ())
        )
        if stage == "screen" and inputs.attribution is not None:
            spec = states[-1]
            online = ActionSpec(
                action_id=uuid5(spec.state_id, "attribution"),
                operation="p5.attribute@1",
                canonical_args={
                    "input_sha256": inputs.sha256,
                    "version": "p5-controlled-attribution-v1",
                },
            )
            states[-1] = spec.model_copy(update={"groups": (*spec.groups, (online,))})
    inputs.resources.check("states", len(states) + inputs.resources.max_repairs)
    # Includes bootstrap and control transitions, plus the largest permitted repair suffix.
    inputs.resources.check(
        "actions",
        17
        + len(states)
        + 2 * inputs.resources.max_repairs
        + int(inputs.attribution is not None)
        + sum(len(r.retrieval_requests) for r in inputs.evidence_revisions)
        + extra_actions,
    )
    return Plan(states=tuple(states))


def repair_plan(run_id: UUID, inputs: DiligenceInputs, old: Plan, current: UUID) -> Plan:
    index = next(i for i, s in enumerate(old.states) if s.state_id == current)
    action = next(a for g in old.states[index].groups for a in g if a.operation == OPERATION)
    revision = int(action.canonical_args["revision"]) + 1
    inputs.resources.check("repairs", revision)
    repair = state(run_id, inputs, "evidence", revision=revision, depends_on=(current,))
    result = Plan(states=(*old.states[: index + 1], repair, *old.states[index + 1 :]))
    inputs.resources.check("states", len(result.states))
    return result
