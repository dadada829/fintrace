# -*- coding: utf-8 -*-
"""
test_experiment1.py —— 实验一自测脚本（无第三方依赖，直接 python 运行）

覆盖范围：
  一、词法分析器正确性
      1. 指导书示例串 "if x>9 x=2*x+1/3;" 的输出序列与种别码逐一比对；
      2. 关键字/标识符消歧（ifintthis、IF、ben/Ben、下划线标识符）；
      3. 数值常量边界（10/16 进制整型、双精度、12. 与 12.E+2 合法、
         .12 非法、12E+2 非合法数值）；
      4. 字符串与转义、注释（单行/多行、多行注释内不嵌套）；
      5. 错误样例文件：4 类错误的行号与错误数；
  二、探索实验（一）正规式 → NFA → DFA → 最简 DFA
      1. (a|b)*abb 的最简 DFA 恰为 4 个状态（教科书经典结论）；
      2. 最简 DFA 的接受语言与正规式语义一致（穷举长度 ≤ 6 的全部串）；
      3. 2 个符号的 a|b 等小例子的状态数；
  三、真实规模：约四千行纯 C 程序零错误扫描 + Python 源码(含中文注释)扫描。

运行：  python test_experiment1.py        # 全部用例
"""

import itertools
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from scanner import Scanner, read_source          # noqa: E402
from tokens import KEYWORDS, OPERATORS, SYN_EOF   # noqa: E402
import regex2dfa                                   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [通过] {name}")
    else:
        FAIL += 1
        print(f"  [失败] {name}  {detail}")


def scan(text):
    sc = Scanner(text, "<test>")
    toks, errs = sc.tokenize()
    return [t for t in toks if t.syn != SYN_EOF], errs


# ===========================================================================
# 一、词法分析器
# ===========================================================================
print("=" * 72)
print("一、基础词法分析器测试")
print("=" * 72)

print("\n1. 指导书示例：\"if x>9  x=2*x+1/3;\"")
toks, errs = scan("if x>9  x=2*x+1/3;")
got = [t.pair() for t in toks]
expect = [(4, "if"), (10, "x"), (35, ">"), (20, 9), (10, "x"), (21, "="),
          (20, 2), (24, "*"), (10, "x"), (22, "+"), (20, 1), (25, "/"),
          (20, 3), (34, ";")]
check("输出序列与指导书样例一致", got == expect, f"实际 {got}")
check("样例无词法错误", errs == [], str(errs))

print("\n2. 关键字与标识符消歧（空白/非词法单元分隔）")
for text, want in [
    ("if", [(4, "if")]),                      # 关键字
    ("IF", [(10, "IF")]),                     # 大小写敏感：IF 是标识符
    ("ben", [(10, "ben")]), ("Ben", [(10, "Ben")]),
    ("ifintthis", [(10, "ifintthis")]),       # 粘连：整体是一个标识符
    ("if(23this", [(4, "if"), (26, "("), (20, 23), (10, "this")]),
    ("_tmp", [(10, "_tmp")]),                 # 带下划线的标识符
]:
    toks, _ = scan(text)
    got = [t.pair() for t in toks]
    check(f"断词 {text!r} → {want}", got == want, f"实际 {got}")

print("\n3. 数值常量边界")
num_cases = [
    ("23", (20, 23)), ("0", (20, 0)),
    ("0x1F", (20, 31)), ("0Xff", (20, 255)),          # 16 进制
    ("3.14", (20, 3.14)),
    ("12.", (20, 12.0)),                               # 合法：尾数无小数部分
    ("12.2E+2", (20, 1220.0)),                         # 合法：带指数
    ("12.e-3", (20, 0.012)),                           # 合法：12.E+2 形式（尾数无小数位）
    ("0.5E+02", (20, 50.0)),                           # 前导 0 允许；E+02 即 ×10²
]
for text, want in num_cases:
    toks, errs = scan(text)
    got = toks[0].pair() if toks else None
    check(f"数值 {text!r} → {want}", got == want and not errs, f"实际 {got}, {errs}")

toks, _ = scan("12E+2")     # 非法双精度数：按 C 语言规则拆成 12 / E / + / 2
got = [t.pair() for t in toks]
check("12E+2 拆成 (20,12) (10,E) (22,+) (20,2)", got == [(20, 12), (10, "E"), (22, "+"), (20, 2)], f"实际 {got}")

toks, errs = scan(".12")    # .12 非法：报错并继续识别出 12
check(".12 触发'小数点前缺整数部分'错误", len(errs) == 1 and "小数点前" in errs[0].message,
      str(errs))

toks, errs = scan("12.foo")  # 最长匹配：12. 是合法双精度数（指导书），foo 是标识符
got = [t.pair() for t in toks]
check("12.foo 按最长匹配断为 (20,12.0) (10,foo)", got == [(20, 12.0), (10, "foo")] and not errs, f"实际 {got}, {errs}")

