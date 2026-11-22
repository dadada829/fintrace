# -*- coding: utf-8 -*-
"""
regex2dfa.py —— 探索实验（一）：依据正规式构造最简 DFA

功能（对应指导书"探索部分实验要求（一）"）：
  输入：任意一个正规式（仅包含 连接·、或|、闭包* 三种运算，可加括号）
  输出：
    1. 依据等价规则（Thompson 构造法）构造的 NFA 状态转换表 / 初态、终态；
    2. 确定化（子集构造法）后的 DFA 状态转换表 / 初态、终态；
    3. 最小化（Hopcroft 划分细化算法）后的最简 DFA 状态转换表 / 初态、终态；
    4. 三种自动机的状态转换图（Graphviz DOT 文本；本程序同时打印
       字符画形式，便于直接粘贴到实验报告）。

三段核心算法：
  ① Thompson 构造法：正则表达式 → NFA
       a      : q0 --a--> q1
       r·s    : N(r) 终态与 N(s) 初态用 ε 连接
       r|s    : 新初态 ε→ N(r)/N(s) 两初态，两终态 ε→ 新终态
       r*     : 新初态与终态，ε 直通、ε 回边，闭包语义
  ② 子集构造法：NFA → DFA
       状态 = NFA 状态的 ε-闭包集合；对每个集合与每个字母求后继集合；
       含 NFA 终态的集合是 DFA 终态。
  ③ Hopcroft 划分细化：DFA → 最简 DFA
       初始划分 {终态集, 非终态集}；对每个分组，按"各状态到达的分组"细分，
       直到不能细分为止；每个分组取一个代表即为最简 DFA 的一个状态。

命令行用法：
    python main.py regex "<正规式>" --alphabet <字母表>
    例：python main.py regex "(a|b)*abb" --alphabet ab
"""

from collections import deque

EPS = ""          # 空串 ε 在状态转换表中用空串表示（打印时显示为 ε）


# ===========================================================================
# 第一部分：正规式解析（递归下降）——得到语法树（只含 | . * 三种运算）
# ===========================================================================
class RegexSyntaxError(Exception):
    """正规式书写错误。"""


class Node:
    """语法树结点。kind ∈ {sym, concat, alt, star}。"""
    def __init__(self, kind, left=None, right=None, sym=None):
        self.kind = kind
        self.left = left      # concat/alt 的左子；star 的子结点
        self.right = right    # concat/alt 的右子
        self.sym = sym        # kind == 'sym' 时的单字符


