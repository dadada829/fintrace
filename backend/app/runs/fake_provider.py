"""P4-A 的持久假供应商（ADR-0027 / ADR-0034 D4）。

崩溃矩阵要求「worker 被杀时供应商和数据库保持运行」。P4-A 不接真实付费供应商，
用一个**独立持久的回执存储**扮演外部供应商：

- 每次「发送」先 append 一行 JSON 回执并 `flush + os.fsync`，再返回；
  进程在返回前/后被杀，回执都已在盘上 —— 恢复时可查询（对账）。
- `query(fingerprint)` 按请求指纹查回执：模拟「可查询供应商」的对账协议；
  查不到只能证明「本协议内没有发送」，不能证明「供应商没有执行」。
- 故障注入（仅测试用）：`usage_missing` 回执不带用量（→ worker 必须转 unknown，
  缺 usage 不能当 0）；`drop_response` 回执落盘但调用方抛连接错误（→ W3 变体）。

它**不是网络服务**，也不把能力推广为所有供应商的保证（ADR-0034 D4）；
真实有费检索接入前的计量适配见 OQ9。
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class ProviderDroppedError(RuntimeError):
    """模拟「请求在途/响应丢失」：回执已落盘，但调用方没有收到响应。"""


@dataclass(frozen=True)
class Receipt:
    """供应商回执（对账凭据）。"""

    call_id: str
    request_fingerprint: str
    result: dict[str, Any]
    usage: dict[str, int] | None
    sent_at: str

    def to_json(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "request_fingerprint": self.request_fingerprint,
            "result": self.result,
            "usage": self.usage,
            "sent_at": self.sent_at,
        }

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> Receipt:
        return cls(
            call_id=str(raw["call_id"]),
            request_fingerprint=str(raw["request_fingerprint"]),
            result=dict(raw.get("result") or {}),
            usage=dict(raw["usage"]) if raw.get("usage") is not None else None,
            sent_at=str(raw["sent_at"]),
        )


class FakeProvider:
    """文件持久假供应商；一个目录一个供应商实例（按 run 分文件，便于清理）。"""

    def __init__(self, root: str | Path, *, run_id: uuid.UUID | None = None) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)
        name = f"receipts-{run_id.hex}.jsonl" if run_id is not None else "receipts.jsonl"
        self._path = self._root / name

    @property
    def path(self) -> Path:
        return self._path

    def send(
        self,
        *,
        request_fingerprint: str,
        payload: dict[str, Any],
        usage: dict[str, int] | None = None,
        usage_missing: bool = False,
        drop_response: bool = False,
    ) -> Receipt:
        """「发送」：先持久回执（fsync），再按注入决定调用方看到什么。"""
        receipt = Receipt(
            call_id=uuid.uuid4().hex,
            request_fingerprint=request_fingerprint,
            result={"echo": payload, "ok": True},
            usage=None if usage_missing else usage,
            sent_at=datetime.now(UTC).isoformat(),
        )
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt.to_json(), ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        if drop_response:
            raise ProviderDroppedError("响应丢失（回执已落盘）")
        return receipt

    def query(self, request_fingerprint: str) -> Receipt | None:
        """对账：按请求指纹取回执；文件不存在/没有匹配 → None。"""
        if not self._path.exists():
            return None
        with self._path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                raw = json.loads(line)
                if raw.get("request_fingerprint") == request_fingerprint:
                    return Receipt.from_json(raw)
        return None

    def count(self) -> int:
        if not self._path.exists():
            return 0
        with self._path.open("r", encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())


__all__ = ["FakeProvider", "ProviderDroppedError", "Receipt"]
