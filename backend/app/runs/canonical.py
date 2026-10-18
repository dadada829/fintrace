"""动作参数规范化协议（ADR-0034 D2/D4）。

`run_steps.canonical_args` 存的是**可恢复的完整业务参数**，
`canonical_args_sha256` 是对保存参数按本协议重算的 hash —— 恢复执行前必须重算一致，
不一致即拒绝执行（防止"参数被悄悄改过"）。

协议版本 `2` 的规则（`canonicalization_version = "2"`，变更必须升版本并重跑验收）：

1. **Decimal**：先归一到**值**的唯一文本表示（去尾零、`-0 → 0`），再用
   `format(value, "f")` 转十进制字符串（禁用科学计数法）；不用 float 中转
   （`0.1` 之类会漂移）。`Decimal("1.10")` 与 `Decimal("1.1")` 数值相等，
   **必须散列成同一身份** —— 否则同一逻辑动作会因调用方书写方式不同而被物化成
   两行、外调两次、预算双记（v1 按表示区分的缺口，见本次修订）。
2. **键顺序**：对象键按 Unicode 码点排序；分隔符 `,` 和 `:`（无空格）。
   **键必须是字符串**：非字符串键（`1` 与 `"1"`）强制 `str()` 会静默坍缩成同一个键、
   丢参数，而 hash 是对坍缩后的字典算的，篡改不可检测 —— 直接拒绝。
3. **缺失 vs null**：规范化**不补默认值、不删键** —— 对象里没有这个键与值为 `null`
   是两回事，hash 必须能区分（恢复时按同一份参数还原请求）。
4. **Unicode**：字符串做 NFC 归一化后输出，`ensure_ascii=False`（UTF-8 字节进 hash）。
   孤立代理符（lone surrogate）无法编码成 UTF-8，按不可规范化输入拒绝，
   不让 `UnicodeEncodeError` 以非协议异常的形式逃出。
5. **float**：拒绝。业务参数里的数只有两种合法形态：整数（JSON number 无小数点）
   或 Decimal（落库为字符串）。`1.0` 这种 float 进来直接报错，防止二进制浮点
   把同一语义散列成不同 hash。
6. **bytes/集合/其它不可 JSON 化类型**：拒绝，调用方先转成字符串或列表。

hash 用 sha256（hexdigest 小写），与 `canonical_args_sha256 varchar(64)` 对应。
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from decimal import Decimal
from typing import Any

CANONICALIZATION_VERSION = "2"


class CanonicalizationError(ValueError):
    """输入不满足协议（含 float、NaN/Infinity、bytes、非字符串键、孤立代理符等）。"""


def _decimal_text(value: Decimal) -> str:
    """Decimal → 值唯一的十进制字符串（协议规则 1）。

    直接格式化再去掉小数尾零；不能调用 normalize()，它会按当前 Decimal
    context.prec 舍入，导致不同的高精度参数丢失有效位并共享动作身份。
    """
    if not value.is_finite():
        raise CanonicalizationError(f"Decimal 必须有限：{value!r}")
    if value.is_zero():
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def to_storable(value: Any) -> Any:
    """把业务参数转成可 JSONB 落库的形态（Decimal → 十进制字符串）。

    只做类型转换，不做默认值补齐；键顺序在 canonical_json 里处理。
    """
    if isinstance(value, Decimal):
        return _decimal_text(value)
    if isinstance(value, float):
        # 协议规则 5：float 一律拒绝，防止二进制表示进 hash
        raise CanonicalizationError(f"float 不允许进入动作参数：{value!r}；请用 int 或 Decimal")
    if isinstance(value, dict):
        storable: dict[str, Any] = {}
        for key, item in value.items():
            # 协议规则 2：键必须是字符串。str() 强转会静默坍缩 1 与 "1"，
            # 丢掉的参数连 hash 都看不出来过 —— 必须显式拒绝。
            if not isinstance(key, str):
                raise CanonicalizationError(
                    f"对象键必须是字符串：{key!r}（{type(key).__name__}）"
                    "；数字 ID / 枚举请先转成字符串"
                )
            storable[key] = to_storable(item)
        return storable
    if isinstance(value, (list, tuple)):
        return [to_storable(item) for item in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    raise CanonicalizationError(f"不可 JSONB 化的参数类型：{type(value).__name__}")


def canonical_json(value: Any) -> str:
    """协议 v2 的规范化 JSON 文本（键排序、无空格、NFC、UTF-8）。"""
    if isinstance(value, float):
        raise CanonicalizationError(f"float 不允许进入规范化：{value!r}")
    if isinstance(value, Decimal):
        raise CanonicalizationError("canonical_json 只接受 to_storable 的产物；Decimal 请先转换")
    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalizationError("对象键必须是字符串")
            key = unicodedata.normalize("NFC", key)
            if key in normalized:
                raise CanonicalizationError(f"对象键经 NFC 归一化后重复：{key!r}")
            normalized[key] = item
        pairs = []
        for key, item in sorted(normalized.items()):
            key_text = canonical_json(key)
            pairs.append(key_text + ":" + canonical_json(item))
        return "{" + ",".join(pairs) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if isinstance(value, str):
        if "\x00" in value:
            raise CanonicalizationError("动作参数不能包含 PostgreSQL JSONB 不支持的 NUL 字符")
        return json.dumps(unicodedata.normalize("NFC", value), ensure_ascii=False)
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, int):
        return str(value)
    raise CanonicalizationError(f"不可规范化的类型：{type(value).__name__}")


def canonical_args_sha256(storable: Any) -> str:
    """对已落库形态的参数重算 hash（恢复时的复核入口）。"""
    return _sha256(canonical_json(storable))


def _sha256(text: str) -> str:
    """规范化文本 → sha256；不可编码的输入按协议违规拒绝，不让 UnicodeEncodeError 逃出。"""
    try:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as exc:
        raise CanonicalizationError(
            f"参数含无法编码成 UTF-8 的字符（孤立代理符？）：{exc}"
        ) from exc


def prepare_canonical_args(value: Any) -> tuple[dict[str, Any] | list[Any], str, str]:
    """一步到位的入口：业务参数 → (可落库参数, 规范化文本, sha256)。

    顶层必须是对象（动作参数是命名参数表）；测试与调用方都走这一个函数，
    避免"落库的"和"算 hash 的"不是同一份数据。
    """
    storable = to_storable(value)
    if not isinstance(storable, dict):
        raise CanonicalizationError("动作参数顶层必须是对象")
    text = canonical_json(storable)
    return storable, text, _sha256(text)


def verify_canonical_args(
    storable: Any,
    expected_sha256: str,
    *,
    canonicalization_version: str | None = None,
) -> None:
    """恢复执行前的复核：重算 hash 与登记值不一致即拒绝。

    调用方传入从 `run_steps.canonical_args` 读回来的值（jsonb 反序列化产物）
    与该行登记的 `canonicalization_version`。协议版本不被当前内核实现时拒绝执行 ——
    否则升级协议后旧行会被按新规则重算，或在新旧规则恰好一致的语料上静默通过。
    """
    if (
        canonicalization_version is not None
        and canonicalization_version != CANONICALIZATION_VERSION
    ):
        raise CanonicalizationError(
            f"不支持的参数规范化协议版本：{canonicalization_version}"
            f"（本内核实现 {CANONICALIZATION_VERSION}）"
        )
    actual = canonical_args_sha256(storable)
    if actual != expected_sha256:
        raise CanonicalizationError(
            f"canonical_args 重算 hash 不一致：登记 {expected_sha256}，实算 {actual}"
        )


__all__ = [
    "CANONICALIZATION_VERSION",
    "CanonicalizationError",
    "canonical_args_sha256",
    "canonical_json",
    "prepare_canonical_args",
    "to_storable",
    "verify_canonical_args",
]
