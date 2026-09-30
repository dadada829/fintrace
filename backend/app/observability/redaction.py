"""敏感信息脱敏。

为什么必须有这一层：日志、审计、错误响应都会落盘。DSN、API Key、JWT
一旦进入日志就等于泄露，而且是不可撤回的（可能已被采集/索引）。

策略是"双重匹配"：
1. key 命中敏感词（password / token / api_key ...）→ 叶子值整值替换
2. value 命中敏感格式（sk-xxx / Bearer xxx / DSN 里的密码段）→ 局部替换

只对这两类做处理，不做泛化的"看起来像密钥就替换"，否则会把正常业务数据
（如口径、指标名）也打上马赛克，反而降低日志可用性。

**键名匹配为什么要分两层**（这是修过的真实问题，别改回单层）：
早期实现是"敏感词子串匹配"，于是裸的 `token` 把 LLM 用量字段整片吃掉 ——
`tokens_in` / `max_tokens` / `output_tokens` / `reasoning_tokens` 全部变成
`[REDACTED]`，而这恰好是 P4 预算追踪与 P7 调用观测最需要看见的字段。
财务字段没人会误伤（`revenue` / `scope` 里不含敏感词），但**计量字段里含
`token`** —— 子串匹配的代价是随业务词汇演进而误伤，且误伤是静默的。
现在的规则：
1. 键名先归一化（camelCase → snake_case），再按非字母数字切词，**整词**命中；
2. 再对整串做**复合词**子串匹配，覆盖 `accesstoken` 这类无分隔符写法。
`max_tokens` 归一化后是 `max_tokens`，两个词的集合是 {max, tokens}，不命中；
`tokens_in` 同理。而 `openai_token_v2` / `accessToken` 仍命中。

一个刻意保留的 fail-closed 取舍：**单数** `token` 仍然敏感，所以
`token_count` / `token_budget` 这类"token 打头的计量字段"依旧会被整值替换。
单数的 token 与凭证无法靠键名区分（`access_token` / `my_token` 都是单数），
宁可多盖一点也不能漏；LLM 用量字段请沿用 OpenAI 兼容接口的复数命名
（`prompt_tokens` / `completion_tokens` / `reasoning_tokens`），那样既能被看见，
也不影响"真实凭证一律盖掉"这条底线。

值级脱敏在 `_VALUE_PATTERNS` 之前多了一道**超集预筛**（R-06）：99% 的字符串
（ts / level / logger / path / client_ip）不含任何触发字符，7 条正则白跑一遍。
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, cast

REDACTED = "[REDACTED]"

# ---------------------------------------------------------------------------
# 键名匹配
# ---------------------------------------------------------------------------

# 第一层：**整词**匹配。词边界取非字母数字（`_` / `-` / `.` / 空格 ...）。
# 注意 `token` 与 `tokens` 是两个不同的词 —— 前者敏感，后者正是计量字段。
_SENSITIVE_WORDS: frozenset[str] = frozenset(
    {
        "password",
        "passwd",
        "pwd",
        "passphrase",
        "secret",
        "secrets",
        "token",  # 裸 token 敏感；tokens / tokens_in / max_tokens 不敏感
        "authorization",
        "credential",
        "credentials",
        "creds",
        "cred",
        "cookie",
        "cookies",
        "signature",
        "bearer",
        "apikey",
        "auth",  # auth_header / auth_config
    }
)

# 第二层：**复合词**子串匹配，覆盖连写与无分隔符变体。
# 匹配时会把键名的所有非字母数字去掉（llm_api_key / api-key / apiKey →
# llmapikey / apikey），所以这里一律写成"压平"后的形态，不要带下划线。
# 新增条目时必须问一句"它会不会命中业务字段"：一旦把裸 token 放进来，
# 第一层就白做了（max_tokens 会重新被整值替换）。
_SENSITIVE_COMPOUNDS: tuple[str, ...] = (
    "apikey",
    "privatekey",
    "secretkey",
    "accesskey",
    "signingkey",
    "encryptionkey",
    "accesstoken",
    "refreshtoken",
    "authtoken",
    "idtoken",
    "apitoken",
    "bearertoken",
    "clientsecret",
    "sessionid",
    "password",
    "passwd",
    "passphrase",
    "credential",
)

_COMPOUND_RE = re.compile("|".join(re.escape(part) for part in _SENSITIVE_COMPOUNDS))

# camelCase → snake_case。不做这一步会漏掉 secretKey / privateKey 这类写法：
# 归一化后它们变成 secret_key / private_key，整词规则才能命中 secret。
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_WORD_SPLIT = re.compile(r"[^a-z0-9]+")
# 压平：去掉全部非字母数字，用于复合词匹配（分隔符写法千变万化，压平后只剩一种）
_SQUASH = re.compile(r"[^a-z0-9]+")

# 键名快筛：**任何**敏感词/复合词都必须至少含有这里的一个片段。
# 绝大多数键名（ts / level / logger / message / http_path / duration_ms ...）
# 连一个片段都没有，于是在做归一化与切词之前就能返回 —— 两类规则的代价差一个数量级，
# 而 is_sensitive_key 会被每条日志的每个字段调用。
#
# 与 _VALUE_SCAN_HINT 同一种做法、同一种风险：**这是一个超集约束**，
# 漏一个片段就等于该类键名静默不脱敏。
# tests/test_redaction.py::test_key_hints_cover_every_sensitive_pattern 逐个验证。
_KEY_HINTS: tuple[str, ...] = (
    "pass",
    "pwd",
    "sec",
    "token",
    "auth",
    "cred",
    "cookie",
    "sign",
    "bear",
    "key",
    "session",
)

# 快筛编译成一次正则搜索，而不是逐个 `in`：
# 实测 14 个键名上，元组逐个 `in` 约 21 us、单条正则约 10 us、完全不做快筛约 23 us
# —— 逐个 `in` 的开销与它省下的工作几乎抵消（Python 层循环太贵），正则才是净收益。
_KEY_HINT_RE = re.compile("|".join(re.escape(hint) for hint in _KEY_HINTS))


# ---------------------------------------------------------------------------
# 值级匹配
# ---------------------------------------------------------------------------

# **密钥形态的唯一权威定义**（R-08）。仓库密钥扫描 tests/test_secrets.py 直接复用它。
#
# 为什么强调"唯一"：这里原本是 `sk-[A-Za-z0-9_\-]{8,}`，而仓库扫描写的是
# `sk-[A-Za-z0-9]{20,}` —— 两处对"什么是密钥"的定义不一致，且**扫描侧更窄**。
# OpenAI 现行的 sk-proj-… / sk-svcacct-… 天然带连字符，于是同一个字符串
# "在日志里被正常打码、在仓库扫描里一个字符都不报"：防线看起来在工作，实际漏检。
# 这比没有防线更危险 —— 脱敏正常会给人一种"安全机制整体有效"的错觉。
#
# 形态约定：`sk-` 前缀 + 8 位以上（字母/数字/下划线/连字符），或 AWS 的 AKIA + 16 位。
# 最短 8 位是脱敏层的要求（高召回：宁可多盖），仓库侧的假阳性由既有的
# fixture 约定抑制（测试样本必须带 `fixture` 标记），**不要**用缩短长度或
# 收紧字符集的方式降噪 —— 那正好会让 sk-proj-… 漏检。
SECRET_SHAPE_RE: re.Pattern[str] = re.compile(
    r"\bsk-[A-Za-z0-9_\-]{8,}\b"  # OpenAI 风格，含 sk-proj- / sk-svcacct-
    r"|\bAKIA[0-9A-Z]{16}\b"  # AWS Access Key ID
)

# value 级正则：只针对高置信度的密钥形态
_VALUE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (SECRET_SHAPE_RE, REDACTED),
    # Bearer <token>
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{8,}"), rf"\1 {REDACTED}"),
    # JWT（三段 base64url）
    (
        re.compile(r"\beyJ[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\b"),
        REDACTED,
    ),
    # postgres://user:password@host  → 只盖住密码段
    # 注意 (\+\w+)? 这一段：DSN 常带驱动后缀（postgresql+asyncpg://），
    # 漏掉它会导致"看起来配了脱敏、实际密码原样进日志"，属于最危险的假安全感。
    (
        re.compile(r"(?i)\b(postgres(?:ql)?(?:\+[a-z0-9_]+)?://[^:/?#\s]+):[^@/\s]+@"),
        rf"\1:{REDACTED}@",
    ),
    # redis://:password@host
    (re.compile(r"(?i)\b(redis(?:s)?://[^:@/\s]*):[^@/\s]+@"), rf"\1:{REDACTED}@"),
)

# 预筛：只做"要不要真跑替换"的判断，不参与替换。
#
# **必须满足的约束**：本模式是所有 _VALUE_PATTERNS 的**超集** —— 任何一个
# 值模式的正则字面量都要能被它命中。漏一个就等于"该类密钥静默不脱敏"，
# 而且是那种测试全绿、日志看起来正常的漏。所以：
#   新增值模式 → 必须同步更新本模式；
#   tests/test_redaction.py::TestValuePatternsCoveredByPrescan 会逐个验证，
#   漏改会直接失败（含"新增了模式却没加样例"的断言）。
_VALUE_SCAN_HINT = re.compile(r"sk-|bearer|eyj|://|akia", re.IGNORECASE)

REDACTED_HINT = f"<redacted:{REDACTED}>"


def is_sensitive_key(key: str) -> bool:
    """键名是否命中敏感词。

    两层规则见模块 docstring：
    1. 复合词子串 —— 键名压平（去掉 `_` `-` `.`）后匹配，覆盖所有分隔符写法；
    2. 整词匹配 —— 键名归一化（camelCase → snake_case）后按非字母数字切词。

    前置一次廉价的片段快筛（`_KEY_HINTS`）：命中不了任何片段就直接返回，
    把"归一化 + 切词 + 正则"这三步留给真正可疑的少数键名。
    """
    lowered = key.lower()
    if _KEY_HINT_RE.search(lowered) is None:
        return False
    if _COMPOUND_RE.search(_SQUASH.sub("", lowered)):
        return True
    normalized = _CAMEL_BOUNDARY.sub("_", key).lower()
    return any(word in _SENSITIVE_WORDS for word in _WORD_SPLIT.split(normalized))


def _is_scalar(value: Any) -> bool:
    """判断是否"叶子值"（不能再往下递归）。

    容器（dict/list）不算叶子：它们只是命名空间，里面每个标量会各自过一遍
    检查，所以不需要靠键名把整棵子树盖掉。
    """
    return not isinstance(value, (Mapping, list, tuple, set, frozenset))


def redact_text(text: str) -> str:
    """对字符串做 value 级脱敏。"""
    # 预筛：绝大多数字符串一个触发字符都不含，省下 7 条正则的扫描
    if not _VALUE_SCAN_HINT.search(text):
        return text
    out = text
    for pattern, replacement in _VALUE_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def redact_value(value: Any, *, max_depth: int = 6, _depth: int = 0) -> Any:
    """递归脱敏任意值。超深或未知类型降级为字符串表示后再脱敏。"""
    if _depth >= max_depth:
        return REDACTED

    if value is None or isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        return redact_text(value)

    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            if is_sensitive_key(key_str) and not isinstance(item, Mapping):
                # 敏感键 + 叶子值 → 整值替换
                result[key_str] = (
                    [REDACTED for _ in item]
                    if isinstance(item, (list, tuple, set, frozenset))
                    else REDACTED
                )
            else:
                # 其余情况一律递归：
                # - 非敏感键：正常往下走
                # - 敏感键但值是容器：继续递归而不是把整棵子树抹成 [REDACTED]。
                #   容器只是命名空间，里面每个标量会各自过一遍键名+值模式两道检查，
                #   所以递归同样安全。若不递归，一个叫 secrets / credentials 的
                #   配置节点会被整个毁掉，连"哪些密钥已配置"都看不到，
                #   用于排障的配置快照就废了。
                result[key_str] = redact_value(item, max_depth=max_depth, _depth=_depth + 1)
        return result

    if isinstance(value, (list, tuple, set, frozenset)):
        seq: Sequence[Any] = list(value)
        return [redact_value(item, max_depth=max_depth, _depth=_depth + 1) for item in seq]

    # 兜底：SecretStr / Path / datetime / 自定义对象
    for attr in ("get_secret_value",):
        getter = getattr(value, attr, None)
        if callable(getter):
            return REDACTED
    return redact_text(str(value))


def redact_mapping(payload: Mapping[str, Any]) -> dict[str, Any]:
    """脱敏一个 Mapping，返回新 dict（不修改入参）。"""
    # redact_value 对 Mapping 走的是递归分支，返回值一定是 dict
    return cast(dict[str, Any], redact_value(dict(payload)))
