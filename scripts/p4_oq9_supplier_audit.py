"""零模型调用核查：保存固定官方公开页面、脱敏配置及不可执行的试跑草案。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import UTC, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.manager import ConfigManager
from app.runs.usage import receipt_json

SOURCES = {
    "pricing": "https://www.siliconflow.cn/pricing",
    "embedding": "https://docs.siliconflow.cn/docs/api/embeddings-post",
    "rerank": "https://docs.siliconflow.cn/docs/api/rerank-post",
    "finance": "https://docs.siliconflow.cn/docs/userguide/faqs/misc_finance",
    "rate-limits": "https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation",
    "errors": "https://docs.siliconflow.cn/docs/userguide/faqs/error-code",
    "terms": "https://docs.siliconflow.cn/docs/legals/terms-of-service",
    "release-notes": "https://docs.siliconflow.cn/docs/release-notes/overview",
}
MODELS = ("BAAI/bge-m3", "Qwen/Qwen3-Reranker-8B")
MAX_SOURCE_BYTES = 4 * 1024 * 1024


class _Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[str] = []
        self._parts: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._parts is not None:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._parts is not None:
            self.scripts.append("".join(self._parts))
            self._parts = None


def extract_prices(html: str) -> dict[str, dict[str, Any]]:
    """只解码官网 Next Flight JSON 数据，不执行 JS；页面形态变化即拒绝报价。"""
    parser = _Scripts()
    parser.feed(html)
    chunks = []
    for script in parser.scripts:
        match = re.fullmatch(r"self\.__next_f\.push\((.*)\)\s*;?", script.strip(), re.S)
        if match is not None:
            value = json.loads(match.group(1))
            if (
                isinstance(value, list)
                and len(value) == 2
                and value[0] == 1
                and isinstance(value[1], str)
            ):
                chunks.append(value[1])
    rows: dict[str, Any] = {}
    for line in "".join(chunks).splitlines():
        key, _, value = line.partition(":")
        try:
            decoded = json.loads(value)
        except ValueError:
            continue  # Flight 包含非 JSON 类型行；只接受下面精确匹配的模型对象。
        if key in rows and rows[key] != decoded:
            raise ValueError("官方页面包含冲突的 Flight 数据")
        rows[key] = decoded

    def resolve(value: Any, depth: int = 0) -> Any:
        if depth > 12:
            raise ValueError("官方价格引用过深或成环")
        if isinstance(value, str) and value.startswith("$"):
            if value[1:] not in rows:
                raise ValueError("官方价格引用缺失")
            return resolve(rows[value[1:]], depth + 1)
        if isinstance(value, list):
            return [resolve(item, depth + 1) for item in value]
        if isinstance(value, dict):
            return {key: resolve(item, depth + 1) for key, item in value.items()}
        return value

    result = {}
    for model in MODELS:
        matches = [
            row for row in rows.values() if isinstance(row, dict) and row.get("modelName") == model
        ]
        if len(matches) != 1:
            raise ValueError(f"官方价格模型缺失或不唯一：{model}")
        row = matches[0]
        if (
            row.get("currency") != "¥"
            or row.get("priceUnit") != "/ M Tokens"
            or row.get("status") != "normal"
        ):
            raise ValueError(f"官方模型计价单位、币种或可用状态变化：{model}")
        pricing = resolve(row.get("pricing"))
        if not isinstance(pricing, list) or len(pricing) != 2:
            raise ValueError("官方模型输入/输出价格结构变化")
        rates = {}
        for rate in pricing:
            if not isinstance(rate, dict) or rate.get("unitOfGood") != "/ M Tokens":
                raise ValueError("官方模型详细计价单位变化")
            specification = rate.get("specification")
            if specification not in ("prompt", "completion") or specification in rates:
                raise ValueError("官方模型计价类型缺失或重复")
            value = rate.get("price")
            if not isinstance(value, str):
                raise ValueError("官方模型价格必须是十进制字符串")
            amount = Decimal(value)
            if not amount.is_finite() or amount < 0:
                raise ValueError("官方模型价格非法")
            rates[specification] = str(amount)
        if set(rates) != {"prompt", "completion"} or row.get("price") != rates["prompt"]:
            raise ValueError("官方模型展示价格与详细价格不一致")
        result[model] = {
            "model": model,
            "currency": "CNY",
            "unit_tokens": 1_000_000,
            "input_price": rates["prompt"],
            "output_price": rates["completion"],
            "advertised_context_tokens": row.get("contextLen"),
            "hard_total_billable_bound_verified": False,
        }
    return result


def local_config(config: ConfigManager) -> dict[str, Any]:
    """不读取动态配置表，不输出密钥、DSN、角色或私有文档标识。"""
    return {
        "scope": "env+config.yaml; database dynamic overrides not loaded",
        "embedding": {
            "expected_endpoint_matches": config.embedding_base_url
            == "https://api.siliconflow.cn/v1",
            "expected_model_matches": config.embedding_model == MODELS[0],
            "credentials_present": bool(config.embedding_api_key),
            "configured_max_retries": config.file.embedding.max_retries,
        },
        "rerank": {
            "expected_endpoint_matches": config.rerank_base_url == "https://api.siliconflow.cn/v1",
            "expected_model_matches": config.rerank_model == MODELS[1],
            "credentials_present": bool(config.rerank_api_key),
            "configured_max_retries": config.file.rerank.max_retries,
        },
        "workflow_enabled": config.file.runs.workflow_enabled,
        "retrieval_manifest_configured": config.file.runs.retrieval_manifest_path is not None,
        "retrieval_readonly_dsn_present": bool(config.env.runs_retrieval_database_url),
        "protected_audit_dsn_present": bool(
            os.environ.get("FINTRACE_P3_PROTECTED_AUDIT_DATABASE_URL")
        ),
    }


def trial_proposal(prices: dict[str, dict[str, Any]]) -> dict[str, Any]:
    requests: list[tuple[str, str, dict[str, Any]]] = [
        ("embedding-single", "/embeddings", {"model": MODELS[0], "input": ["营业收入同比增长。"]}),
        (
            "embedding-batch",
            "/embeddings",
            {"model": MODELS[0], "input": ["经营现金流增加。", "研发费用增加。"]},
        ),
        (
            "rerank-single",
            "/rerank",
            {
                "model": MODELS[1],
                "query": "营业收入如何变化？",
                "documents": ["营业收入同比增长。"],
                "top_n": 1,
                "return_documents": False,
            },
        ),
        (
            "rerank-pair",
            "/rerank",
            {
                "model": MODELS[1],
                "query": "经营现金流如何变化？",
                "documents": ["经营现金流增加。", "研发费用增加。"],
                "top_n": 2,
                "return_documents": False,
            },
        ),
    ]
    # 仅是明确条件下的费用演算，不把公开 contextLen 升格为计费上界证据。
    assumed_bounds = {MODELS[0]: 8192, MODELS[1]: 32768}
    items = []
    conditional_cost = Decimal(0)
    for name, path, body in requests:
        inputs = body["input"] if path == "/embeddings" else body["documents"]
        count = len(inputs)
        model = body["model"]
        assumed_tokens = count * assumed_bounds[model]
        # 取输入/输出较高单价，条件包括无其他计费项/最低收费且总量上界成立。
        rate = max(Decimal(prices[model][field]) for field in ("input_price", "output_price"))
        cost = Decimal(assumed_tokens) * rate / Decimal(1_000_000)
        conditional_cost += cost
        items.append(
            {
                "name": name,
                "endpoint": "https://api.siliconflow.cn/v1" + path,
                "body": body,
                "body_sha256": hashlib.sha256(receipt_json(body).encode()).hexdigest(),
                "max_physical_attempts": 1,
                "conditional_tokens": assumed_tokens,
                "conditional_cost_cny": str(cost),
            }
        )
    return {
        "schema_version": "p4-supplier-trial-proposal-v1",
        "status": "blocked_not_executable",
        "is_runtime_manifest": False,
        "approval": "not_requested",
        "purpose": "供应商计量协议小样本；非 P3 质量或端到端验收",
        "sample_origin": "本脚本人工合成的公开普通句；不读取语料或评测库",
        "max_http_attempts": 4,
        "concurrency": 1,
        "max_retries": 0,
        "timeout_s": 30,
        "max_text_utf8_bytes": 256,
        "proposed_spend_ceiling_cny": "0.05",
        "verified_worst_case_cost_cny": None,
        "conditional_cost_cny": str(conditional_cost),
        "conditional_assumptions": {
            "total_billable_tokens_per_input_including_all_overhead": assumed_bounds,
            "same_price_unit_for_entire_usage_and_no_other_fees": True,
            "verified": False,
        },
        "receipt_lookups": {},
        "stop_on": ["unknown", "missing_or_invalid_usage", "bound_exceeded", "any_http_error"],
        "requests": items,
        "execution_blockers": [
            "确认 rerank 每个 query-document 对（含模板/特殊符号/output）总计费硬上界",
            "确认正常及错误响应的计费项、最低收费与失败收费规则",
            "真实回执和账单须按同一试跑身份核对；当前尚未采样",
            "冻结能力及费用后，再提交明确付费授权；本草案不能触发模型发送",
        ],
    }


def audit(out: Path) -> None:
    config = local_config(ConfigManager())
    out.mkdir(parents=True, exist_ok=False)
    sources = {}
    # 固定公开网页 GET；不使用应用 HTTP 池、凭据、SDK 或数据库连接。
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        for name, url in SOURCES.items():
            with client.stream("GET", url) as response:
                response.raise_for_status()
                if response.status_code != 200:
                    raise ValueError(f"官方页面状态异常：{name}")
                content = bytearray()
                for chunk in response.iter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_SOURCE_BYTES:
                        raise ValueError(f"官方页面超过保存限额：{name}")
            (out / f"{name}.html").write_bytes(content)
            sources[name] = {
                "url": url,
                "file": f"{name}.html",
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
                "captured_at_utc": datetime.now(UTC).isoformat(),
            }
    prices = extract_prices((out / "pricing.html").read_text(encoding="utf-8"))
    report = {
        "schema_version": "p4-supplier-public-audit-v1",
        "audit_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sources": sources,
        "local_config": config,
        "prices": prices,
        "model_api_calls": 0,
        "database_connections": 0,
        "capability_status": "unverified_no_runtime_profile_generated",
        "live_usage_verified": False,
        "error_billing_verified": False,
        "synchronous_receipt_lookup_verified": False,
    }
    for filename, payload in (
        ("audit.json", report),
        ("trial-proposal.json", trial_proposal(prices)),
    ):
        with (out / filename).open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="必须为不存在的新目录")
    args = parser.parse_args()
    audit(args.out)
