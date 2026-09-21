#!/usr/bin/env python
"""重排配置验证：确认密钥可用、模型名正确、rerank 真的能区分相关与无关文档。

为什么需要这个脚本：rerank 曾是唯一"既无 health 检查、也无显式验证脚本"的
模型通道（llm / embedding 各有两条验证路径）。配错 rerank 的 base_url /
模型名 / key 回退关系时，最早的发现点是 P3 接口上线或跑一次 run_ingest
（分钟级 + 计费）—— 2026-09-21 审查 R-18 补上这个入口。

它**不是** /readyz 的健康检查：ADR-0020 明确 lifespan / health 接线在
`app/rag/` 落地时才做（现在还没有调用方）。这里是显式验证：真实调用一次
`/models` 与 `/rerank`，按量计费，所以留给人在换 key / 换模型 / 新环境时
手动跑，而不是挂进探针。

用法：
    python scripts/dev.py rerank
    python scripts/check_rerank.py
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

# 语义自检样本：与 check_embedding.py 同源（一句查询 + 相关片 + 无关片）。
# 相关文本取表格行片的真实形态（ADR-0017 模板），无关文本是真的无关。
QUERY = "2023年末合并资产负债表的应收账款是多少？"
RELATED = (
    "资产负债表。ASSETS 下，Accounts receivable：2023 为 1234；2022 为 1100。"
    "常见问题：Accounts receivable 是多少？"
)
UNRELATED = "本公司董事会由九名成员组成，其中独立董事四名，审计委员会由三名独立董事构成。"


def check(name: str, passed: bool, detail: str = "") -> None:
    mark = OK if passed else FAIL
    suffix = f" — {detail}" if detail and not passed else ""
    print(f"  [{mark}] {name}{suffix}")
    if not passed:
        _failures.append(name)


def _rerank_client():
    """与 run_ingest.py 的 _rerank_client() 同源构造（.env + config.yaml）。

    复用生产客户端而不是在脚本里另写一套 httpx 调用：脚本里出现"另一套调用"
    意味着验证通过不代表生产路径通过。
    """
    from app.config.loader import load_config_file
    from app.config.settings import EnvSettings, resolve_backend_path
    from app.rerank.client import RerankClient

    settings = EnvSettings()
    file_config = load_config_file(resolve_backend_path(settings.config_file))
    rerank_cfg = file_config.rerank
    base_url = settings.rerank_base_url or rerank_cfg.base_url
    model = settings.rerank_model or rerank_cfg.model
    key = (
        settings.rerank_api_key.get_secret_value()
        if settings.rerank_api_key
        else (settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None)
    )
    return (
        RerankClient(
            base_url=base_url,
            api_key=key,
            model=model,
            timeout_s=rerank_cfg.timeout_s,
            max_documents=rerank_cfg.max_documents,
            max_retries=rerank_cfg.max_retries,
        ),
        base_url,
        model,
        rerank_cfg,
    )


async def main() -> int:
    from app.errors import RateLimitedError, RerankError, RerankUnavailableError

    client, base_url, model, cfg = _rerank_client()

    print("重排配置验证\n")
    print(f"  base_url      : {base_url}")
    print(f"  model         : {model}")
    print(f"  max_documents : {client.max_documents}")
    print(f"  timeout_s     : {cfg.timeout_s}")
    # 只报状态不回显片段：与 /meta/config 的约定一致（2026-09-21 R-20）——
    # key 片段会被顺手贴进求助信息，而它没有任何诊断价值
    print(f"  api_key       : {'已配置（不回显）' if client.configured else '（未配置）'}")
    print()

    print("1) 配置齐备性")
    check("api_key 已配置（未设时回退 embedding 的 key）", client.configured)
    check("base_url 已配置", bool(base_url))
    check("model 已配置", bool(model))
    if not client.configured:
        print(
            "       → 需要 FINTRACE_RERANK_API_KEY 或 FINTRACE_EMBEDDING_API_KEY"
            "（同供应商同 key，manager 层回退）"
        )
        return _report()

    print("\n2) GET /models —— 密钥有效性与探活")
    ok, message = await client.health(probe=True)
    check(f"探活（{message}）", ok)
    if not ok:
        return _report()

    print("\n3) POST /rerank —— 真实重排 + 语义区分度（query + 相关片 + 无关片）")
    started = time.perf_counter()
    try:
        items = await client.rerank(QUERY, [RELATED, UNRELATED])
    except (RateLimitedError, RerankError, RerankUnavailableError) as exc:
        # 按生产客户端的错误分类接：契约错误（条数/index/NaN）与可重试错误
        # （不可达/限流）分开报 —— 报错文案本身就是排障信息
        check(f"rerank 调用（{type(exc).__name__}: {exc}）", False)
        return _report()
    elapsed = (time.perf_counter() - started) * 1000

    check(f"返回 {len(items)} 条（候选 2 条）", len(items) == 2)
    if len(items) != 2:
        return _report()
    for item in items:
        print(f"       index={item.index}  score={item.score:.4f}")

    by_index = {item.index: item.score for item in items}
    related_score, unrelated_score = by_index.get(0), by_index.get(1)
    if related_score is None or unrelated_score is None:
        check("index 覆盖候选集（0/1）", False, f"实际 index: {sorted(by_index)}")
        return _report()

    check(
        f"相关片分数 > 无关片（{related_score:.4f} > {unrelated_score:.4f}）",
        related_score > unrelated_score,
    )
    check(
        f"top-1 是相关片（{items[0].index}，{elapsed:.0f}ms）",
        items[0].index == 0,
    )
    check(
        "分数在 [0, 1] 内",
        all(0.0 <= item.score <= 1.0 for item in items),
    )

    print(
        f"  [{WARN}] 阈值参考：ADR-0020 的 A/B 实测里'答案片排第 1'的典型分数为 "
        "0.9990~0.9995；run_ingest.py 的 verify 判定阈值 0.9 即取自该区间，\n"
        "         P3 检索接口落地时按评测数据重定，不要照抄。"
    )
    return _report()


def _report() -> int:
    print()
    if _failures:
        print(f"\033[31m验证失败\033[0m —— {len(_failures)} 项不通过：")
        for name in _failures:
            print(f"  - {name}")
        return 1
    print("\033[32m验证通过\033[0m —— 密钥可用、模型名正确、相关片被排在无关片之前。")
    return 0


if __name__ == "__main__":
    import asyncio

    sys.exit(asyncio.run(main()))
