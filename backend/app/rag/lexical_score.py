"""保守压缩数据库生成的无修饰 OR 根评分词项；不改过滤查询。"""

from __future__ import annotations

import re
from dataclasses import dataclass

_TOKEN = re.compile(r"'(?:[^'\\]|\\.|'')*'|[()&|]|\S")


@dataclass(frozen=True)
class ScoreQuery:
    value: str
    original_operands: int
    unique_operands: int
    reduced: bool
    reason: str


def unique_or_score_query(value: str) -> ScoreQuery:
    """PG16 ts_rank 的 OR 路径仅使用排序去重后的 QueryOperands。

    输入只能是 PG 输出的 tsquery 文本。带 NOT、权重、前缀、短语或 AND
    根时保留原值；过滤始终使用原 tsquery。本函数不解析用户原始问句。
    输出词项保留 PG 的引号和转义，全部经 SQL 参数绑定。
    """
    operands = []
    operators = []
    depth = 0
    invalid = False
    for match in _TOKEN.finditer(value):
        piece = match.group()
        if piece.startswith("'") and piece.endswith("'") and len(piece) >= 2:
            operands.append(piece)
        elif piece == "(":
            depth += 1
        elif piece == ")":
            depth -= 1
            invalid |= depth < 0
        elif piece in {"&", "|"}:
            operators.append((depth, piece))
        else:
            invalid = True
    original = len(operands)
    unique = sorted(set(operands))
    if invalid or depth != 0 or not operands:
        return ScoreQuery(value, original, len(unique), False, "unsupported_syntax")
    if not operators or "|" not in {op for d, op in operators if d == min(x[0] for x in operators)}:
        return ScoreQuery(value, original, len(unique), False, "non_or_root")
    if original == len(unique):
        return ScoreQuery(value, original, len(unique), False, "already_unique")
    return ScoreQuery(" | ".join(unique), original, len(unique), True, "duplicate_or_operands")
