"""交付承诺使用 P5 目录及规则结果；不复制财务公式或资格规则。"""

from datetime import date

from app.diligence.contracts import RuleOutcome
from app.diligence.inputs import DiligenceInputs
from app.rules.catalog import rule_catalog
from app.rules.engine import evaluate_rules

MODE = "financial-six-checks-v1"
REQUIRED = ("R01", "R02", "R03", "R04", "R06", "R09")
SCHEMA = "p5-diligence-inputs-v3"


def coverage(inputs: DiligenceInputs, target_end: date) -> dict:
    """只以目标期必需结果阻断；保留比较期及其他规则的实际结果。"""
    definitions = {definition.code: definition for definition in rule_catalog()}
    results = evaluate_rules(inputs)
    items = []
    for code in REQUIRED:
        definition = definitions[code]
        # 目录给出必需角色及期间类型，模式不维护另一份指标映射。
        kind = definition.inputs[0].period_kind
        matched = [
            r
            for r in results
            if r.code == code and r.period.end == target_end and r.period.kind == kind
        ]
        result = matched[0] if len(matched) == 1 else None
        assessed = result is not None and result.outcome in (
            RuleOutcome.CLEAR,
            RuleOutcome.TRIGGERED,
        )
        items.append(
            {
                "code": code,
                "title": definition.title,
                "required": True,
                "period_end": target_end.isoformat(),
                "deliverable": assessed,
                "roles": [role.model_dump(mode="json") for role in definition.inputs],
                "result": result.model_dump(mode="json") if result else None,
                "reason": result.reason if result else "missing_target_period",
            }
        )
    periods = inputs.target.snapshot.analysis.periods
    target_durations = [p for p in periods if p.kind == "duration" and p.end == target_end]
    # 财年起讫由批准的材料目录冻结；比较连续性仍由确定性引擎负责。
    target_period = target_durations[0] if len(target_durations) == 1 else None
    return {
        "mode": MODE,
        "schema_version": inputs.schema_version,
        "target_end": target_end.isoformat(),
        "required": items,
        "other_results": [
            r.model_dump(mode="json")
            for r in results
            if r.code not in REQUIRED or r.period.end != target_end
        ],
        "input_gaps": [gap.model_dump(mode="json") for gap in inputs.target.snapshot.gaps],
        "deliverable": inputs.schema_version == SCHEMA
        and target_period is not None
        and all(item["deliverable"] for item in items),
    }
