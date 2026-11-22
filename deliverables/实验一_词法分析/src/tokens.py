# -*- coding: utf-8 -*-
"""
tokens.py —— 词法分析器的公共定义模块

本模块集中定义三类公共内容，供词法分析器（scanner.py）与正规式分析器
（regex2dfa.py）共同使用：

  1. 单词种别码（syn）：实验指导书中给出的关键字、操作符/标点、常量与
     标识符的种别码表；指导书未列出的操作符在 41 号之后自行扩展。
  2. 种别码 -> 名字 的反查表：输出 token 序列时可读性更好。
  3. Token 二元组 / 词法错误 LexError 的数据结构。

设计说明：
  - 指导书要求输出"二元组（syn, token 或 value）"，本实现用一个 Token
    数据类同时携带 syn（种别码）、text（单词自身字符串）与 value（数值
    常量的数值），信息只会更多不会更少。
  - 错误信息中除种别码外还记录了行号、列号与出错上下文，便于定位。
"""

from dataclasses import dataclass


# ---------------------------------------------------------------------------
# 一、单词种别码表（syn 编码）
# ---------------------------------------------------------------------------
# 关键字与标识符/常量区域沿用指导书给定的编号，扩展的种别码从 41 开始，
# 保证与指导书样例输出（如 (4,if) (10,x) (35,>) …）完全一致。
KEYWORDS = {
    "main":   1, "int":    2, "char":   3, "if":     4, "else":   5,
    "for":    6, "while":  7, "return": 8, "void":   9,
}

SYN_ID     = 10    # 标识符 ID
SYN_NUM    = 20    # 数值常量 NUM（整型/双精度共用，具体区分数值本身可判）
SYN_STRING = 50    # 字符串常量 STRING
SYN_EOF    = 0     # 文件结束（输入指针到达末尾后的终止标识）
SYN_ERROR  = -1    # 词法错误（非法字符等）

# 操作符/标点：指导书表 21~40 + 41 之后的扩展部分
OPERATORS = {
    "=":  21, "+":  22, "-":  23, "*":  24, "/":  25,
    "(":  26, ")":  27, "[":  28, "]":  29, "{":  30,
    "}":  31, ",":  32, ":":  33, ";":  34, ">":  35,
    "<":  36, ">=": 37, "<=": 38, "==": 39, "!=": 40,
    # ---- 以下为自行扩展的操作符（自定种别码，从 41 开始）----
    ".":  41, "%":  42, "!":  43, "&":  44, "|":  45,
    "^":  46, "~":  47, "?":  48, "&&": 51, "||": 52,
    "++": 53, "--": 54, "+=": 55, "-=": 56, "*=": 57, "/=": 58,
    "->": 59, "::": 60, "<<": 61, ">>": 62,
}

# 多字符操作符按"最长匹配优先"扫描，这里按长度倒序排列，
# 保证 ">=" 不会被拆成 ">" 与 "="。
OPERATORS_BY_LEN = sorted(OPERATORS, key=len, reverse=True)

# 全部种别码 -> 名字（输出与调试用；关键字用原文名字代替）
SYN_NAMES = {v: k for k, v in OPERATORS.items()}
SYN_NAMES.update({
    SYN_EOF:    "EOF",
    SYN_ID:     "ID",
    SYN_NUM:    "NUM",
    SYN_STRING: "STRING",
    SYN_ERROR:  "ERROR",
})

# 全部关键字（供正则式描述用）
KEYWORD_LIST = list(KEYWORDS.keys())


def syn_name(syn):
    """种别码 -> 可读名字（未知种别码原样返回数字）。"""
    return SYN_NAMES.get(syn, str(syn))


# ---------------------------------------------------------------------------
# 二、Token 与词法错误的数据结构
# ---------------------------------------------------------------------------
@dataclass
class Token:
    """一个词法单元：二元组 (syn, token 或 value) 的载体。

    字段：
      syn    —— 单词种别码
      text   —— 单词自身字符串（如 "if"、"x"、"3.14"）
      value  —— 数值常量的数值（NUM 时有效，整型 int / 浮点 float）
      line   —— 单词所在行号（从 1 开始）
      col    —— 单词起始列号（从 1 开始）
    """
    syn: int
    text: str
    value: object = None
    line: int = 0
    col: int = 0

    def pair(self):
        """按指导书要求返回二元组：数值常量用 value，其余用单词自身串。"""
        if self.syn == SYN_NUM:
            return (self.syn, self.value)
        return (self.syn, self.text)

    def pretty(self):
        """人类可读的展示形式，如 (4,if) / (20,9)。"""
        syn, val = self.pair()
        return f"({syn},{val})"


@dataclass
class LexError:
    """一条词法错误记录。"""
    line: int          # 出错行号
    col: int           # 出错列号
    message: str       # 错误说明
    context: str = ""  # 出错处附近的源程序文本（便于人工复核）

    def __str__(self):
        return f"[词法错误] 第 {self.line} 行 第 {self.col} 列：{self.message}　近处文本: {self.context!r}"
