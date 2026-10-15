"""仅修复支撑响应协议；不提供标签，不把原始否定升级为肯定。"""

from __future__ import annotations

import json
import time
from urllib.parse import urlsplit

import httpx

from scripts.p3_support_certificates import SUPPORT_SYSTEM, SupportResponse, validate_certificate

MAX_FORMAT_REPAIRS = 2


def validate_model_configuration(config) -> None:
    if not config.llm_api_key:
        raise ValueError("support_probe_llm_not_configured")
    base = config.llm_base_url.rstrip("/")
    if config.llm_model != "deepseek-flash" or base not in {
        "https://api.deepseek.com",
        "https://api.deepseek.com/v1",
        "https://tokenflux.dev/v1",
    }:
        raise ValueError("support_probe_adopted_model_changed")
    if urlsplit(base).username is not None:
        raise ValueError("support_probe_adopted_model_changed")


def initial_response(row: dict) -> tuple[str, str]:
    """只从已实际收到的完整响应提取模型初判，不从 Gold 构造修复目标。"""
    for attempt in reversed(row["http_attempts"]):
        if attempt.get("http_status") != 200:
            continue
        body = json.loads(attempt["response_text"])
        choice = body["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("support_repair_requires_complete_original_response")
        text = choice["message"]["content"]
        value = json.loads(text)
        decision = value.get("decision") if isinstance(value, dict) else None
        if decision not in {"supported", "unsupported", "unknown"}:
            raise ValueError("support_repair_original_decision_missing")
        return text, decision
    raise ValueError("support_repair_original_http_response_missing")


def validate_repair(bundle: dict, value: dict, initial_decision: str) -> SupportResponse:
    result = validate_certificate(bundle, value)
    if initial_decision not in {"supported", "unsupported", "unknown"}:
        raise ValueError("support_repair_original_decision_invalid")
    if initial_decision != "supported" and result.decision == "supported":
        raise ValueError("support_repair_cannot_upgrade_original_negative")
    return result


def repair_request(
    model_input: dict, original_text: str, initial_decision: str, error_code: str, model: str
) -> dict:
    """反馈只有校验错误，不含期望标签、阈值或原生分值；保留完整原始窗口。"""
    return {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": SUPPORT_SYSTEM
                + "\nJSON schema:\n"
                + json.dumps(SupportResponse.model_json_schema(), ensure_ascii=False),
            },
            {"role": "user", "content": json.dumps(model_input, ensure_ascii=False)},
            {"role": "assistant", "content": original_text},
            {
                "role": "user",
                "content": "上一响应未通过程序校验，错误为："
                + error_code
                + "。这不是标准答案或支持标签。请只依据原始问题和原文修复完整 JSON。"
                "引用必须逐字存在，证书必须覆盖全部文本条件，无法给出有效依据时保守拒绝。"
                "不得把原始 unsupported 或 unknown 升级为 supported。原始模型初判为："
                + initial_decision,
            },
        ],
        "response_format": {"type": "json_object"},
        "max_tokens": 8192,
        "thinking": {"type": "disabled"},
    }


async def repair_one(
    client, config, model_input, bundle, original_row
) -> tuple[SupportResponse | None, list[dict]]:
    validate_model_configuration(config)
    text, ceiling = initial_response(original_row)
    attempts = []
    for _ in range(MAX_FORMAT_REPAIRS):
        try:
            validate_repair(bundle, json.loads(text), ceiling)
        except ValueError as exc:
            reason = str(exc).splitlines()[0]
        else:
            raise ValueError("support_repair_original_response_already_valid")
        started = time.perf_counter()
        attempt = {"reason_code": reason, "initial_decision": ceiling, "response_text": None}
        attempts.append(attempt)
        try:
            response = await client.post(
                config.llm_base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + config.llm_api_key},
                json=repair_request(model_input, text, ceiling, reason, config.llm_model),
            )
            attempt.update(
                http_status=response.status_code,
                response_text=response.text.replace(config.llm_api_key, "[REDACTED]"),
            )
            response.raise_for_status()
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") != "stop":
                raise ValueError("support_repair_response_not_complete")
            text = choice["message"]["content"]
            result = validate_repair(bundle, json.loads(text), ceiling)
        except httpx.HTTPError as exc:
            attempt["error_type"] = type(exc).__name__
            return None, attempts  # 不将网络故障纳入格式修复重试。
        except Exception as exc:  # noqa: BLE001 原始响应与安全错误类型都保留
            attempt["error_type"] = type(exc).__name__
        else:
            attempt["validated"] = True
            return result, attempts
        finally:
            attempt["seconds"] = time.perf_counter() - started
    return None, attempts
