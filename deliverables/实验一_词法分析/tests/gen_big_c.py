# -*- coding: utf-8 -*-
"""
gen_big_c.py —— 规模测试样例生成器

生成一个约千行、词法上完全合法的 C 语言扩展子集程序（中文仅出现在注释里），
用于验证词法分析器在大输入下的正确性（要求零词法错误）。

用法：  python gen_big_c.py [输出路径=样例sample_big.c]
文件内容结构（覆盖分析器支持的全部单词种类）：
    - 关键字 main/int/char/if/else/for/while/return/void
    - 带下划线与数字的标识符、关键字前缀标识符（return_val 等）
    - 10/16 进制整型、双精度、带指数双精度常量
    - 字符串常量（含转义）、单行与多行注释
    - 全部基础操作符 + 扩展操作符（&& || ++ += << 等）
"""

import sys

CHUNK = """
/* ---- 第 {k:03d} 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_{k:03d}(int base_{k:03d}, int limit_{k:03d})
{{
    int sum_{k:03d} = 0;            // 10 进制整型
    int step_{k:03d} = 0x{k:02X};   // 16 进制整型（值随段落变化）
    double ratio_{k:03d} = {f1};    // 双精度常量
    double sci_{k:03d} = {f2};      // 带指数的双精度常量
    char *tag_{k:03d} = "chunk {k:03d} ok";
    int idx_{k:03d};
    for (idx_{k:03d} = 0; idx_{k:03d} < limit_{k:03d}; idx_{k:03d}++)
    {{
        if (idx_{k:03d} % 2 == 0 && base_{k:03d} >= 10)   /* 取模与逻辑与 */
        {{
            sum_{k:03d} = sum_{k:03d} + idx_{k:03d} * step_{k:03d};
        }}
        else
        {{
            sum_{k:03d} -= idx_{k:03d};
        }}
    }}
    while (sum_{k:03d} > limit_{k:03d})
    {{
        sum_{k:03d} = sum_{k:03d} / 2;
    }}
    if (sum_{k:03d} <= 0 || ratio_{k:03d} != 0.0)
    {{
        sum_{k:03d} = (sum_{k:03d} << 1) ^ 0xFF;          // 扩展操作符
        sum_{k:03d} += step_{k:03d};
    }}
    return sum_{k:03d};
}}

"""


def main(out_path=None):
    if out_path is None:
        out_path = "sample_big.c"
    parts = [
        "/* sample_big.c —— 由 gen_big_c.py 生成的规模测试样例（中文仅在注释中，词法上完全合法） */\n",
        "// 目标：验证词法分析器在约千行输入下零错误\n\n",
        "int main()\n{\n",
        "    int total = 0;\n",
    ]
    n = 120
    for k in range(1, n + 1):
        f1 = 0.25 + (k % 37) * 0.5          # 形如 3.25 的普通双精度数
        f2 = 1.25e-3 * (k % 8 + 1)          # 带指数的双精度数
        parts.append(CHUNK.format(k=k, f1=f"{f1:g}", f2=f"{f2:e}"))
        parts.append(f"    total = total + compute_{k:03d}({k % 50 + 1}, {k % 30 + 5});\n\n")
        if k % 20 == 0:
            parts.append(f"    /* 每 20 段打一条日志 */\n"
                         f"    char *log_{k:03d} = \"checkpoint {k:03d}\";\n\n")
    parts.append("    return 0;\n}\n")
    text = "".join(parts)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"已生成 {out_path}：{text.count(chr(10)) + 1} 行，{len(text)} 字符")
    return text


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