class RegexParser:
    """
    递归下降解析器。文法（优先级由低到高）：
        alt    := concat ('|' concat)*
        concat := star+                     （相邻因子直接串接，表示连接）
        star   := primary '*'*
        primary:= '(' alt ')' | 字母表字符
    连接运算没有显式运算符，靠相邻排列隐式表示（标准写法）。

    字母表元素可以是单字符（如 a、b），也可以是多字符记号（如 letter、
    digit、[A-Z]）——这样就能直接描述"标识符 = 字母(字母|数字)*"这类
    教材上常见的抽象规则。读取因子时按"最长符号优先"匹配字母表，
    避免 letter 被误解析成 6 个单字符的串接。
    """

    def __init__(self, pattern, alphabet):
        self.pat = pattern
        self.pos = 0
        # 符号表按长度倒序：position 处优先匹配最长符号
        self.symbols = sorted(set(s for s in alphabet if s != ""),
                              key=len, reverse=True)
        self.cur = None                   # 预读缓存: (kind, value) 或 None
        self._advance()

    # -------- 词法预读（每次取一个"记号"：字母表符号 / 元字符） --------
    def _advance(self):
        if self.pos >= len(self.pat):
            self.cur = None
            return
        # 1) 最长符号优先：与字母表中的多字符记号匹配
        for sym in self.symbols:
            if self.pat.startswith(sym, self.pos):
                self.cur = ("sym", sym)
                self.pos += len(sym)
                return
        # 2) 反斜杠转义：\* \( \| 等取字面值
        c = self.pat[self.pos]
        if c == "\\":
            if self.pos + 1 >= len(self.pat):
                raise RegexSyntaxError("正规式末尾出现孤立的反斜杠 '\\'")
            self.cur = ("sym", self.pat[self.pos + 1])
            self.pos += 2
            return
        # 3) 元字符
        if c in "()|*":
            self.cur = ("op", c)
            self.pos += 1
            return
        if c == ".":                       # 连接号（可省略，仅归一化）
            self.cur = ("dot", c)
            self.pos += 1
            return
        # 4) 其它单字符按字面符号处理（是否在字母表内由调用方校验）
        self.cur = ("sym", c)
        self.pos += 1

    def parse(self):
        node = self._alt()
        if self.cur is not None:
            raise RegexSyntaxError(f"正规式在位置 {self.pos} 附近有多余字符 "
                                   f"{self.cur[1]!r}（可能是括号不配对）")
        return node

    def _alt(self):
        left = self._concat()
        while self.cur is not None and self.cur == ("op", "|"):
            self._advance()
            right = self._concat()
            left = Node("alt", left, right)
        return left

    def _concat(self):
        left = self._star()
        while self._starts_factor():
            right = self._star()
            left = Node("concat", left, right)
        return left

    def _starts_factor(self):
        """当前字符能否作为一个新因子的开头（用于隐式连接）。"""
        if self.cur is None:
            return False
        kind, c = self.cur
        if kind == "sym":
            return True
        if kind == "dot":                 # 显式连接号
            return True
        if kind == "op" and c == "(":
            return True
        return False                      # '|' ')' '*' 不是因子开头

    def _star(self):
        node = self._primary()
        while self.cur is not None and self.cur == ("op", "*"):
            self._advance()
            node = Node("star", node)
        return node

    def _primary(self):
        if self.cur is None:
            raise RegexSyntaxError("正规式意外结束（缺少因子）")
        kind, c = self.cur
        if kind == "sym":
            self._advance()
            return Node("sym", sym=c)
        if kind == "dot":                 # 显式连接号：吃掉，交由上层连接
            self._advance()
            return self._primary()
        if kind == "op":
            if c == "(":
                self._advance()
                node = self._alt()
                if self.cur is None or self.cur != ("op", ")"):
                    raise RegexSyntaxError("括号不配对：缺少右括号 ')'")
                self._advance()
                return node
            raise RegexSyntaxError(f"位置 {self.pos} 处出现意外的元字符 {c!r}")
        raise RegexSyntaxError("无法解析的字符")


# ===========================================================================
# 第二部分：Thompson 构造法 —— 正规式 → NFA
# ===========================================================================
class NFA:
    def __init__(self):
        self.trans = {}          # (state, symbol) -> list[state]；symbol 为 EPS 表示 ε
        self.start = None
        self.accept = None
        self.n_states = 0        # 用到过的状态总数（编号 0..n-1）
        self.alphabet = []       # 字母表（有序）

    def add_state(self):
        s = self.n_states
        self.n_states += 1
        return s

    def add_edge(self, s, sym, t):
        self.trans.setdefault((s, sym), []).append(t)

    def epsilon_closure(self, states):
        """ε-闭包：从集合 states 出发经任意条 ε 边可达的全部状态。"""
        stack = list(states)
        seen = set(states)
        while stack:
            s = stack.pop()
            for t in self.trans.get((s, EPS), []):
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
        return frozenset(seen)

    def move(self, states, sym):
        """move(集合, 字母)：集合中所有状态经该字母边一步可达的状态集。"""
        out = set()
        for s in states:
            out.update(self.trans.get((s, sym), []))
        return frozenset(out)


class Fragment:
    """Thompson 构造的中间结果：一小段 NFA 的 (初态, 终态)。"""
    def __init__(self, start, accept):
        self.start = start
        self.accept = accept


