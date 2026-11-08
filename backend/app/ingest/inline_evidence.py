"""ADR-0069 原始 iXBRL 证据采集，不授予附注资格。"""

from __future__ import annotations

import re
from typing import Any

from app.ingest.models import InlineSourceEvidence

_VOID = frozenset({"br", "img", "hr", "meta", "link", "input", "wbr", "source"})


def inline_fixed_zero(binding: dict[str, Any], visible_text: str | None) -> bool:
    """Recognize the original standard transform only with visible zero evidence."""
    from app.ingest.normalize import parse_number

    prefix, _, name = dict(binding["attributes"]).get("format", "").partition(":")
    return (
        name == "fixed-zero"
        and bool(
            re.fullmatch(
                r"https?://www.xbrl.org/inlineXBRL/transformation/[^/]+",
                binding["namespaces"].get(prefix, ""),
            )
        )
        and ((visible_text or "").strip() in {"-", "–", "—"} or parse_number(visible_text) == 0)
    )


class InlineEvidenceCollector:
    """接收既有表格解析器的事件；保留资源树、多绑定和命名空间作用域。"""

    def __init__(self) -> None:
        self.stack: list[tuple[str, dict[str, str], bool]] = []
        self.resources: dict[str, dict[str, list[dict[str, Any]]]] = {"context": {}, "unit": {}}
        self.nodes: list[dict[str, Any]] = []
        self.resource_kind: str | None = None
        self.resource_id: str | None = None
        self.fact: dict[str, Any] | None = None

    @property
    def hidden(self) -> bool:
        return bool(self.stack and self.stack[-1][2])

    def start(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        namespace = dict(self.stack[-1][1]) if self.stack else {}
        values = dict(attrs)
        for name, value in attrs:
            if name.startswith("xmlns:") and value:
                namespace[name[6:]] = value
        style = "".join((values.get("style") or "").lower().split())
        hidden = (
            self.hidden
            or tag == "ix:hidden"
            or ("display:none" in style or "visibility:hidden" in style or "hidden" in values)
        )
        if tag not in _VOID:
            self.stack.append((tag, namespace, hidden))
        prefix, _, local = tag.partition(":")
        uri = namespace.get(prefix)
        if self.nodes or (local in self.resources and uri == "http://www.xbrl.org/2003/instance"):
            node: dict[str, Any] = {
                "tag": tag,
                "namespace": uri,
                "attributes": list(attrs),
                "namespaces": namespace,
                "text": "",
                "children": [],
            }
            if self.nodes:
                self.nodes[-1]["children"].append(node)
            else:
                self.resource_kind, self.resource_id = local, values.get("id")
            self.nodes.append(node)
        if local == "nonfraction" and uri in {
            "http://www.xbrl.org/2013/inlineXBRL",
            "http://www.xbrl.org/2008/inlineXBRL",
        }:
            self.fact = {
                "attributes": list(attrs),
                "namespaces": namespace,
                "hidden": hidden,
                "text": "",
                "tag_namespace": uri,
            }

    def data(self, value: str) -> None:
        if self.nodes:
            self.nodes[-1]["text"] += value
        if self.fact is not None:
            self.fact["text"] += value

    def end(self, tag: str) -> None:
        if self.nodes and self.nodes[-1]["tag"] == tag:
            node = self.nodes.pop()
            if not self.nodes and self.resource_kind and self.resource_id:
                self.resources[self.resource_kind].setdefault(self.resource_id, []).append(node)
                self.resource_kind, self.resource_id = None, None
        if tag.endswith(":nonfraction"):
            self.fact = None
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def evidence(
        self, cells: dict[tuple[int, int], list[dict[str, Any]]]
    ) -> InlineSourceEvidence | None:
        if not cells:
            return None
        contexts = {
            dict(b["attributes"]).get("contextref") for bindings in cells.values() for b in bindings
        }
        units = {
            dict(b["attributes"]).get("unitref") for bindings in cells.values() for b in bindings
        }
        return InlineSourceEvidence(
            cells=cells,
            contexts={k: v for k, v in self.resources["context"].items() if k in contexts},
            units={k: v for k, v in self.resources["unit"].items() if k in units},
        )
