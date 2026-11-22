# -*- coding: utf-8 -*-
"""
main.py —— 实验一统一入口（词法分析器 + 正规式→最简 DFA + 代码自扫描）

子命令：
    scan    <文件> [--errors-only] [--table] [--dot 前缀]
            扫描源程序文件，打印 token 二元组序列与词法错误清单。
    regex   "<正规式>" --alphabet <字母表> [--dot 前缀]
            探索实验（一）：正规式 → NFA → DFA → 最简 DFA，打印状态转换表。
    selfscan
            用词法分析器扫描本程序包的全部 Python 源文件（真实代码规模），
            打印 token 数量与种类分布统计。
    demo    [--out 目录]
            生成实验报告所需的全部文本证据（样例扫描、错误样例、正规式
            三张表、DOT 图），写入目录，便于核对与存档。

示例：
    python main.py scan "../tests/sample_ok.c"
    python main.py scan "../tests/sample_errors.c"
    python main.py regex "(a|b)*abb" --alphabet ab
    python main.py selfscan
    python main.py demo --out ../docs
"""

import argparse
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")     # Windows 控制台中文/ε 输出

from tokens import syn_name, SYN_NUM, SYN_EOF
from scanner import Scanner, format_tokens, pretty_table, read_source
import regex2dfa


# ---------------------------------------------------------------------------
# 子命令：scan —— 扫描源程序文件
# ---------------------------------------------------------------------------
def cmd_scan(args):
    src = read_source(args.file)
    sc = Scanner(src, args.file)
    toks, errs = sc.tokenize()
    real = [t for t in toks if t.syn != SYN_EOF]     # 不含 EOF 的统计

    if not args.errors_only:
        if args.table:
            print(pretty_table(toks))
        else:
            print("== token 二元组序列（syn, token 或 value）==")
            print(format_tokens(toks))
        print(f"\n== 统计 == 共 {len(real)} 个单词 + 1 个 EOF，"
              f"词法错误 {len(errs)} 处")

    if errs:
        print("\n== 词法错误清单 ==")
        for e in errs:
            print(e)
    else:
        if args.errors_only:
            print(f"{args.file}: 无词法错误")
        else:
            print("\n无词法错误。")
    return 0 if not errs else 2


def parse_alphabet(spec):
    """
    解析字母表参数：
      - 含逗号：按逗号分隔，每个片段是一个符号 → "letter,digit"、"[A-Z],[a-z]"
      - 不含逗号：每个字符各是一个符号 → "ab" 等价于 a,b
    """
    if "," in spec:
        symbols = [s.strip() for s in spec.split(",") if s.strip()]
    else:
        symbols = list(spec)
    if not symbols:
        raise ValueError("字母表为空")
    return symbols


# ---------------------------------------------------------------------------
# 子命令：regex —— 正规式→NFA→DFA→最简 DFA
# ---------------------------------------------------------------------------
def cmd_regex(args):
    alphabet = parse_alphabet(args.alphabet)
    result = regex2dfa.regex_to_min_dfa(args.pattern, alphabet)

    print(f"输入正规式： {args.pattern}")
    print(f"字母表 Σ = {{{', '.join(alphabet)}}}")
    print()
    print(result["text_nfa"])
    print()
    print(result["text_dfa"])
    print()
    print(result["text_mdfa"])
    print()

    # 状态数对照：展示最小化压缩效果
    n_nfa = result["nfa"].n_states
    n_dfa = len(result["dfa"].labels)
    n_min = len(result["mdfa"].labels)
    print(f"状态数对照：NFA {n_nfa} 个 → 确定化 {n_dfa} 个 → 最小化 {n_min} 个")

    # 附带自检：几个典型串的接受情况
    samples = getattr(args, "check", None) or []
    for s in samples:
        ok = regex2dfa.accept_language(result["mdfa"], s)
        print(f"  自检：最简 DFA {'接受' if ok else '拒绝'} 串 {s!r}")

    if args.dot:
        for key, suffix in (("dot_nfa", "nfa"), ("dot_dfa", "dfa"),
                            ("dot_mdfa", "mdfa")):
            path = f"{args.dot}_{suffix}.dot"
            with open(path, "w", encoding="utf-8") as f:
                f.write(result[key])
            print(f"已写出 {path}")
    return 0


