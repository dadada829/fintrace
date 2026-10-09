"""Task 3 初次冻结构建器：只写新目录，不能覆盖已经冻结的 quote-norm-v1。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import canonical_sha256, content_sha256, read_json
from scripts.p3_quote_contract import (
    DEFAULT_CATALOG,
    QuoteContract,
    QuoteExample,
    QuoteGolden,
    runtime_rules,
    verify_contract,
)

# 明确预期值；边界变体不是新的真实财报样本，不用于宣称未见泛化成绩。
BOUNDARIES = (
    ("empty", "", ""),
    ("bom-only", "\ufeff", ""),
    ("whitespace-only", "\r\n\t ", ""),
    ("accounting-negative", "(133,050)", "(133,050)"),
    ("math-minus", "\u2212133,050", "-133,050"),
    ("percent", "12.5%", "12.5%"),
    ("period-comma-no-space", "September 27,2025", "September 27,2025"),
    ("case-preserved", "USD usd", "USD usd"),
    ("fullwidth-number", "１３３，０５０", "１３３，０５０"),
    ("fullwidth-parentheses", "（1,234）", "（1,234）"),
    ("composed", "Café", "Café"),
    ("decomposed", "Cafe\u0301", "Cafe\u0301"),
    ("zero-width-space", "133\u200b,050", "133\u200b,050"),
    ("non-joiner", "净\u200c利润", "净\u200c利润"),
    ("joiner", "净\u200d利润", "净\u200d利润"),
    ("word-joiner", "净\u2060利润", "净\u2060利润"),
    ("comparison", "ROA ≤ 1% / ROA > 0", "ROA ≤ 1% / ROA > 0"),
    ("line-breaks", "\r\nOperating\tincome \n133,050\u00a0", "Operating income 133,050"),
    ("embedded-bom", "13\ufeff3,050", "133,050"),
    ("compatibility", "①ﬁ", "①ﬁ"),
    ("decimal", "133,050.00", "133,050.00"),
)


def serialized(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build(output_dir: Path) -> dict[str, object]:
    paths = [output_dir / name for name in ("quote-contract.json", "quote-golden.json")]
    if any(path.exists() for path in paths):
        raise ValueError("拒绝覆盖已冻结引用契约；请使用新的输出目录并独立复核")
    catalog = SourceCatalog.model_validate(read_json(DEFAULT_CATALOG.read_bytes()))
    rules = runtime_rules()
    cases = [
        QuoteExample(
            case_id=f"source-{i:02}",
            origin="real_source",
            source_unit_key=unit.key,
            raw_quote=unit.quote,
            normalized_quote=unit.quote.strip(),
            quote_sha256=unit.quote_sha256,
        )
        for i, unit in enumerate(catalog.units, 1)
    ]
    # 这份真实目录只有首尾 NBSP 差异；逐字预期与源 hash 校验将拒绝不适用的源。
    for name, raw, expected in BOUNDARIES:
        cases.append(
            QuoteExample(
                case_id=name,
                origin="boundary_variant",
                source_unit_key=None,
                raw_quote=raw,
                normalized_quote=expected,
                quote_sha256=content_sha256(expected.encode()),
            )
        )
    for raw, expected in rules.character_map.items():
        value = "Operating" + expected + "income"
        cases.append(
            QuoteExample(
                case_id=f"map-U+{ord(raw):04X}",
                origin="boundary_variant",
                source_unit_key=None,
                raw_quote="Operating" + raw + "income",
                normalized_quote=value,
                quote_sha256=content_sha256(value.encode()),
            )
        )
    for codepoint in rules.whitespace_codepoints:
        raw = chr(int(codepoint[2:], 16))
        expected = "Operating income"
        cases.append(
            QuoteExample(
                case_id=f"whitespace-{codepoint}",
                origin="boundary_variant",
                source_unit_key=None,
                raw_quote=raw + "Operating" + raw * 2 + "income" + raw,
                normalized_quote=expected,
                quote_sha256=content_sha256(expected.encode()),
            )
        )
    golden = QuoteGolden(
        schema_version="p3-quote-golden-v1",
        normalization_version="quote-norm-v1",
        source_catalog_sha256=catalog.fingerprint,
        cases=cases,
    )
    golden_bytes = serialized(golden.model_dump(mode="json"))
    contract = QuoteContract(
        schema_version="p3-quote-contract-v1",
        rules=rules,
        rules_sha256=canonical_sha256(rules.model_dump(mode="json")),
        golden_sha256=content_sha256(golden_bytes),
    )
    result = verify_contract(contract, golden_bytes, catalog)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths[0].write_bytes(serialized(contract.model_dump(mode="json")))
    paths[1].write_bytes(golden_bytes)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir), ensure_ascii=False, indent=2))
