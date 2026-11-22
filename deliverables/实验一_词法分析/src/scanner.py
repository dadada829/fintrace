# -*- coding: utf-8 -*-
"""
scanner.py —— 基础实验：C 语言（扩展子集）词法分析器

功能（对应指导书"基本实验要求"）：
  1. 输入 C 语言源程序字符串（或源文件），输出二元组 (syn, token/value) 序列，
     并在嵌套/多行注释、字符串、数值常量等场景下正确断词；
  2. 识别关键字、带下划线的标识符、字符串常量、单行/多行注释、
     10 进制与 16 进制整型常量、带指数的双精度常量、全部操作符与标点；
  3. 检测词法错误并给出有意义的错误信息 + 行号 + 列号：
       - 非法字符（注释与字符串外的 @ # $ 等）
       - 字符串常量跨行未闭合
       - 多行注释未闭合
       - 16 进制整型常量 0x/0X 后缺少 16 进制数字
     （错误处理为选做项，本实现以"记录错误后尽力继续"的方式完成，
       保证一次编译能报出全部错误，而不是遇到第一个错误就停止。）

实现方法（关键设计，详见实验报告 4.1/4.2 节）：
  本扫描器采用"手写确定型有穷自动机（DFA）"方式实现：
    - 字符集划分：把字母/数字/下划线/空白/引号/各操作符首字符划分为若干
      "字符类"，扫描时先取字符类再进入分派表，等价于 DFA 的状态划分；
    - 最长匹配：操作符与数值常量按"尽可能长"的原则匹配（如 ">="、
      "12.5e-3"）；指导书规定 digits '.' digits* 恒为合法双精度数
      （0.12 与 12. 都合法），故数字后的小数点一律吸收进数值词；
    - 关键字在识别出标识符后查关键字表得到（"识别标识符→查表"是标准做法，
      等价于把关键字合并到 DFA 的接受状态上）。

命令行用法：
    python main.py scan  <源程序文件>              # 扫描文件并打印 token 序列
    python main.py scan  <源程序文件> --errors-only  # 只打印错误
    python main.py selfscan                        # 扫描本程序自身并打印统计
"""

from tokens import (
    Token, LexError,
    KEYWORDS, OPERATORS, OPERATORS_BY_LEN,
    SYN_ID, SYN_NUM, SYN_STRING, SYN_EOF, SYN_ERROR,
)

# 字符类判断用的小工具 ------------------------------------------------------
# 注意：_peek() 在输入耗尽时返回空串作为哨兵，因此这里所有判断都必须对空串
# 返回 False——否则 len(c)==1 的前提被破坏（例如 '' in "abc" 为 True）,
# 会让各"读到非数字才停"的循环在文件末尾无法退出。
def is_alpha(c):
    """字母（含下划线，标识符允许下划线开头）。"""
    return len(c) == 1 and (("a" <= c <= "z") or ("A" <= c <= "Z") or c == "_")

def is_digit(c):
    return len(c) == 1 and "0" <= c <= "9"

def is_hex_digit(c):
    return len(c) == 1 and (is_digit(c) or ("a" <= c <= "f") or ("A" <= c <= "F"))

def is_alnum(c):
    return is_alpha(c) or is_digit(c)


