"""Namespace checks shared by ESEF ingestion and evidence verification."""

import re

INLINE_XBRL = "http://www.xbrl.org/2013/inlineXBRL"
XHTML = "http://www.w3.org/1999/xhtml"

_ROOT = re.compile(rb"<html\b[^>]*>", re.ASCII)
_ESEF = re.compile(r"https?://www\.esma\.europa\.eu/taxonomy/\d{4}-\d{2}-\d{2}/esef_cor")
_IFRS = re.compile(r"https?://xbrl\.ifrs\.org/taxonomy/\d{4}-\d{2}-\d{2}/ifrs-full")


def esef_namespace(uri: str) -> bool:
    return _ESEF.fullmatch(uri) is not None


def ifrs_namespace(uri: str) -> bool:
    return _IFRS.fullmatch(uri) is not None


def looks_like_esef(data: bytes) -> bool:
    root = _ROOT.search(data[:4096])
    if root is None:
        return False
    declarations = set(
        re.findall(rb"""\bxmlns(?::[\w.-]+)?\s*=\s*["']([^"']+)["']""", root.group())
    )
    return {XHTML.encode(), INLINE_XBRL.encode()} <= declarations and any(
        esef_namespace(uri.decode("ascii", errors="replace")) for uri in declarations
    )