toks, errs = scan("int trail = 12.;")  # 典型场景：12. 后接分号
got = [t.pair() for t in toks]
check("12. 后接分号断为 (20,12.0) (34,;)（12. 是合法双精度数）",
      got == [(2, "int"), (10, "trail"), (21, "="), (20, 12.0), (34, ";")] and not errs,
      f"实际 {got}, {errs}")

toks, errs = scan("arr.length a.b")     # 非数字后的点号是扩展操作符 41
got = [t.pair() for t in toks]
check("成员访问 a.b 的点号断为 (41,.)",
      got == [(10, "arr"), (41, "."), (10, "length"), (10, "a"), (41, "."), (10, "b")] and not errs,
      f"实际 {got}, {errs}")

print("\n4. 字符串与注释")
toks, errs = scan('"hello" "a\\"b" "x\\\\y"')   # 含转义
check("字符串识别 3 个，允许 \\\" 与 \\\\",
      [t.syn for t in toks] == [50, 50, 50] and not errs, str(toks))

toks, errs = scan("int a=1; // 行注释\nint b=2; /* 多行\n注释 */ int c=3;")
check("注释被正确跳过（行/多行）",
      [t.pair() for t in toks] == [(2, "int"), (10, "a"), (21, "="), (20, 1), (34, ";"),
                                   (2, "int"), (10, "b"), (21, "="), (20, 2), (34, ";"),
                                   (2, "int"), (10, "c"), (21, "="), (20, 3), (34, ";")]
      and not errs, str(toks))

toks, errs = scan("a /* x /* y */ b")
check("多行注释内出现 /* 时给出'不允许嵌套'提示",
      any("不允许嵌套" in e.message for e in errs), str(errs))

print("\n5. 错误样例文件（4 类错误）")
err_src = read_source(os.path.join(HERE, "sample_errors.c"))
sc = Scanner(err_src, "sample_errors.c")
toks, errs = sc.tokenize()
kinds = [e.message for e in errs]
print("  实际错误清单：")
for e in errs:
    print(f"    {e}")
check("共报出 5 处错误（字符串1 + 小数点1 + 0x1 + 非法字符2）", len(errs) == 5, f"共 {len(errs)} 处")
check("字符串跨行未闭合被检出", any("字符串" in m for m in kinds))
check("小数点前缺整数部分被检出", any("小数点前" in m for m in kinds))
check("0x 后缺 16 进制数字被检出", any("16 进制" in m for m in kinds))
check("非法字符 $ 与 @ 被检出", sum("非法字符" in m for m in kinds) == 2)
check("错误恢复：后续 return 0 ; 等单词仍被扫出",
      (8, "return") in [t.pair() for t in toks] and (34, ";") in [t.pair() for t in toks])

print("\n6. 多行注释未闭合样例文件")
un_src = read_source(os.path.join(HERE, "unterminated_comment.c"))
sc = Scanner(un_src, "unterminated_comment.c")
toks, errs = sc.tokenize()
check("检出'多行注释未闭合'", any("多行注释未闭合" in e.message for e in errs), str(errs))
check("报错行号 = 注释起点行（第 5 行，而非发现未闭合时的文件末尾行）",
      bool(errs) and errs[0].line == 5, str(errs))

# ===========================================================================
# 二、探索实验（一）：正规式 → NFA → DFA → 最简 DFA
# ===========================================================================
print()
print("=" * 72)
print("二、正规式 → NFA → DFA → 最简 DFA 测试")
print("=" * 72)

print("\n1. 经典例 (a|b)*abb：最简 DFA 应为 4 个状态")
res = regex2dfa.regex_to_min_dfa("(a|b)*abb", "ab")
check("最简 DFA 状态数 = 4", len(res["mdfa"].labels) == 4,
      f"实际 {len(res['mdfa'].labels)}")
mdfa = res["mdfa"]
lang_ok = all(
    regex2dfa.accept_language(mdfa, s) == s.endswith("abb")
    for n in range(0, 7) for s in map("".join, itertools.product("ab", repeat=n)))
check("最简 DFA 接受语言 == \"以 abb 结尾\"（穷举长度≤6 全部串）", lang_ok)
# 记录中间规模（供报告引用）
print(f"  规模记录：NFA {res['nfa'].n_states} 态 → 确定化 "
      f"{len(res['dfa'].labels)} 态 → 最简 {len(res['mdfa'].labels)} 态")

print("\n2. 其他小例子")
r2 = regex2dfa.regex_to_min_dfa("a|b", "ab")
check("a|b 最简 DFA 状态数 = 2（读入 a 或 b 即达终态；原第 3 个死状态无可达终态被删除）",
      len(r2["mdfa"].labels) == 2, f"实际 {len(r2['mdfa'].labels)}")
