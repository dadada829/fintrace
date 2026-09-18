"""路径匹配小工具。

访问日志的"跳过路径"、请求超时的"豁免路径"要做的是同一件事：判断一个请求路径
是否落在配置的路径清单里。语义集中在这里的理由是"避免三处各写一遍 startswith"——
真实踩过的形态是其中一处写成精确匹配，表现成"某个路径静默地没被跳过"：
`/healthz/error-codes` 照样进访问日志、或者（更糟）SSE 端点照样被超时掐断。
这种不一致很难从现象联想到原因，所以只保留一个实现。
"""

from __future__ import annotations

from collections.abc import Iterable


def matches_path_prefix(path: str, prefixes: Iterable[str]) -> bool:
    """path 是否命中任一前缀。

    用前缀而不是精确匹配：`/healthz` 要能覆盖 `/healthz/error-codes`，
    `/api/v1/runs` 要能覆盖 `/api/v1/runs/{id}/events`。否则每加一个子路径
    都要记得回来补配置，而漏补是静默的（访问日志被刷屏 / SSE 被掐断）。

    空字符串前缀被忽略 —— 它会匹配一切，属于配置写错而不是配置意图。
    """
    return any(path.startswith(prefix) for prefix in prefixes if prefix)