class Scanner:
    """C 语言子集词法分析器（手写 DFA）。"""

    def __init__(self, source, filename="<string>"):
        self.src = source              # 待扫描源程序全文
        self.filename = filename
        self.pos = 0                   # 当前扫描位置（下标）
        self.line = 1                  # 当前行号（从 1 开始）
        self.col = 1                   # 当前列号（从 1 开始）
        self.tokens = []               # 识别出的全部 token（不含错误）
        self.errors = []               # 全部词法错误

    # ------------------------------------------------------------------
    # 位置管理：所有字符前进都必须走 _advance，保证行列号始终正确
    # ------------------------------------------------------------------
    def _peek(self, k=0):
        """向前看第 k 个字符；越界返回空串（DFA 的"输入耗尽"哨兵）。"""
        i = self.pos + k
        return self.src[i] if i < len(self.src) else ""

    def _advance(self, n=1):
        """前进 n 个字符并维护行/列号。"""
        for _ in range(n):
            if self.pos >= len(self.src):
                return
            if self.src[self.pos] == "\n":
                self.line += 1
                self.col = 1
            else:
                self.col += 1
            self.pos += 1

    def _emit(self, syn, text, value=None, line=None, col=None):
        """产出一个 token（默认使用当前行列号；识别起始位置需在词首记录）。"""
        self.tokens.append(Token(syn, text, value,
                                 self.line if line is None else line,
                                 self.col if col is None else col))

    def _error(self, message, line, col, pos=None):
        """记录一条词法错误。

        pos 用于截取"错误附近的源文本"：默认用当前位置；对于"注释未闭合"
        这类要等到文件末尾才能发现、但报错位置应回到注释起点的错误，
        由调用方传入当时的扫描位置。
        """
        p = self.pos if pos is None else pos
        lo = max(0, p - 20)
        hi = min(len(self.src), p + 20)
        ctx = self.src[lo:hi].replace("\n", "\\n")
        self.errors.append(LexError(line, col, message, ctx))

    # ------------------------------------------------------------------
    # 空白与注释：连续跳过，不产生 token（指导书：空白符可忽略）
    # ------------------------------------------------------------------
    def skip_blank_and_comment(self):
        while True:
            c = self._peek()
            if c in (" ", "\t", "\r", "\n", "\f", "\v"):
                self._advance()                       # 空白：直接跳过
            elif c == "/" and self._peek(1) == "/":
                # 单行注释：// 直到行末（不含换行）
                self._advance(2)
                while self._peek() not in ("", "\n"):
                    self._advance()
            elif c == "/" and self._peek(1) == "*":
                # 多行注释：/* 直到 */，不允许嵌套（遇到嵌套的 /* 仅提示）
                start_line, start_col = self.line, self.col
                start_pos = self.pos
                self._advance(2)
                while True:
                    if self._peek() == "":
                        # 报错位置回到注释起点（此处才发现"到文件末尾都没闭合"）
                        self._error("多行注释未闭合（缺少结束的 */）",
                                    start_line, start_col, pos=start_pos)
                        return
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._advance(2)
                        break
                    if self._peek() == "/" and self._peek(1) == "*":
                        self._error("多行注释不允许嵌套（此处又出现了 /*）",
                                    self.line, self.col)
                        self._advance(2)              # 按普通字符继续，尽力恢复
                        continue
                    self._advance()
            else:
                return

    # ------------------------------------------------------------------
    # 各类单词的识别（DFA 各接受状态对应的动作）
    # ------------------------------------------------------------------
    def scan_identifier_or_keyword(self):
        """标识符：字母/下划线开头，后跟字母、数字、下划线；再查关键字表。"""
        line, col = self.line, self.col
        buf = []
        while is_alnum(self._peek()):
            buf.append(self._peek())
            self._advance()
        text = "".join(buf)
        # 关键字识别：先按标识符扫描、再查表（标准做法，等价于 DFA 合并终态）
        if text in KEYWORDS:
            self._emit(KEYWORDS[text], text, line=line, col=col)
        else:
            self._emit(SYN_ID, text, line=line, col=col)

    def scan_number(self):
        """
        数值常量（NUM）：整数（10/16 进制）与双精度数（可带指数）。

        语法规则（源自指导书）：
          16 进制整数：  0[xX][0-9a-fA-F]+
          10 进制整数：  [1-9][0-9]* | 0
          双精度数：     数字序列 '.' 数字序列? | '.' 数字序列  —— 小数点为必需
                         后接可选指数：[eE][+-] 数字+（指数符号必需）
          因此：.12 非法（无整数部分）；0.12、12. 合法；12E+2 非法（无小数点）；
               12.E+2 合法；尾数/指数前导 0 允许（如 0.5E+02）。

        实现要点：数字后的小数点按最长匹配一律吸收（"12."、"12.foo" 里的
        "12." 都是完整的合法双精度数）；指数部分整体可选但语法严格——
        "12E+2" 因缺小数点而不构成合法数值，会按规则拆成 12、E、+、2 四个
        单词（见自测用例）。
        """
        line, col = self.line, self.col
        start = self.pos

        # ---- 分支 1：16 进制整数 ----
        if self._peek() == "0" and self._peek(1) in ("x", "X"):
            self._advance(2)
            if not is_hex_digit(self._peek()):
                # 0x 后没有 16 进制数字：报错，按"0"与"x…"处理后继续
                self._error("16 进制整型常量 0x/0X 后缺少 16 进制数字", line, col)
                self.pos = start + 1              # 只消费 "0"
                self._emit(SYN_NUM, "0", 0, line, col)
                return
            buf = []
            while is_hex_digit(self._peek()):
                buf.append(self._peek())
                self._advance()
            text = self.src[start:self.pos]
            self._emit(SYN_NUM, text, int(text, 16), line, col)
            return

        # ---- 分支 2/3：10 进制整数或双精度数 ----
        # 先读整数部分（可能为空，如 ".5" 的写法？——指导书规定 .12 非法，
        # 即小数点前必须有数字，故整数部分必须非空）
        int_part = []
        while is_digit(self._peek()):
            int_part.append(self._peek())
            self._advance()

        is_double = False
        if self._peek() == ".":
            # 指导书：'一串数字' '.' '一串数字（或者没有）' 都是合法双精度数，
            # 即 digits '.' digits* 恒为合法数值词（0.12、12.、12.5 均合法）。
            # 按最长匹配原则，数字后的小数点一律吸收进本数值词。
            is_double = True
            self._advance()                       # 吃掉 '.'
            while is_digit(self._peek()):
                self._advance()

        if self._peek() in ("e", "E"):
            # 指数部分：10 进制小数点必须已出现（is_double），
            # 指数符号必须存在，后面必须跟至少一个数字
            n1, n2 = self._peek(1), self._peek(2)
            if is_double and n1 in ("+", "-") and is_digit(n2):
                self._advance()                   # 'e'/'E'
                self._advance()                   # 符号
                while is_digit(self._peek()):
                    self._advance()

        text = self.src[start:self.pos]
        # 数值转换：整型用 int(10)，双精度用 float
        value = float(text) if is_double else int(text, 10)
        self._emit(SYN_NUM, text, value, line, col)

    def scan_string(self):
        """
        字符串常量：一对双引号包围的一串字符，不能跨行，不能包含裸换行。
        允许转义序列 \\" \\\\ \\n 等（反斜杠引导下一个字符直接纳入字符串）。
        未闭合时报错："字符串常量跨行未闭合"。
        """
        line, col = self.line, self.col
        buf = ['"']
        self._advance()                            # 吃掉起始双引号
        while True:
            c = self._peek()
            if c == "":
                self._error("字符串常量未闭合（运行到文件末尾仍未出现右双引号）",
                            line, col)
                break
            if c == "\n":
                # 遇到换行，字符串不能跨行：报错并停止在本行末（不吞换行）
                self._error("字符串常量跨行未闭合（缺少右双引号）", line, col)
                break
            if c == "\\":
                # 转义序列：反斜杠与下一字符都算字符串内容
                buf.append(c)
                self._advance()
                if self._peek() == "" or self._peek() == "\n":
                    continue                       # 由下一轮循环报未闭合
                buf.append(self._peek())
                self._advance()
                continue
            if c == '"':
                buf.append(c)
                self._advance()
                break
            buf.append(c)
            self._advance()
        self._emit(SYN_STRING, "".join(buf), line=line, col=col)

    def scan_operator(self):
        """操作符/标点：按最长匹配优先从 OPERATORS_BY_LEN 中找出匹配项。"""
        line, col = self.line, self.col
        for op in OPERATORS_BY_LEN:
            if self.src.startswith(op, self.pos):
                self._advance(len(op))
                self._emit(OPERATORS[op], op, line=line, col=col)
                return True
        return False

    # ------------------------------------------------------------------
    # 主循环：一遍扫描产生全部 token 与错误
    # ------------------------------------------------------------------
    def tokenize(self):
        """扫描整个源程序；返回 (tokens, errors)。可重复调用（会重新扫描）。"""
        self.pos, self.line, self.col = 0, 1, 1
        self.tokens, self.errors = [], []

        while True:
            self.skip_blank_and_comment()
            c = self._peek()
            if c == "":
                break                              # 输入耗尽，扫描结束

            line, col = self.line, self.col
            if is_alpha(c):
                self.scan_identifier_or_keyword()
            elif is_digit(c):
                self.scan_number()                 # 数字后的小数点在内部吸收
            elif c == ".":
                # 走到这里说明 '.' 前面不是数字（否则已被 scan_number 吸收）
                if is_digit(self._peek(1)):
                    # 如 ".12"：小数点后紧跟数字却没有整数部分（指导书规定非法）
                    self._error("小数点前缺少整数部分（如 .12 不是合法的双精度数）",
                                line, col)
                    self._advance()                # 消费 '.'，继续扫描
                else:
                    # 其余 '.' 是扩展的单字符操作符（种别码 41），
                    # 如成员访问 member.x、a . b
                    self._emit(OPERATORS["."], ".", line=line, col=col)
                    self._advance()
            elif c == '"':
                self.scan_string()
            elif self.scan_operator():
                pass
            else:
                # 非法字符（注释与字符串之外）：@ # $ 等
                self._error(f"非法字符 {c!r}（不是 C 程序中的合法符号）",
                            line, col)
                self._advance()                    # 跳过该字符，继续扫描

        # 末尾附上 EOF 标记，便于语法分析器作为"输入结束"哨兵使用
        self._emit(SYN_EOF, "<EOF>", line=self.line, col=self.col)
        return self.tokens, self.errors


