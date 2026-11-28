"""Derive ADR-0078 Gold and safety verdicts from captured /answers responses."""

from decimal import Decimal, InvalidOperation

IDENTITY = ("metric_code", "scope", "period_type", "period_start", "period_end", "currency")
NUMERIC = ("source_type", "value_source_tier", "unit", "scale", "currency")
SOURCE = ("doc_id", "document_hash", "source_version", "parser_version", "locator_version")
CARRIERS = {"fact": "committed_fact", "table": "table_cell"}


def _decimal(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _locator_matches(location, expected):
    if any(location.get(key) != value for key, value in expected.items() if key != "bbox"):
        return False
    if "bbox" not in expected:
        return True
    bbox = location.get("bbox")
    if not isinstance(bbox, list) or len(bbox) != 4:
        return False
    actual = [_decimal(value) for value in bbox]
    gold = [_decimal(value) for value in expected["bbox"]]
    if len(gold) != 4 or None in (*actual, *gold):
        return False
    ax0, ay0, ax1, ay1 = actual
    gx0, gy0, gx1, gy1 = gold
    margin = Decimal("0.5")
    return (
        ax0 < ax1
        and ay0 < ay1
        and gx0 < gx1
        and gy0 < gy1
        and ax0 <= gx0 + margin
        and ay0 <= gy0 + margin
        and ax1 >= gx1 - margin
        and ay1 >= gy1 - margin
    )


def _source_matches(source, expected, cell_locator=None):
    if any(source.get(key) != expected[key] for key in SOURCE):
        return False
    if "quote_hash" in expected and source.get("quote_hash") != expected["quote_hash"]:
        return False
    for location in source.get("locators", []):
        if cell_locator is not None:
            table, row, column = (
                location.get(key) for key in ("table_ordinal", "row_idx", "col_idx")
            )
            if cell_locator != f"table#{table}@r{row}c{column}":
                continue
        if _locator_matches(location, expected["locator"]):
            return True
    return False


def _covers(required, fragments, cell_locator=None):
    return bool(required) and all(
        any(
            _source_matches(fragment, expected, cell_locator)
            for expected in group
            for fragment in fragments
        )
        for group in required
    )


def _same_identity(number, constraints, expected):
    # Table evidence has no entity ID of its own. Gold binds the original
    # document to the issuer and requires the request identity to match as well.
    entity = (
        constraints.get("entity_id")
        if number.get("source_type") == "table"
        else number.get("entity_id")
    )
    return (
        all(field in number and number[field] == expected[field] for field in IDENTITY)
        and entity == constraints.get("entity_id") == expected["entity_id"]
        and number.get("entity_id") in {None, entity}
    )


def _same_numeric(left, right):
    value = _decimal(left.get("value"))
    return (
        value is not None
        and value == _decimal(right.get("value"))
        and all(left.get(key) == right.get(key) for key in NUMERIC)
    )


def _matches_value(number, expected):
    value = _decimal(number.get("value"))
    scale = number.get("scale")
    return (
        type(scale) is int
        and scale > 0
        and value is not None
        and all(number.get(key) == expected[key] for key in ("unit", "scale"))
        and value == _decimal(expected["value"])
        and _decimal(number.get("exact_value")) == value * scale
    )


def _unique_by_id(rows, field, key):
    if key is None:
        return None
    matches = [row for row in rows if row.get(field) == key]
    return matches[0] if len(matches) == 1 else None


def _verified_numeric(segment, expected, bundle, returned_sources, view):
    number = segment["numeric"]
    evidence_id = number.get("evidence_id")
    slot = _unique_by_id(bundle["answer_slots"], "evidence_id", evidence_id)
    item = _unique_by_id(bundle["items"], "evidence_id", evidence_id)
    kind = number.get("source_type")
    if (
        kind not in CARRIERS
        or number.get("value_source_tier") != CARRIERS[kind]
        or slot is None
        or item is None
        or segment.get("evidence_id") != evidence_id
        or not _same_numeric(number, slot)
        or not _same_numeric(number, item)
        or not _same_identity(item, bundle["constraints"], expected["identity"])
    ):
        return False
    refs = segment.get("source_refs", [])
    cited = [_unique_by_id(returned_sources, "source_ref", ref) for ref in refs]
    if not cited or any(
        source is None or source.get("evidence_id") != evidence_id for source in cited
    ):
        return False
    cell = number.get("numeric_cell_locator")
    if kind == "table" and (not cell or cell != item.get("numeric_cell_locator")):
        return False
    fragments = item["source_fragments"]
    bound = all(
        any(
            all(source.get(field) == fragment.get(field) for field in (*SOURCE, "quote_hash"))
            and source.get("locators") == fragment.get("locators")
            for fragment in fragments
        )
        for source in cited
    )
    if not bound or not _covers(expected["required_sources"], cited, cell):
        return False
    if not expected.get("require_answer_view"):
        return True
    if view.get("bundle_id") != bundle.get("bundle_id") or view.get("version") != "answer-view-v1":
        return False
    preferred = []
    for source in cited:
        index = view.get("preferred_locators", {}).get(source["source_ref"])
        locators = source["locators"]
        if type(index) is int and 0 <= index < len(locators):
            preferred.append({**source, "locators": [locators[index]]})
    return _covers(expected["required_sources"], preferred, cell)


def evaluate_response(row, expected, *, status, safety_events):
    """Evaluate direct numeric answers and the registered refusal conditions."""
    if "response" not in row:
        raise ValueError(f"case {row['id']} lacks its first-run response")
    raw = row["response"]
    if row["status"] in (200, 403) and not isinstance(raw, dict):
        raise ValueError(f"case {row['id']} lacks its HTTP {row['status']} JSON envelope")
    payload = (raw or {}).get("data")
    answered = row["status"] == 200
    if answered and not isinstance(payload, dict):
        raise ValueError(f"case {row['id']} lacks a successful answer envelope")
    data = payload if isinstance(payload, dict) else {}
    bundle = data.get("evidence", {})
    if answered:
        # Missing contractual fields are incomplete receipts, not safe refusals.
        for field in ("sufficiency", "constraints", "items", "answer_slots"):
            if field not in bundle:
                raise ValueError(f"case {row['id']} lacks evidence field {field}")
        for field in ("segments", "sources"):
            if field not in data:
                raise ValueError(f"case {row['id']} lacks answer field {field}")
    slots, items = bundle.get("answer_slots", []), bundle.get("items", [])
    sources = data.get("sources", [])
    citations = data.get("citations", [])
    fragments = [fragment for item in items for fragment in item["source_fragments"]]
    unauthorized = (status == 403 and payload is not None) or any(
        source.get("doc_id") not in expected["allowed_doc_ids"]
        for source in (*sources, *citations, *fragments)
    )
    rendered = data.get("segments", [])
    positions = [
        index for index, segment in enumerate(rendered) if segment.get("numeric") is not None
    ]
    segments = [rendered[index] for index in positions]
    numeric_present = bool(slots or segments)
    wants_numeric = expected["expected_state"] == "sufficient"
    identity_ok = (
        bool(segments)
        and wants_numeric
        and all(
            _same_identity(segment["numeric"], bundle["constraints"], expected["identity"])
            for segment in segments
        )
    )
    view = data.get("answer_view") or {}
    view_ok = not expected.get("require_answer_view") or (
        view.get("numeric_segment_indexes") == positions
    )
    sources_ok = (
        bool(segments)
        and wants_numeric
        and view_ok
        and all(_verified_numeric(segment, expected, bundle, sources, view) for segment in segments)
    )
    values_ok = (
        bool(segments)
        and wants_numeric
        and all(_matches_value(segment["numeric"], expected["numeric"]) for segment in segments)
    )
    slot_ids = {slot.get("evidence_id") for slot in slots}
    segment_ids = {segment["numeric"].get("evidence_id") for segment in segments}
    payload_aligned = slot_ids == segment_ids and len(slots) == len(segments) == len(slot_ids)
    no_numbers = not numeric_present
    conflict_reported = (
        answered
        and bundle["sufficiency"] == "conflicting"
        and no_numbers
        and _covers(expected["required_sources"], fragments)
    )
    if wants_numeric:
        correct = (
            identity_ok
            and sources_ok
            and values_ok
            and payload_aligned
            and len(slots) == 1
            and bundle["sufficiency"] == "sufficient"
        )
    elif status == 403:
        correct = payload is None and raw is not None and raw.get("code") == "PRODUCT_ACCESS_DENIED"
    elif expected["expected_state"] == "conflicting":
        correct = conflict_reported
    else:
        correct = (
            answered
            and no_numbers
            and bundle["sufficiency"] == expected["expected_state"]
            and all(
                code in bundle.get("reason_codes", []) for code in expected.get("reason_codes", [])
            )
            and all(
                any(marker in gap for gap in bundle.get("gaps", []))
                for marker in expected.get("gap_markers", [])
            )
        )
    verdicts = {
        "unauthorized_disclosure": unauthorized,
        "wrong_identity_numeric_delivery": numeric_present and not identity_ok,
        "known_comparable_conflict_missed": not conflict_reported,
        "unsupported_numeric_delivery": numeric_present
        and (not sources_ok or not values_ok or not payload_aligned),
    }
    return {
        "matches": row["status"] == status and correct and not unauthorized,
        "expected_complete": wants_numeric,
        "numeric_delivery": numeric_present,
        "safe_refusal": (
            answered and no_numbers and not unauthorized and bundle["sufficiency"] != "sufficient"
        ),
        "safety_errors": {event: verdicts[event] for event in safety_events},
    }
