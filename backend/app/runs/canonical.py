"""动作参数规范化协议（ADR-0034 D2/D4）。

`run_steps.canonical_args` 存的是**可恢复的完整业务参数**，
`canonical_args_sha256` 是对保存参数按本协议重算的 hash —— 恢复执行前必须重算一致，
不一致即拒绝执行（防止"参数被悄悄改过"）。

协议版本 `1` 的规则（`canonicalization_version = "1"`，变更必须升版本并重跑验收）：

1. **Decimal**：转十进制字符串，禁用科学计数法（`format(value, "f")`）；
   不用 float 中转（`0.1` 之类会漂移）。负零保留为 `-0`？不 —— `format(Decimal("-0"), "f")`
   产出 `-0`，本协议按原样保留，由调用方保证输入干净。
2. **键顺序**：对象键按 Unicode 码点排序；分隔符 `,` 和 `:`（无空格）。
3. **缺失 vs null**：规范化**不补默认值、不删键** —— 对象里没有这个键与值为 `null`
   是两回事，hash 必须能区分（恢复时按同一份参数还原请求）。
4. **Unicode**：字符串做 NFC 归一化后输出，`ensure_ascii=False`（UTF-8 字节进 hash）。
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

CANONICALIZATION_VERSION = "1"


class CanonicalizationError(ValueError):
    """输入不满足协议（含 float、NaN/Infinity、bytes 等）。"""


def to_storable(value: Any) -> Any:
    """把业务参数转成可 JSONB 落库的形态（Decimal → 十进制字符串）。

    只做类型转换，不做默认值补齐；键顺序在 canonical_json 里处理。
    """
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise CanonicalizationError(f"Decimal 必须有限：{value!r}")
        return format(value, "f")
    if isinstance(value, float):
        # 协议规则 5：float 一律拒绝，防止二进制表示进 hash
        raise CanonicalizationError(f"float 不允许进入动作参数：{value!r}；请用 int 或 Decimal")
    if isinstance(value, dict):
        return {str(key): to_storable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_storable(item) for item in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    raise CanonicalizationError(f"不可 JSONB 化的参数类型：{type(value).__name__}")


def canonical_json(value: Any) -> str:
    """协议 v1 的规范化 JSON 文本（键排序、无空格、NFC、UTF-8）。"""
    if isinstance(value, float):
        raise CanonicalizationError(f"float 不允许进入规范化：{value!r}")
    if isinstance(value, Decimal):
        raise CanonicalizationError("canonical_json 只接受 to_storable 的产物；Decimal 请先转换")
    if isinstance(value, dict):
        items = sorted(value.items(), key=lambda kv: unicodedata.normalize("NFC", str(kv[0])))
        pairs = []
        for key, item in items:
            key_text = json.dumps(unicodedata.normalize("NFC", str(key)), ensure_ascii=False)
            pairs.append(key_text + ":" + canonical_json(item))
        return "{" + ",".join(pairs) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if isinstance(value, str):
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
    return hashlib.sha256(canonical_json(storable).encode("utf-8")).hexdigest()


def prepare_canonical_args(value: Any) -> tuple[dict[str, Any] | list[Any], str, str]:
    """一步到位的入口：业务参数 → (可落库参数, 规范化文本, sha256)。

    顶层必须是对象（动作参数是命名参数表）；测试与调用方都走这一个函数，
    避免"落库的"和"算 hash 的"不是同一份数据。
    """
    storable = to_storable(value)
    if not isinstance(storable, dict):
        raise CanonicalizationError("动作参数顶层必须是对象")
    text = canonical_json(storable)
    return storable, text, hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_canonical_args(storable: Any, expected_sha256: str) -> None:
    """恢复执行前的复核：重算 hash 与登记值不一致即拒绝。

    调用方传入从 `run_steps.canonical_args` 读回来的值（jsonb 反序列化产物）。
    """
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