class ThompsonBuilder:
    def __init__(self, alphabet):
        self.nfa = NFA()
        self.nfa.alphabet = list(alphabet)

    def build(self, node):
        self.nfa.start, self.nfa.accept = None, None
        frag = self._build(node)
        self.nfa.start, self.nfa.accept = frag.start, frag.accept
        return self.nfa

    def _build(self, node):
        if node.kind == "sym":
            # 单字符：q0 --c--> q1
            s, t = self.nfa.add_state(), self.nfa.add_state()
            self.nfa.add_edge(s, node.sym, t)
            return Fragment(s, t)

        if node.kind == "concat":
            # 连接：左段终态 ε→ 右段初态
            left = self._build(node.left)
            right = self._build(node.right)
            self.nfa.add_edge(left.accept, EPS, right.start)
            return Fragment(left.start, right.accept)

        if node.kind == "alt":
            # 或：新初态 ε→ 两段初态；两段终态 ε→ 新终态
            left = self._build(node.left)
            right = self._build(node.right)
            s, t = self.nfa.add_state(), self.nfa.add_state()
            self.nfa.add_edge(s, EPS, left.start)
            self.nfa.add_edge(s, EPS, right.start)
            self.nfa.add_edge(left.accept, EPS, t)
            self.nfa.add_edge(right.accept, EPS, t)
            return Fragment(s, t)

        if node.kind == "star":
            # 闭包：新初态 ε→ 子段初态、ε→ 新终态；子段终态 ε→ 子段初态、ε→ 新终态
            sub = self._build(node.left)
            s, t = self.nfa.add_state(), self.nfa.add_state()
            self.nfa.add_edge(s, EPS, sub.start)
            self.nfa.add_edge(s, EPS, t)
            self.nfa.add_edge(sub.accept, EPS, sub.start)
            self.nfa.add_edge(sub.accept, EPS, t)
            return Fragment(s, t)

        raise ValueError(f"未知结点类型 {node.kind}")


# ===========================================================================
# 第三部分：子集构造法 —— NFA → DFA（确定化）
# ===========================================================================
class DFA:
    def __init__(self):
        self.trans = {}        # (state, symbol) -> state
        self.start = None
        self.accepts = set()
        self.alphabet = []
        self.labels = {}       # state -> 显示名（A, B, C, …）

    def label_states(self, prefix=""):
        """按发现顺序给状态编号：A、B、…、Z、AA、AB…"""
        def name(i):
            s, n = "", i
            while True:
                s = chr(ord("A") + n % 26) + s
                n = n // 26 - 1
                if n < 0:
                    return prefix + s
        for i, st in enumerate(sorted(self.trans_states(), key=self._order_key)):
            self.labels[st] = name(len(self.labels))
        return self

    def _order_key(self, st):
        """出于展示稳定性：初态在前，其余按内部表示排序。"""
        if isinstance(st, frozenset):
            key = tuple(sorted(st))
        elif isinstance(st, tuple):
            key = tuple(sorted(s for grp in st for s in tuple(grp)))
        else:
            key = (st,)
        return (0 if st == self.start else 1, key)

    def trans_states(self):
        states = {self.start} | set(self.accepts)
        for (s, _) in self.trans:
            states.add(s)
        for t in self.trans.values():
            states.add(t)
        return states


def determinize(nfa):
    """子集构造法：NFA → DFA。返回 DFA 对象（状态为 NFA 状态的 frozenset）。"""
    dfa = DFA()
    dfa.alphabet = list(nfa.alphabet)

    start = nfa.epsilon_closure({nfa.start})
    dfa.start = start
    work = deque([start])
    seen = {start}
    while work:
        cur = work.popleft()
        if nfa.accept in cur:
            dfa.accepts.add(cur)
        for a in dfa.alphabet:
            nxt = nfa.epsilon_closure(nfa.move(cur, a))
            if not nxt:                       # 空集：不建边（视为死状态）
                continue
            dfa.trans[(cur, a)] = nxt
            if nxt not in seen:
                seen.add(nxt)
                work.append(nxt)
    dfa.label_states()
    return dfa