check("a|b 最简 DFA 接受 a、b，拒绝 ab 与空串",
      regex2dfa.accept_language(r2["mdfa"], "a")
      and regex2dfa.accept_language(r2["mdfa"], "b")
      and not regex2dfa.accept_language(r2["mdfa"], "ab")
      and not regex2dfa.accept_language(r2["mdfa"], ""))
r3 = regex2dfa.regex_to_min_dfa("a*", "a")
check("a* 最简 DFA 状态数 = 1（含初态即终态）",
      len(r3["mdfa"].labels) == 1 and r3["mdfa"].start in r3["mdfa"].accepts,
      f"实际 {len(r3['mdfa'].labels)}")

print("\n3. 相同语言的不同正规式应得到同构的最简 DFA（状态数一致）")
r4 = regex2dfa.regex_to_min_dfa("(a|b)*abb", "ab")
r5 = regex2dfa.regex_to_min_dfa("(a*b*)*abb", "ab")
check("(a|b)*abb 与 (a*b*)*abb 最简状态数均为 4",
      len(r4["mdfa"].labels) == len(r5["mdfa"].labels) == 4)

print("\n4. 符号化字母表（标识符正规式的抽象版本）")
r6 = regex2dfa.regex_to_min_dfa("letter(letter|digit)*",
                                ["letter", "digit"])
check("letter(letter|digit)* 最简 DFA 状态数 = 2",
      len(r6["mdfa"].labels) == 2, f"实际 {len(r6['mdfa'].labels)}")
check("该 DFA 接受 letterletterdigit、拒绝 digitletter",
      regex2dfa.accept_language(r6["mdfa"], "letterletterdigit")
      and not regex2dfa.accept_language(r6["mdfa"], "digitletter"))

# ===========================================================================
# 三、真实规模扫描
# ===========================================================================
print()
print("=" * 72)
print("三、真实规模：四千余行纯 C 程序零错误扫描 + 非 C 输入的错误恢复")
print("=" * 72)

# 3.1 用 tests/gen_big_c.py 生成约四千行的纯 C 程序（合法字符集内），
#     要求"零词法错误"——验证分析器在大输入下不错报、不漏报。
import subprocess
big_path = os.path.join(HERE, "sample_big.c")
subprocess.run([sys.executable, os.path.join(HERE, "gen_big_c.py"),
                big_path], check=True, capture_output=True)
big_src = read_source(big_path)
sc = Scanner(big_src, "sample_big.c")
toks, errs = sc.tokenize()
big_real = [t for t in toks if t.syn != SYN_EOF]
lines = big_src.count("\n") + 1
print(f"  sample_big.c：{lines} 行、{len(big_src)} 字符、"
      f"{len(big_real)} 个单词、{len(errs)} 处错误")
check("四千余行纯 C 程序扫描零错误", len(big_real) > 5000 and len(errs) == 0,
      f"实际 {len(big_real)} 个单词 / {len(errs)} 处错误")
# 抽查：文件头尾的 token 应正确
check("大文件首 token 为 int(2)、末 token 前有 return(8)",
      big_real[0].pair() == (2, "int")
      and any(t.pair() == (8, "return") for t in big_real[-8:]))

# 3.2 错误恢复演示：直接扫描本程序包的 Python 源码（含中文注释）。
#     中文不在 C 子集字符集内，会被报告为"非法字符"；同时错误恢复机制
#     保证其余数千个合法单词仍被完整识别。中文删除后错误数应为 0。
total, err_total = 0, 0
for name in ("tokens.py", "scanner.py", "regex2dfa.py", "main.py"):
    sc = Scanner(read_source(os.path.join(SRC, name)), name)
    toks, errs = sc.tokenize()
    real = [t for t in toks if t.syn != SYN_EOF]
    total += len(real)
    err_total += len(errs)
    print(f"  {name:<14} {len(real):>5} 个单词，{len(errs)} 处错误（中文注释=非法字符）")
check("Python 源码扫描：单词数数千且错误数>0（中文被报非法字符）",
      total > 5000 and err_total > 0, f"实际 {total} 个单词 / {err_total} 处错误")

# 错误恢复的精确刻画：把中文注释里的汉字删掉后，普通注释仍合法，
# 剩余的注释行应全部为 0 错误
comment_stripped = re.sub(r"#.*|'''.*?'''|\"\"\".*?\"\"\"", "", read_source(
    os.path.join(SRC, "tokens.py")), flags=re.S)
sc = Scanner(comment_stripped, "tokens.py(去注释)")
_, errs = sc.tokenize()
print(f"  tokens.py 去除全部注释后：{len(errs)} 处错误")
check("去除注释后零错误（说明错误只来自中文注释字符，而非断词逻辑）",
      len(errs) == 0, str(errs[:3]))

# ===========================================================================
print()
print("=" * 72)
print(f"汇总：{PASS} 项通过，{FAIL} 项失败")
print("=" * 72)
sys.exit(1 if FAIL else 0)
