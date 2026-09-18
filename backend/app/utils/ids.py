"""ID 生成。

trace_id 用 secrets 而非 uuid4：trace_id 会出现在响应头与日志里，属于对外
可见的标识，用密码学随机源可以避免被推测、也避免与内部自增 ID 关联。

日志约定：
- 拒绝外部传入的非法 trace_id 记 warning。这是安全信号（有人在探测 CRLF 注入
  或超长值），静默丢弃会让攻击痕迹消失；此前该路径完全没有日志。
- 但日志里**不放原值**，只放截断后的安全预览（见 _safe_preview）——
  否则"防日志注入"的校验自己就成了注入口。
"""

from __future__ import annotations

import secrets

from app.observability.logging import get_logger

_logger = get_logger("fintrace.ids")

TRACE_ID_BYTES = 16
TRACE_ID_ALLOWED = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
TRACE_ID_MAX_LEN = 64

# 拒绝日志里预览值的最大长度。日志行长度必须由我们决定，不能由请求方决定，
# 否则"传入 1MB 头"就能把单条日志放大成 1MB。
TRACE_ID_PREVIEW_LEN = 32


def _safe_preview(raw: str, limit: int = TRACE_ID_PREVIEW_LEN) -> str:
    """把待拒绝的值转成可安全写进日志的短预览。

    白名单外的字符（含 CRLF、控制字符）一律替换成 "."，所以预览里不可能出现
    换行 —— 即使这条日志走的是不做转义的 console 格式，也不会被伪造成两行。
    """
    return "".join(ch if ch in TRACE_ID_ALLOWED else "." for ch in raw[:limit])


def new_trace_id() -> str:
    """生成 trace_id：32 位十六进制。"""
    trace_id = secrets.token_hex(TRACE_ID_BYTES)
    # 只记 debug：每个请求都会生成一次，info 级别等于把访问日志量翻倍。
    # 显式带上 trace_id（此时 contextvar 还没设置，中间件是"先生成后 set"），
    # 这样调高日志级别复现问题时能看清这个 ID 是哪一次请求铸出来的。
    _logger.debug("trace_id_generated", extra={"trace_id": trace_id})
    return trace_id


def sanitize_trace_id(raw: str | None) -> str | None:
    """校验外部传入的 trace_id，非法则返回 None（由调用方生成新的）。

    为什么必须校验：trace_id 会被原样写进日志与响应头。如果不校验，攻击者可以
    传入带 CRLF 的值做日志注入（伪造日志行），或者传入超长值撑爆日志存储。
    这是"看起来无害但真实存在"的注入面。
    """
    if raw is None:
        return None
    candidate = raw.strip()
    if not candidate:
        # 带了头但值为空白：不是攻击形态，但属于调用方用法错误，值得留痕
        _logger.debug("trace_id_rejected", extra={"reason": "blank"})
        return None
    if len(candidate) > TRACE_ID_MAX_LEN:
        # 超长值只记长度，不记内容 —— 记内容就等于替攻击者放大日志体积
        _logger.warning(
            "trace_id_rejected",
            extra={"reason": "too_long", "length": len(candidate)},
        )
        return None
    if any(ch not in TRACE_ID_ALLOWED for ch in candidate):
        _logger.warning(
            "trace_id_rejected",
            extra={
                "reason": "illegal_chars",
                "length": len(candidate),
                "preview": _safe_preview(candidate),
            },
        )
        return None
    return candidate