# ===========================================================================
# 第四部分：Hopcroft 划分细化 —— DFA → 最简 DFA
# ===========================================================================
def minimize(dfa, remove_dead=True):
    """
    DFA 最小化：
      第 0 步（可选）：删除"不能到达任何终态"的死状态；这对识别语言没有影响。
      第 1 步：初始划分 Π = { 终态集, 非终态集 }；
      第 2 步：反复对每个分组 G 检查：若 G 中两个状态对某字母 a 的后继落在
              不同分组，就把 G 按"后继分组签名"细分；直到所有分组都稳定。
      第 3 步：每个稳定分组对应最简 DFA 的一个状态；含原初态的分组是新初态，
              含原终态的分组是新终态；分组间转移直接由代表状态决定。
    """
    states = dfa.trans_states()
    accepts = set(dfa.accepts)

    # ---- 第 0 步：删除死状态（不能到达终态的状态，删除后不改语言）----
    if remove_dead:
        alive = set(accepts)
        changed = True
        while changed:                         # 反向可达性传播
            changed = False
            for (s, _), t in dfa.trans.items():
                if t in alive and s not in alive:
                    alive.add(s)
                    changed = True
        states = {s for s in states if s in alive}

    # ---- 第 1 步：初始划分 ----
    parts = []
    acc_alive = [s for s in states if s in accepts]
    non_acc = [s for s in states if s not in accepts]
    if acc_alive:
        parts.append(set(acc_alive))
    if non_acc:
        parts.append(set(non_acc))

    # ---- 第 2 步：细化 ----
    changed = True
    while changed:
        changed = False
        idx = {s: i for i, grp in enumerate(parts) for s in grp}
        new_parts = []
        for grp in parts:
            buckets = {}
            for s in grp:
                # 签名：对每个字母，后继所在的分组号（无后继记为 -1）
                sig = tuple(idx.get(dfa.trans.get((s, a)), -1)
                            for a in dfa.alphabet)
                buckets.setdefault(sig, set()).add(s)
            new_parts.extend(buckets.values())
            if len(buckets) > 1:
                changed = True
        parts = new_parts

    # ---- 第 3 步：构造最简 DFA ----
    mdfa = DFA()
    mdfa.alphabet = list(dfa.alphabet)
    idx = {s: i for i, grp in enumerate(parts) for s in grp}
    for i, grp in enumerate(parts):
        rep = next(iter(grp))
        if rep == dfa.start or dfa.start in grp:
            mdfa.start = i
        if grp & accepts:
            mdfa.accepts.add(i)
        for a in mdfa.alphabet:
            t = dfa.trans.get((rep, a))
            if t is not None:
                mdfa.trans[(i, a)] = idx[t]
    mdfa.label_states()
    return mdfa


# ===========================================================================
# 输出：状态转换表、字符画、DOT 图
# ===========================================================================
def render_table(title, states, start, accepts, alphabet, trans,
                 show_epsilon=False, mark_map=None):
    """把状态转换表渲染成等宽文本（列对齐）。"""
    syms = ([EPS] if show_epsilon else []) + list(alphabet)
    syms = [s for s in syms if s != EPS or any(k[1] == EPS for k in trans)]
    header = ["状态"] + [f"{s if s != EPS else 'ε'}" for s in syms]
    rows = []
    for st in states:
        mark = " *" if st in accepts else ""
        if st == start:
            mark += " ←初态"
        name = (mark_map or {}).get(st, str(st))
        row = [f"{name}{mark}"]
        for a in syms:
            if isinstance(trans, dict) and (st, a) in trans:
                t = trans[(st, a)]
                row.append((mark_map or {}).get(t, str(t)))
            else:
                row.append("—")
        rows.append(row)
    widths = [max(len(r[i]) for r in [header] + rows)
              for i in range(len(header))]
    def fmt(r):
        return " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(r))
    lines = [f"【{title}】", fmt(header), "-+-".join("-" * w for w in widths)]
    lines += [fmt(r) for r in rows]
    lines.append("（* 表示终态；←初态 表示初态；— 表示无转移）")
    return "\n".join(lines)


def dfa_to_dot(dfa, title):
    """输出 Graphviz DOT 文本：圆圈=状态，双圈=终态，箭头=转移。"""
    lines = [f'digraph "{title}" {{', "  rankdir=LR;",
             '  node [shape=circle, fontsize=12];']
    for st, name in sorted(dfa.labels.items(), key=lambda kv: kv[1]):
        shape = "doublecircle" if st in dfa.accepts else "circle"
        lines.append(f'  "{name}" [shape={shape}];')
    if dfa.start is not None:
        lines.append('  "__start" [shape=point];')
        lines.append(f'  "__start" -> "{dfa.labels[dfa.start]}";')
    for (s, a), t in sorted(dfa.trans.items(),
                            key=lambda kv: (dfa.labels.get(kv[0][0], ""), kv[0][1])):
        lines.append(f'  "{dfa.labels[s]}" -> "{dfa.labels[t]}" [label="{a}"];')
    lines.append("}")
    return "\n".join(lines)


def nfa_to_dot(nfa, title):
    lines = [f'digraph "{title}" {{', "  rankdir=LR;",
             '  node [shape=circle, fontsize=12];']
    for s in range(nfa.n_states):
        shape = "doublecircle" if s == nfa.accept else "circle"
        lines.append(f'  "q{s}" [shape={shape}];')
    lines.append('  "__start" [shape=point];')
    lines.append(f'  "__start" -> "q{nfa.start}";')
    for (s, a), ts in sorted(nfa.trans.items()):
        label = a if a != EPS else "ε"
        for t in ts:
            lines.append(f'  "q{s}" -> "q{t}" [label="{label}"];')
    lines.append("}")
    return "\n".join(lines)


