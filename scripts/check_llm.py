#!/usr/bin/env python
"""LLM 配置验证：确认密钥可用、模型名正确、能真实生成。

为什么需要这个脚本，而不是把探活挂进 /readyz：
readiness 探针每隔几秒就会被调用一次。如果每次探针都往外部模型服务发 HTTP 请求，
会带来三个问题 ——（1）探针延迟被外部服务的网络抖动决定，可能误判服务不健康；
（2）按调用计费的服务会产生无意义的开销；（3）高频探测可能触发对方限流。
所以「外部依赖能不能真的调用」属于**显式验证**，不该是探针的职责。
对应地，/readyz 对 llm 只做"配置是否齐备"的判定（probe_on_ready 默认 false）。

用法：
    python scripts/dev.py llm        # 推荐
    python scripts/check_llm.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

OK = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"
WARN = "\033[33mWARN\033[0m"

_failures: list[str] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    mark = OK if passed else FAIL
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail and not passed else ""))
    if not passed:
        _failures.append(name)


def main() -> int:
    import httpx

    from app.config.settings import EnvSettings

    settings = EnvSettings()
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None

    print("LLM 配置验证\n")
    print(f"  base_url : {settings.llm_base_url}")
    print(f"  model    : {settings.llm_model}")
    # 只报状态不回显片段（2026-09-21 R-20）：key 片段没有诊断价值，却会被重定向
    # 进 var/*.txt、贴进求助信息；与 /meta/config"只报状态，不回显值"的口径一致
    key_state = "已配置（不回显）" if key else "（未配置）"
    print(f"  api_key  : {key_state}")
    print()

    print("1) 配置齐备性")
    check("api_key 已配置", bool(key), "在 backend/.env 中设置 FINTRACE_LLM_API_KEY")
    check("base_url 已配置", bool(settings.llm_base_url))
    if not key:
        return _report()

    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    print("\n2) GET /models —— 密钥有效性与可用模型列表")
    try:
        resp = httpx.get(f"{settings.llm_base_url}/models", headers=headers, timeout=20)
    except httpx.HTTPError as exc:
        check("模型列表请求可达", False, f"{type(exc).__name__}: {exc}")
        return _report()

    check(f"HTTP 200（实际 {resp.status_code}）", resp.status_code == 200, resp.text[:200])
    if resp.status_code != 200:
        if resp.status_code in (401, 403):
            print("       → 密钥无效或已撤销")
        return _report()

    model_ids = [m.get("id") for m in resp.json().get("data", [])]
    print(f"       可用模型: {model_ids}")
    check(
        f"配置的模型 {settings.llm_model!r} 在可用列表中",
        settings.llm_model in model_ids,
        f"可用的是 {model_ids}",
    )

    print("\n3) POST /chat/completions —— 真实生成能力")
    body = {
        "model": settings.llm_model,
        "messages": [{"role": "user", "content": "只回复两个字：成功"}],
        "max_tokens": 32,
        "stream": False,
    }
    started = time.perf_counter()
    try:
        resp = httpx.post(
            f"{settings.llm_base_url}/chat/completions",
            headers=headers,
            json=body,
            timeout=60,
        )
    except httpx.HTTPError as exc:
        check("补全请求可达", False, f"{type(exc).__name__}: {exc}")
        return _report()

    elapsed = (time.perf_counter() - started) * 1000
    check(f"HTTP 200（实际 {resp.status_code}）", resp.status_code == 200, resp.text[:200])
    if resp.status_code != 200:
        return _report()

    payload = resp.json()
    message = payload["choices"][0]["message"]
    usage = payload.get("usage") or {}
    print(f"       {elapsed:.0f}ms   回复: {message.get('content')!r}")
    print(f"       usage: {usage}")

    check("返回了非空内容", bool(message.get("content")))

    # 这两项是给后续阶段的设计输入，不是"通过/失败"，所以只提示
    if message.get("reasoning_content"):
        print(
            f"  [{WARN}] 响应包含 reasoning_content（{len(message['reasoning_content'])} 字符）\n"
            "         该模型会返回思维链字段。P2 解析结构化输出时必须只取 content，\n"
            "         绝不能把 reasoning_content 混进去当 JSON 解析。"
        )
    reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if reasoning_tokens:
        print(
            f"  [{WARN}] usage 含 reasoning_tokens={reasoning_tokens}\n"
            "         思维链 token 是计费的。P4 的 BudgetTracker 必须把它计入消耗，\n"
            "         否则 token 预算会被系统性低估。"
        )
    return _report()


def _report() -> int:
    print()
    if _failures:
        print(f"\033[31m验证失败\033[0m —— {len(_failures)} 项不通过：")
        for name in _failures:
            print(f"  - {name}")
        return 1
    print("\033[32m验证通过\033[0m —— 密钥可用、模型名正确、可正常生成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
