"""保守消去原生 tsquery 的 OR 根重复词项及被单词项吸收的 AND 分支。"""

from __future__ import annotations

import re

_TOKEN = re.compile(r"'(?:[^'\\]|\\.|'')*'|[()&|]|\S")
_ATOM = re.compile(r"'(?:[^'\\]|\\.|'')*'")


def _strip(tokens: list[str]) -> list[str]:
    while len(tokens) > 2 and tokens[0] == "(" and tokens[-1] == ")":
        depth = 0
        for i, lexeme in enumerate(tokens):
            depth += (lexeme == "(") - (lexeme == ")")
            if depth == 0 and i != len(tokens) - 1:
                return tokens
        tokens = tokens[1:-1]
    return tokens


def _split(tokens: list[str], operator: str) -> list[list[str]]:
    parts, start, depth = [], 0, 0
    for i, lexeme in enumerate(tokens):
        depth += (lexeme == "(") - (lexeme == ")")
        if lexeme == operator and depth == 0:
            parts.append(tokens[start:i])
            start = i + 1
    return [*parts, tokens[start:]]


def absorbed_or_filter(value: str) -> str:
    """只接收 PostgreSQL 原生序列化查询；未知语法原样保留。

    A OR (A AND B) == A。只消去全部由裸词项构成的 AND 分支；
    独立 OR 词项原引号、转义及空白保留。评分必须继续使用原独立评分查询。
    """
    tokens = _TOKEN.findall(value)
    depth = 0
    for lexeme in tokens:
        if _ATOM.fullmatch(lexeme) or lexeme in {"&", "|"}:
            continue
        depth += (lexeme == "(") - (lexeme == ")")
        if lexeme not in {"(", ")"} or depth < 0:
            return value
    if depth:
        return value
    parts = [_strip(part) for part in _split(_strip(tokens), "|")]
    if len(parts) < 2:
        return value
    atoms = {part[0] for part in parts if len(part) == 1 and _ATOM.fullmatch(part[0])}
    if not atoms:
        return value
    for part in parts:
        conjuncts = [_strip(p) for p in _split(part, "&")]
        if any(len(p) != 1 or not _ATOM.fullmatch(p[0]) for p in conjuncts):
            return value
        if len(conjuncts) > 1 and not atoms.intersection(p[0] for p in conjuncts):
            return value  # 非吸收的 AND 保留原结构，避免改变未知路径。
    return " | ".join(sorted(atoms))
