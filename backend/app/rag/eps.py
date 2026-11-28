"""Source-label and unit rules for basic and diluted earnings per share."""

import re

from app.facts.metric_dict import by_code, normalize_label

EPS_METRICS = frozenset({"basic_eps", "diluted_eps"})
EPS_PARENT_LABELS = frozenset(
    {
        "earnings per share",
        "net earnings per share",
        "net income per share",
        "earnings (loss) per share",
        "net income (loss) per share",
        "每股收益",
    }
)
_SHORT_LABELS = {"basic": "basic_eps", "diluted": "diluted_eps"}
_REVERSED_LABEL = re.compile(
    r"(?:total )?(?:earnings|net earnings|net income|earnings \(loss\)|net income \(loss\)) "
    r"per share\s*[-–—]\s*(basic|diluted)"
)
_EXCEPTION = re.compile(
    r"\b(?:except|excluding)\s+(?:for\s+)?"
    r"(?:(?:number of )?shares?(?: counts?| data| amounts)?\s+(?:and|or)\s+)?"
    r"per[- ]share(?:\s+(?:data|amounts|figures))?\b",
    re.I,
)
_STATEMENT_SCALE = re.compile(r"\bin\s+(?:thousands?|millions?|billions?)\b", re.I)
_OTHER_UNIT = re.compile(
    r"\b(?:cents?|pence|pennies)\b|per[- ]share\s+(?:(?:data|amounts)\s+)?"
    r"in\s+(?:thousands?|millions?|billions?)\b",
    re.I,
)


def short_eps_metric(label: str) -> str | None:
    return _SHORT_LABELS.get(normalize_label(label))


def eps_metric_for_label(label: str) -> str | None:
    normalized = normalize_label(label)
    if match := _REVERSED_LABEL.fullmatch(normalized):
        return _SHORT_LABELS[match[1]]
    for code in EPS_METRICS:
        metric = by_code(code)
        if metric is not None and normalized in metric.aliases:
            return code
    return None


def is_eps_unit_exception(text: str) -> bool:
    return bool(_STATEMENT_SCALE.search(text) and _EXCEPTION.search(text))


def has_other_eps_unit(text: str) -> bool:
    return bool(_OTHER_UNIT.search(text))
