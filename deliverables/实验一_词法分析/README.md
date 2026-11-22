# 实验一：词法分析（基础实验 + 探索实验一）

《编译技术与实践》实验一完整交付物。基础实验与探索实验（一）共用一套代码：

- **基础实验**：C 语言扩展子集的词法分析器（`src/scanner.py`）——关键字、带下划线标识符、
  字符串常量、单行/多行注释、10/16 进制整型、带指数双精度常量、全部操作符标点；
  输出二元组 `(syn, token 或 value)` 序列；5 类词法错误检测与行号定位。
- **探索实验（一）**：`src/regex2dfa.py`——输入任意正规式（仅含连接、或、闭包），
  输出 NFA（Thompson 构造）→ DFA（子集构造）→ 最简 DFA（Hopcroft 划分细化）的
  状态转换表/转换图及初、终态。

## 目录结构

```
姓名_学号_实验一/
├── 姓名_学号_实验一.docx        # 实验报告（14 页；改名前为"姓名_学号_实验一.docx"）
├── 姓名_学号_实验一.pdf         # 报告的 PDF 渲染版（可选，方便查看）
├── README.md                    # 本文件
├── src/                         # 源代码
│   ├── tokens.py                #   种别码表、Token 与 LexError 数据结构
│   ├── scanner.py               #   基础实验：手写 DFA 词法分析器（含错误处理）
│   ├── regex2dfa.py             #   探索实验（一）：正规式 → NFA → DFA → 最简 DFA
│   └── main.py                  #   统一命令行入口
├── tests/
│   ├── test_experiment1.py      # 无依赖自测脚本（46 项断言全部通过）
│   ├── sample_ok.c              # 正常样例（覆盖全部单词种类，0 错误）
│   ├── sample_errors.c          # 错误样例（5 处错误一次报全）
│   ├── unterminated_comment.c   # 多行注释未闭合样例
│   ├── gen_big_c.py             # 规模样例生成器（约四千行，0 错误）
│   └── sample_big.c             # 生成的大规模样例（4227 行）
├── docs/
│   ├── make_report.py           # 报告生成脚本（python-docx）
│   ├── make_diagrams.py         # 报告插图生成脚本（图 1~图 5）
│   ├── demo_scan_*.txt          # 运行证据：token 序列与统计
│   ├── demo_regex_*.txt         # 运行证据：NFA/DFA/最简 DFA 三张表
│   ├── demo_*_*.dot             # 运行证据：Graphviz 状态转换图
│   ├── demo_selfscan.txt        # 自扫描统计
│   └── demo_testlog.txt         # 自测完整日志
└── images/                      # 报告插图（PNG）
```

## 运行方法

```bash
cd src
python main.py scan  ../tests/sample_ok.c        # 扫描源程序，输出二元组序列
python main.py scan  ../tests/sample_errors.c    # 扫描错误样例，输出错误清单
python main.py regex "(a|b)*abb" --alphabet ab   # 正规式 → NFA → DFA → 最简 DFA
python main.py regex "letter(letter|digit)*" --alphabet letter,digit
python main.py selfscan                          # 用分析器扫描本程序包源码
python main.py demo --out ../docs                # 重新生成全部运行证据

cd ../tests
python test_experiment1.py                       # 运行全部自测（46 项断言）

cd ../docs
python make_diagrams.py                          # 重新生成报告插图
python make_report.py                            # 重新生成实验报告 docx
```

## 提交前改名（学委要求：姓名_学号_实验一）

用 `tools/rename_for_submission.py` 一步完成：

```bash
python tools/rename_for_submission.py 张三 123456
```

脚本会把本文件夹改名为 `张三_123456_实验一/`、报告改名为 `张三_123456_实验一.docx`
（PDF 同步改名），并把 `src/`、`tests/`、`docs/` 下的文件按规范加前缀
`张三_123456__实验一_`。改名前请先关闭已打开的 docx/pdf。

## 环境要求

Python 3.10+（开发环境 3.13）。词法分析器与自动机算法只用标准库；
仅报告生成需要 `python-docx`、`matplotlib`（可选 `pywin32` 用于导出 PDF）。