# ===========================================================================
# 顶层接口：一句话从正规式得到 NFA/DFA/最简 DFA 及全部输出文本
# ===========================================================================
def regex_to_min_dfa(pattern, alphabet):
    """
    输入正规式与字母表，返回 dict：
      nfa / dfa / mdfa 三个自动机对象，以及可直接打印的报告文本。
    """
    # 解析正规式 → 语法树（alphabet 传入解析器，支持 letter/digit 这类多字符符号）
    tree = RegexParser(pattern, alphabet).parse()

    # ① Thompson 构造 NFA
    nfa = ThompsonBuilder(alphabet).build(tree)

    # 检查正规式中用的字母都在字母表里
    used = {a for (_, a) in nfa.trans if a != EPS}
    outside = used - set(alphabet)
    if outside:
        raise RegexSyntaxError(f"正规式使用了不在字母表中的字符：{sorted(outside)}")

    # ② 确定化
    dfa = determinize(nfa)

    # ③ 最小化
    mdfa = minimize(dfa)

    # 渲染各表（NFA 状态名用 q0..qn；DFA 用 A..Z 顺序命名）
    nfa_names = {s: f"q{s}" for s in range(nfa.n_states)}
    nfa_states = list(range(nfa.n_states))
    # 一个状态对同一字母可能有多个后继，表格里用逗号合并显示
    nfa_trans = {(s, a): ",".join(nfa_names[t] for t in ts)
                 for (s, a), ts in nfa.trans.items()}

    dfa_states = sorted(dfa.trans_states(), key=dfa._order_key)
    mdfa_states = sorted(mdfa.trans_states(), key=mdfa._order_key)

    text_nfa = render_table(
        "① NFA 状态转换表（Thompson 构造，ε 表示空串转移）",
        nfa_states, nfa.start, {nfa.accept}, alphabet,
        nfa_trans, show_epsilon=True, mark_map=nfa_names)

    text_dfa = render_table(
        "② DFA 状态转换表（子集构造法确定化）",
        dfa_states, dfa.start, dfa.accepts, alphabet, dfa.trans,
        mark_map=dfa.labels)

    text_mdfa = render_table(
        "③ 最简 DFA 状态转换表（Hopcroft 划分细化）",
        mdfa_states, mdfa.start, mdfa.accepts, alphabet, mdfa.trans,
        mark_map=mdfa.labels)

    return {
        "nfa": nfa, "dfa": dfa, "mdfa": mdfa,
        "text_nfa": text_nfa,
        "text_dfa": text_dfa,
        "text_mdfa": text_mdfa,
        "dot_nfa": nfa_to_dot(nfa, "NFA"),
        "dot_dfa": dfa_to_dot(dfa, "DFA"),
        "dot_mdfa": dfa_to_dot(mdfa, "MinDFA"),
        # 内部集合信息（供实验报告展示子集构造的对应关系）
        "dfa_subset_names": {dfa.labels[s]: "{" + ",".join(f"q{i}" for i in sorted(s)) + "}"
                             for s in dfa_states},
        "nfa_eclosure": {s: sorted(nfa.epsilon_closure({s})) for s in nfa_states},
    }


def accept_language(dfa_or_mdfa, s):
    """
    用 DFA 模拟识别串 s：全部字符走完且停在终态则接受。

    字母表元素可能是多字符符号（如 letter、digit），因此先按"最长符号
    优先"把输入串切成符号序列再逐符号转移；存在无法切分的字符时拒绝。
    若 s 是符号列表/元组（如 ["letter","digit"]），则直接按符号序列模拟。
    """
    alphabet = dfa_or_mdfa.alphabet
    syms = sorted(alphabet, key=len, reverse=True)

    if isinstance(s, (list, tuple)):          # 已是符号序列
        tokens = list(s)
    else:
        tokens, i = [], 0
        while i < len(s):
            for sym in syms:
                if sym and s.startswith(sym, i):   # 最长符号优先
                    tokens.append(sym)
                    i += len(sym)
                    break
            else:
                return False                  # 出现字母表外的字符：拒绝

    st = dfa_or_mdfa.start
    for tok in tokens:
        if (st, tok) not in dfa_or_mdfa.trans:
            return False
        st = dfa_or_mdfa.trans[(st, tok)]
    return st in dfa_or_mdfa.accepts
