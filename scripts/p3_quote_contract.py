"""Task 3：校验既有 quote-norm-v1 的实现、规则与原文 golden，漂移即拒绝。"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from pydantic import Field, model_validator

from app.ingest import normalize
from app.rag import hydration
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import (
    Digest,
    StrictModel,
    Text,
    canonical_sha256,
    content_sha256,
    read_json,
)

DEFAULT_CONTRACT = ROOT / "docs/evaluation/p3/quote-normalization-v1.json"
DEFAULT_GOLDEN = ROOT / "backend/tests/fixtures/p3/quote-normalization-v1.json"
DEFAULT_CATALOG = ROOT / "backend/tests/fixtures/p3/match-source-v1.json"


class QuoteRules(StrictModel):
    normalization_version: Literal["quote-norm-v1"]
    operation_order: Literal["explicit-map_then-unicode-whitespace_then-strip"]
    character_map: dict[str, str]
    punctuation_pattern: Text
    punctuation_flags: int
    whitespace_pattern: Text
    whitespace_flags: int
    whitespace_codepoints: list[Text]
    collapse_to: Literal[" "]
    unicode_normalization: Literal["none"]
    lowercase: Literal[False]
    remove_punctuation: Literal[False]
    encoding: Literal["utf-8"]
    hash_algorithm: Literal["sha256-lowercase-hex"]
    function_sha256: dict[Text, Digest]


class QuoteContract(StrictModel):
    schema_version: Literal["p3-quote-contract-v1"]
    rules: QuoteRules
    rules_sha256: Digest
    golden_sha256: Digest

    @model_validator(mode="after")
    def rules_integrity(self) -> QuoteContract:
        if canonical_sha256(self.rules.model_dump(mode="json")) != self.rules_sha256:
            raise ValueError("引用规则 canonical SHA256 不一致")
        return self


class QuoteExample(StrictModel):
    case_id: Text
    origin: Literal["real_source", "boundary_variant"]
    source_unit_key: Digest | None
    raw_quote: str
    normalized_quote: str
    quote_sha256: Digest

    @model_validator(mode="after")
    def integrity(self) -> QuoteExample:
        if (self.origin == "real_source") != (self.source_unit_key is not None):
            raise ValueError("真实来源样例必须绑定原子来源，边界变体不得伪装成原文")
        if content_sha256(self.normalized_quote.encode("utf-8")) != self.quote_sha256:
            raise ValueError("golden 的规范化文本与 UTF-8 SHA256 不一致")
        return self


class QuoteGolden(StrictModel):
    schema_version: Literal["p3-quote-golden-v1"]
    normalization_version: Literal["quote-norm-v1"]
    source_catalog_sha256: Digest
    cases: list[QuoteExample] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_cases(self) -> QuoteGolden:
        if len({case.case_id for case in self.cases}) != len(self.cases):
            raise ValueError("引用 golden 样例 ID 重复")
        return self


def runtime_rules() -> QuoteRules:
    """摘要绑定 LF 源函数文本及显式依赖，不把数值解析的 NFKC 混入引用规范。"""
    if hydration.normalize_text is not normalize.normalize_text:
        raise ValueError("hydration 与 ingest 的引用归一化实现已分叉")
    if hydration.QUOTE_NORMALIZATION_VERSION != "quote-norm-v1":
        raise ValueError("运行时引用版本不属于已冻结 quote-norm-v1")
    functions = {
        "app.rag.hydration.normalize_quote": hydration.normalize_quote,
        "app.rag.hydration.quote_hash": hydration.quote_hash,
        "app.ingest.normalize.normalize_text": normalize.normalize_text,
    }
    return QuoteRules(
        normalization_version="quote-norm-v1",
        operation_order="explicit-map_then-unicode-whitespace_then-strip",
        character_map=dict(normalize._PUNCTUATION_MAP),
        punctuation_pattern=normalize._PUNCTUATION_RE.pattern,
        punctuation_flags=normalize._PUNCTUATION_RE.flags,
        whitespace_pattern=normalize._WHITESPACE_RE.pattern,
        whitespace_flags=normalize._WHITESPACE_RE.flags,
        whitespace_codepoints=[f"U+{i:04X}" for i in range(sys.maxunicode + 1) if chr(i).isspace()],
        collapse_to=" ",
        unicode_normalization="none",
        lowercase=False,
        remove_punctuation=False,
        encoding="utf-8",
        hash_algorithm="sha256-lowercase-hex",
        function_sha256={
            name: content_sha256(inspect.getsource(fn).replace("\r\n", "\n").encode("utf-8"))
            for name, fn in functions.items()
        },
    )


def verify_contract(
    contract: QuoteContract, golden_bytes: bytes, catalog: SourceCatalog
) -> dict[str, object]:
    if runtime_rules() != contract.rules:
        raise ValueError("quote-norm-v1 实现/字符映射/空白规则漂移；须版本化复核与重绑")
    if content_sha256(golden_bytes) != contract.golden_sha256:
        raise ValueError("引用 golden 字节摘要漂移")
    golden = QuoteGolden.model_validate(read_json(golden_bytes))
    if golden.source_catalog_sha256 != catalog.fingerprint:
        raise ValueError("引用 golden 未绑定冻结原文目录")
    index = {unit.key: unit for unit in catalog.units}
    for case in golden.cases:
        if case.origin == "real_source":
            unit = index.get(case.source_unit_key or "")
            if (
                unit is None
                or unit.quote != case.raw_quote
                or unit.quote_sha256 != case.quote_sha256
            ):
                raise ValueError("引用 golden 的原文/来源身份不一致")
        normalized = hydration.normalize_quote(case.raw_quote)
        if (
            normalized != case.normalized_quote
            or hydration.quote_hash(normalized) != case.quote_sha256
            or hydration.normalize_quote(normalized) != normalized
        ):
            raise ValueError("引用 golden 行为或幂等性漂移")
    return {
        "status": "quote_contract_verified",
        "normalization_version": hydration.QUOTE_NORMALIZATION_VERSION,
        "rules_sha256": contract.rules_sha256,
        "golden_sha256": contract.golden_sha256,
        "cases": len(golden.cases),
        "real_source_cases": sum(case.origin == "real_source" for case in golden.cases),
        "boundary_variants": sum(case.origin == "boundary_variant" for case in golden.cases),
        "character_map_entries": len(contract.rules.character_map),
        "unicode_whitespace_codepoints": len(contract.rules.whitespace_codepoints),
        "formal_acceptance": False,
    }


def load_frozen_contract(
    contract_path: Path = DEFAULT_CONTRACT,
    golden_path: Path = DEFAULT_GOLDEN,
    catalog_path: Path = DEFAULT_CATALOG,
) -> dict[str, object]:
    raw = contract_path.read_bytes()
    contract = QuoteContract.model_validate(read_json(raw))
    catalog = SourceCatalog.model_validate(read_json(catalog_path.read_bytes()))
    result = verify_contract(contract, golden_path.read_bytes(), catalog)
    result["contract_sha256"] = content_sha256(raw)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT)
    parser.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    args = parser.parse_args()
    try:
        result = load_frozen_contract(args.contract, args.golden, args.catalog)
        code = 0
    except (OSError, ValueError, TypeError) as exc:
        result = {
            "status": "invalid_quote_contract",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
        }
        code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
