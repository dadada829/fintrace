# -*- coding: utf-8 -*-
"""
make_diagrams.py —— 生成实验报告所需的全部图片（矢量级清晰度，非屏幕截图）

产出（写入 ../images/）：
  1. fig_dfa_abb.png            (a|b)*abb 最简 DFA 状态转换图（4 状态，环形布局）
  2. fig_nfa_abb.png            (a|b)*abb 的 Thompson 构造 NFA（14 状态分层布局）
  3. fig_dfa_identifier.png     letter(letter|digit)* 最简 DFA（2 状态，标识符）
  4. fig_token_dist.png         扫描真实源码的单词种类分布（前 12 类）
  5. fig_state_counts.png       三个例子的状态数对照（NFA/DFA/最简）

所有图由程序按自动机数据直接绘制（等价于"文字+图表"的排版要求，非屏幕截图）。
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Circle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from scanner import Scanner, read_source          # noqa: E402
from tokens import syn_name, SYN_EOF              # noqa: E402
import regex2dfa                                   # noqa: E402

OUT = os.path.join(HERE, "..", "images")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

R = 0.30            # 状态圆半径


def circle_layout(order, cx=0.0, cy=0.0, radius=1.0):
    """把状态均匀摆在一个圆上（闭环自动机最稳的布局：没有边穿过其它状态）。"""
    import math
    n = len(order)
    layout = {}
    for i, s in enumerate(order):
        ang = math.pi / 2 - 2 * math.pi * i / n     # 从正上方开始，顺时针
        layout[s] = (cx + radius * math.cos(ang), cy + radius * math.sin(ang))
    return layout


def draw_automaton(trans, start, accepts, layout, state_labels, title,
                   figsize=(8.6, 6.2), lw=1.3, margin=0.75):
    """
    trans:  {(state, symbol): target 或 [targets]}（NFA 一个符号可有多个后继）
    自环、平行边、不同方向的边都能分开画。
    画布范围按"状态坐标 + 自环/标签占位"计算，避免自动缩放把图撑花。
    """
    fig, ax = plt.subplots(figsize=figsize)

    # ---- 状态圆 ----
    for s, (x, y) in layout.items():
        ax.add_patch(Circle((x, y), R, fill=True, fc="white", ec="black",
                            lw=lw + 0.4, zorder=3))
        if s in accepts:                            # 终态双圈
            ax.add_patch(Circle((x, y), R * 0.78, fill=False, ec="black",
                                lw=lw, zorder=3))
        ax.text(x, y, state_labels.get(s, str(s)), ha="center", va="center",
                fontsize=11.5, zorder=5)

    # ---- 初态箭头：从"该方向没有其它状态"的一侧指入 ----
    sx, sy = layout[start]
    xs = [p[0] for p in layout.values()]
    ys = [p[1] for p in layout.values()]
    if sx <= min(xs) + 1e-9:                        # 最左
        ax.add_patch(FancyArrowPatch((sx - R - 0.62, sy), (sx - R - 0.02, sy),
                                     arrowstyle="-|>", mutation_scale=15,
                                     lw=lw + 0.3, color="black", zorder=2))
    elif sx >= max(xs) - 1e-9:                      # 最右（从右侧指入）
        ax.add_patch(FancyArrowPatch((sx + R + 0.62, sy), (sx + R + 0.02, sy),
                                     arrowstyle="-|>", mutation_scale=15,
                                     lw=lw + 0.3, color="black", zorder=2))
    elif sy <= min(ys) + 1e-9 or sy > max(ys) - 1e-9:   # 最下或最上
        if sy <= min(ys) + 1e-9:                    # 从下方指入
            ax.add_patch(FancyArrowPatch((sx, sy - R - 0.62), (sx, sy - R - 0.02),
                                         arrowstyle="-|>", mutation_scale=15,
                                         lw=lw + 0.3, color="black", zorder=2))
        else:                                       # 从上方指入
            ax.add_patch(FancyArrowPatch((sx, sy + R + 0.62), (sx, sy + R + 0.02),
                                         arrowstyle="-|>", mutation_scale=15,
                                         lw=lw + 0.3, color="black", zorder=2))
    else:                                           # 中间状态：从上方指入
        ax.add_patch(FancyArrowPatch((sx, sy + R + 0.62), (sx, sy + R + 0.02),
                                     arrowstyle="-|>", mutation_scale=15,
                                     lw=lw + 0.3, color="black", zorder=2))

    # ---- 转移边（先算好，用于随后估计画布需要的垂直余量）----
    seen_pairs = {}
    edge_list = []           # (s, t)
    for (s, sym) in trans:
        targets = trans[(s, sym)]
        targets = targets if isinstance(targets, (list, tuple)) else [targets]
        for t in targets:
            if s == t:
                k = seen_pairs.get((s, s), 0)      # 同状态的多个自环递高错开
                seen_pairs[(s, s)] = k + 1
                _draw_self_loop(ax, layout[s], sym, lw, k)
                edge_list.append((s, t))
            else:
                k = seen_pairs.get((s, t), 0)
                seen_pairs[(s, t)] = k + 1
                _draw_edge(ax, layout[s], layout[t], sym, k, lw)
                edge_list.append((s, t))

    # ---- 画布范围：状态圆 + 自环/入箭头/弧顶留白 ----
    bx = [p[0] for p in layout.values()]
    by = [p[1] for p in layout.values()]
    # 估计最大弧高（弧顶到弦 ≈ rad/2 × 距离；自环约 0.9）
    max_arc = 0.0
    loop_seen = {}
    for s, t in edge_list:
        if s == t:
            k = loop_seen.get(s, 0)
            loop_seen[s] = k + 1
            max_arc = max(max_arc, 1.05 + 0.36 * k)   # 环顶 + 标签高度
        else:
            (x1, y1), (x2, y2) = layout[s], layout[t]
            dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            max_arc = max(max_arc, 0.75 * 0.26 / 2 * dist, 0.75 * 0.42 / 2 * dist)
    margin_y = min(max_arc * 0.55, 1.15) + margin
    x0, x1_ = min(bx) - margin - 0.7, max(bx) + margin + 0.7
    y0, y1_ = min(by) - margin_y, max(by) + margin_y + 0.35
    ax.set_xlim(x0, x1_)
    ax.set_ylim(y0, y1_)
    ax.set_aspect("equal")           # 状态圆必须是正圆
    if title:
        ax.set_title(title, fontsize=12.5, pad=10)
    ax.axis("off")
    # 按数据区比例调整图高，消除等比例约束下的大片留白
    w_in = figsize[0]
    h_in = w_in * (y1_ - y0) / max(x1_ - x0, 1e-9)
    fig.set_size_inches(w_in, min(max(h_in, 2.2), 9.5))
    fig.tight_layout(pad=0.4)
    return fig


def _draw_self_loop(ax, pos, label, lw, dup_index=0):
    label = label if label else "ε"
    x, y = pos
    # 自环：从圆周上侧的两个近点起止，负 rad 才能向上弯成环
    # （matplotlib arc3 对左→右的弦：正 rad 向下、负 rad 向上）；
    # 同状态的多个自环（如标识符 DFA 的 letter 与 digit）层层加高错开
    a = (x - 0.22, y + R * 0.92)
    b = (x + 0.22, y + R * 0.92)
    rad = -(1.35 + 0.85 * dup_index)
    ax.add_patch(FancyArrowPatch(a, b, connectionstyle=f"arc3,rad={rad}",
                                 arrowstyle="-|>", mutation_scale=13,
                                 lw=lw, color="black", zorder=2))
    ax.text(x, y + 0.66 + 0.34 * dup_index, label, ha="center",
            va="bottom", fontsize=10.5, zorder=4,
            bbox=dict(fc="white", ec="none", pad=0.4))


def _draw_edge(ax, p1, p2, label, dup_index, lw):
    label = label if label else "ε"                  # 空串转移显示为 ε
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    d = max((dx * dx + dy * dy) ** 0.5, 1e-9)
    ux, uy = dx / d, dy / d

    start = (x1 + ux * (R + 0.02), y1 + uy * (R + 0.02))
    end = (x2 - ux * (R + 0.05), y2 - uy * (R + 0.05))

    # 重复边（两状态间多条转移）用不同弧度错开；rad 是横向归一化弧度，
    # 弧顶到弦的距离 ≈ rad/2 × 状态距离（长转移更明显，不至于压到其它状态）
    mag = 0.26 + 0.30 * dup_index
    rad = mag if (y2 - y1) >= 0 else -mag          # 上方的弧向外（上），下方反之

    ax.add_patch(FancyArrowPatch(start, end,
                                 connectionstyle=f"arc3,rad={rad}",
                                 arrowstyle="-|>", mutation_scale=14,
                                 lw=lw, color="black", zorder=2,
                                 shrinkA=0, shrinkB=0))
    # 标签放在弧顶点附近：
    #   arc3 弧顶到弦的距离 ≈ 0.75 × (rad/2) × d（控制点高度 ×3/4）
    #   再向外挪 0.16 个数据单位；同对状态的第 2 条边再错开 0.34，
    #   保证两条边的标签（如 ε 与字母）互不重叠
    apex = 0.75 * (abs(rad) / 2) * d
    nx, ny = -uy * rad, ux * rad                     # 指向弧的鼓出面
    n = max((nx * nx + ny * ny) ** 0.5, 1e-9)
    off = apex + 0.16 + 0.34 * dup_index             # 平行边标签逐条外移
    ax.text((x1 + x2) / 2 + nx / n * off, (y1 + y2) / 2 + ny / n * off,
            label, ha="center", va="center", fontsize=10.5, zorder=4,
            bbox=dict(fc="white", ec="none", pad=0.3))

def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print(f"  已生成 {os.path.relpath(path, HERE)}")


# ---------------------------------------------------------------------------
# 图 1：(a|b)*abb 最简 DFA（环形布局，教材同一自动机）
# ---------------------------------------------------------------------------
def fig_dfa_abb():
    res = regex2dfa.regex_to_min_dfa("(a|b)*abb", "ab")
    d = res["mdfa"]
    # 水平线性布局（教材通用画法）：A -a-> D -a-> B -b-> C -a-> D（b 自环回 A）
    order = sorted(d.labels, key=lambda s: d.labels[s])       # A B C D
    A, B, C, D = order
    layout = {A: (0.0, 0.0), D: (1.9, 0.0), B: (3.8, 0.0), C: (5.7, 0.0)}
    trans = {(s, a): t for (s, a), t in d.trans.items()}
    fig = draw_automaton(trans, d.start, d.accepts, layout, d.labels,
                         None, figsize=(9.6, 5.2))
    save(fig, "fig_dfa_abb.png")


# ---------------------------------------------------------------------------
# 图 2：(a|b)*abb 的 Thompson NFA —— 手工分层布局（闭包在上、主链在下）
# ---------------------------------------------------------------------------
def fig_nfa_abb():
    res = regex2dfa.regex_to_min_dfa("(a|b)*abb", "ab")
    nfa = res["nfa"]
    # 手工布局（按实际构造结构）：
    #   左端初态 q6 -> {q4, q7}；q4 -> {q0, q2} 是 (a|b) 的两个分支；
    #   q1/q3 汇入 q5；q5 -> {q4, q7} 形成闭包回边；
    #   q7..q13 是 abb 主链。闭包腔放上半区，主链放下半区，避免相互穿线。
    layout = {
        6: (0.00, 1.55),
        4: (0.85, 2.05),
        0: (0.85, 1.05), 1: (1.95, 1.05),
        2: (0.85, 0.35), 3: (1.95, 0.35),
        5: (2.90, 1.55),
        7: (1.35, -0.55),
        8: (2.15, -0.55), 9: (2.95, -0.55),
        10: (3.75, -0.55), 11: (4.55, -0.55),
        12: (5.35, -0.55), 13: (6.15, -0.55),
    }
    for s in range(nfa.n_states):           # 兜底：未布置的状态排到最右
        layout.setdefault(s, (6.9 + 0.6 * s, -0.55))
    trans = {}
    for (s, a), ts in nfa.trans.items():
        trans[(s, a)] = list(ts)
    names = {s: f"q{s}" for s in range(nfa.n_states)}
    fig = draw_automaton(trans, nfa.start, {nfa.accept}, layout, names,
                         None, figsize=(12.5, 5.6), lw=1.0)
    save(fig, "fig_nfa_abb.png")


# ---------------------------------------------------------------------------
# 图 3：标识符 letter(letter|digit)* 的最简 DFA（2 状态）
# ---------------------------------------------------------------------------
def fig_dfa_identifier():
    res = regex2dfa.regex_to_min_dfa("letter(letter|digit)*",
                                     ["letter", "digit"])
    d = res["mdfa"]
    order = sorted(d.labels, key=lambda s: d.labels[s])
    A, B = order
    layout = {A: (0, 0), B: (2.5, 0)}
    trans = {(s, a): t for (s, a), t in d.trans.items()}
    fig = draw_automaton(trans, d.start, d.accepts, layout, d.labels,
                         None, figsize=(7.6, 4.4))
    save(fig, "fig_dfa_identifier.png")


# ---------------------------------------------------------------------------
# 图 4：扫描真实源码的单词种类分布
# ---------------------------------------------------------------------------
def fig_token_dist():
    here = os.path.dirname(os.path.abspath(__file__))
    src_dir = os.path.join(HERE, "..", "src")
    counts = {}
    total = 0
    for name in ("tokens.py", "scanner.py", "regex2dfa.py", "main.py"):
        sc = Scanner(read_source(os.path.join(src_dir, name)), name)
        toks, _ = sc.tokenize()
        for t in toks:
            if t.syn != SYN_EOF:
                counts[t.syn] = counts.get(t.syn, 0) + 1
                total += 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:12]
    labels = [f"{syn_name(s)}（{s}）" for s, _ in top]
    vals = [c for _, c in top]

    fig, ax = plt.subplots(figsize=(8.6, 5.0))
    bars = ax.barh(range(len(vals))[::-1], vals, color="#4a7ebb")
    ax.set_yticks(range(len(vals))[::-1])
    ax.set_yticklabels(labels, fontsize=9.5)
    for b, v in zip(bars, vals):
        ax.text(v + total * 0.004, b.get_y() + b.get_height() / 2,
                str(v), va="center", fontsize=9)
    ax.set_xlabel(f"出现次数（4 个源文件合计 {total} 个单词）")
    fig.tight_layout()
    save(fig, "fig_token_dist.png")


# ---------------------------------------------------------------------------
# 图 5：三种自动机的状态数对照
# ---------------------------------------------------------------------------
def fig_state_counts():
    cases = [("(a|b)*abb", "ab"), ("a|b", "ab"), ("a*", "a")]
    labels, nfa_n, dfa_n, min_n = [], [], [], []
    for pat, alpha in cases:
        res = regex2dfa.regex_to_min_dfa(pat, alpha)
        labels.append(pat)
        nfa_n.append(res["nfa"].n_states)
        dfa_n.append(len(res["dfa"].labels))
        min_n.append(len(res["mdfa"].labels))
        print(f"  {pat}: NFA {nfa_n[-1]} → DFA {dfa_n[-1]} → 最简 {min_n[-1]}")

    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    x = range(len(labels))
    w = 0.26
    b1 = ax.bar([i - w for i in x], nfa_n, w, label="NFA（Thompson）", color="#8fb1d8")
    b2 = ax.bar(list(x), dfa_n, w, label="DFA（子集构造）", color="#4a7ebb")
    b3 = ax.bar([i + w for i in x], min_n, w, label="最简 DFA（Hopcroft）", color="#1f4e79")
    for bars in (b1, b2, b3):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.15,
                    str(int(b.get_height())), ha="center", fontsize=9.5)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("状态数")
    ax.set_ylim(0, max(nfa_n) + 2)
    ax.legend(fontsize=9)
    fig.tight_layout()
    save(fig, "fig_state_counts.png")


if __name__ == "__main__":
    print("生成实验报告插图：")
    fig_dfa_abb()
    fig_nfa_abb()
    fig_dfa_identifier()
    fig_token_dist()
    fig_state_counts()
    print("完成。")