# ---------------------------------------------------------------------------
# 子命令：selfscan —— 用本词法分析器扫描本程序包自身源码
# ---------------------------------------------------------------------------
def cmd_selfscan(args):
    here = os.path.dirname(os.path.abspath(__file__))
    py_files = sorted(f for f in os.listdir(here) if f.endswith(".py"))
    total, per_syn, err_total = 0, {}, 0
    for name in py_files:
        sc = Scanner(read_source(os.path.join(here, name)), name)
        toks, errs = sc.tokenize()
        real = [t for t in toks if t.syn != SYN_EOF]
        total += len(real)
        err_total += len(errs)
        for t in real:
            per_syn[t.syn] = per_syn.get(t.syn, 0) + 1
        print(f"  {name:<14} {len(real):>5} 个单词，{len(errs)} 处错误")

    print(f"\n合计：{len(py_files)} 个源文件、{total} 个单词、{err_total} 处词法错误")
    print("\n各单词种类分布（按出现次数降序，仅列前 12 类）：")
    for syn, cnt in sorted(per_syn.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {syn_name(syn):<8} {cnt:>5} 次")
    return 0


# ---------------------------------------------------------------------------
# 子命令：demo —— 一次性生成实验报告所需的全部文本证据
# ---------------------------------------------------------------------------
def cmd_demo(args):
    out = args.out or "."
    os.makedirs(out, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    tests = os.path.normpath(os.path.join(here, "..", "tests"))

    def save(name, text):
        path = os.path.join(out, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"  已写出 {path}")

    # 1) 样例程序扫描
    ok_file = os.path.join(tests, "sample_ok.c")
    sc = Scanner(read_source(ok_file), "sample_ok.c")
    toks, errs = sc.tokenize()
    real = [t for t in toks if t.syn != SYN_EOF]
    body = ["== 源程序 sample_ok.c ==", read_source(ok_file).rstrip(), "",
            "== token 二元组序列 ==",
            format_tokens(toks), "",
            f"== 统计 == {len(real)} 个单词 + EOF，词法错误 {len(errs)} 处"]
    save("demo_scan_ok.txt", "\n".join(body))

    # 2) 错误样例扫描
    err_file = os.path.join(tests, "sample_errors.c")
    sc2 = Scanner(read_source(err_file), "sample_errors.c")
    toks2, errs2 = sc2.tokenize()
    body = ["== 源程序 sample_errors.c ==", read_source(err_file).rstrip(), "",
            "== token 二元组序列（尽力恢复后仍能产出后续单词）==",
            format_tokens(toks2), "",
            "== 词法错误清单 =="]
    body += [str(e) for e in errs2]
    save("demo_scan_errors.txt", "\n".join(body))

    # 3) 规模样例扫描（大型文件：完整统计 + 前 300 个 token 片段）
    big_file = os.path.join(tests, "sample_big.c")
    if not os.path.exists(big_file):
        import subprocess as _sp
        _sp.run([sys.executable, os.path.join(tests, "gen_big_c.py"), big_file],
                check=True, capture_output=True)
    big_src = read_source(big_file)
    sc3 = Scanner(big_src, "sample_big.c")
    toks3, errs3 = sc3.tokenize()
    real3 = [t for t in toks3 if t.syn != SYN_EOF]
    body = [f"== 规模样例 sample_big.c：{big_src.count(chr(10)) + 1} 行、"
            f"{len(big_src)} 字符、{len(real3)} 个单词、{len(errs3)} 处词法错误 ==", "",
            "== token 序列片段（前 300 个）==",
            format_tokens(real3[:300]), "",
            f"……（其余 {len(real3) - 300} 个单词略）"]
    save("demo_scan_big.txt", "\n".join(body))

    # 4) 正规式三张表 + DOT（用报告正文采用的例子）
    for pat, alpha_spec, tag in [(r"(a|b)*abb", "ab", "abb"),
                                 (r"letter(letter|digit)*",
                                  "letter,digit", "identifier")]:
        alpha = parse_alphabet(alpha_spec)
        res = regex2dfa.regex_to_min_dfa(pat, alpha)
        body = [f"输入正规式： {pat}", f"字母表 Σ = {{{', '.join(alpha)}}}", "",
                res["text_nfa"], "", res["text_dfa"], "", res["text_mdfa"], "",
                f"状态数：NFA {res['nfa'].n_states} → DFA {len(res['dfa'].labels)}"
                f" → 最简 {len(res['mdfa'].labels)}"]
        # 附：子集构造的对应关系（DFA 状态 -> NFA 状态集合）
        body += ["", "== 子集构造对应关系（DFA 状态 -> NFA 状态集合）=="]
        body += [f"  {name} = {subset}"
                 for name, subset in sorted(res["dfa_subset_names"].items())]
        save(f"demo_regex_{tag}.txt", "\n".join(body))
        for key, suffix in (("dot_nfa", "nfa"), ("dot_dfa", "dfa"),
                            ("dot_mdfa", "mdfa")):
            save(f"demo_{tag}_{suffix}.dot", res[key])

    return 0


# ---------------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(description="实验一：词法分析 + 正规式→最简 DFA")
    sub = p.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("scan", help="扫描源程序文件")
    p1.add_argument("file")
    p1.add_argument("--errors-only", action="store_true", help="只输出错误清单")
    p1.add_argument("--table", action="store_true", help="输出四元组详细表")
    p1.set_defaults(func=cmd_scan)

    p2 = sub.add_parser("regex", help="正规式 → NFA → DFA → 最简 DFA")
    p2.add_argument("pattern")
    p2.add_argument("--alphabet", required=True, help="字母表，如 ab")
    p2.add_argument("--dot", default=None, help="DOT 图输出前缀")
    p2.add_argument("--check", nargs="*", default=None, help="自检串列表")
    p2.set_defaults(func=cmd_regex)

    p3 = sub.add_parser("selfscan", help="扫描本程序包源码并统计")
    p3.set_defaults(func=cmd_selfscan)

    p4 = sub.add_parser("demo", help="生成实验报告全部文本证据")
    p4.add_argument("--out", default=None)
    p4.set_defaults(func=cmd_demo)
    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    raise SystemExit(args.func(args))