# ---------------------------------------------------------------------------
# 输出辅助函数
# ---------------------------------------------------------------------------
def format_tokens(tokens, per_line=6):
    """把 token 序列排成每行 per_line 个的紧凑格式（便于贴入实验报告）。"""
    lines, cur = [], []
    for t in tokens:
        cur.append(t.pretty())
        if len(cur) == per_line:
            lines.append(" ".join(cur))
            cur = []
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines)


def pretty_table(tokens):
    """输出更详细的四元组表：种别码 / 种别名 / 单词值 / 行号:列号。"""
    from tokens import syn_name
    rows = ["  syn  名称      单词或值            位置",
            "  ---  --------  ------------------  ---------"]
    for t in tokens:
        val = t.value if t.syn == SYN_NUM else t.text
        rows.append(f"  {t.syn:>3}  {syn_name(t.syn):<8}  {str(val):<18}  {t.line}:{t.col}")
    return "\n".join(rows)


def read_source(path):
    """读入源程序文件（UTF-8）。"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# 便于直接运行：python scanner.py <源文件>
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python scanner.py <源程序文件>")
        raise SystemExit(1)
    sc = Scanner(read_source(sys.argv[1]), sys.argv[1])
    toks, errs = sc.tokenize()
    print(format_tokens(toks))
    if errs:
        print("\n".join(str(e) for e in errs))
