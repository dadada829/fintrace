# -*- coding: utf-8 -*-
"""
rename_for_submission.py —— 按实验报告命名规范给交付文件改名

指导书命名规则（第 4 条）：
    文件夹：  姓名_学号_实验一
    实验报告：姓名_学号_实验一.doc（本交付为 .docx）
    其它文件：姓名_学号__实验一_文档标题.doc/mdl/…（双下划线前缀）

用法（请在交付文件夹的上一级目录运行）：
    python 实验一_词法分析/tools/rename_for_submission.py 张三 123456
    或先 cd 到交付文件夹的上一级：
    cd <上一级>
    python <交付文件夹>/tools/rename_for_submission.py 张三 123456

改名范围：
    - 交付文件夹  -> 姓名_学号_实验一/
    - 报告与 PDF  -> 姓名_学号_实验一.docx / .pdf
    - docs/ 与 images/ 下的文档类附件（.txt/.dot/.png 等）加前缀
    不改名的内容（有意为之）：
    - src/ 与 tests/ 下的 .py 源代码保持原名——模块之间存在相互 import
      （如 main.py 导入 scanner.py、tokens.py），改名会导致程序无法运行；
      代码文件名不属于报告排版要求，保持可运行更重要。
"""
import os
import sys

SKIP_DIRS = {"__pycache__", "tmp_render"}
SKIP_EXT = {".py", ".pyc"}


def main(real_name, student_id):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parent = os.path.dirname(root)
    base = f"{real_name}_{student_id}"
    prefix = f"{base}__实验一_"

    # 1) 目录改名
    new_root = os.path.join(parent, f"{base}_实验一")
    if os.path.normcase(root) != os.path.normcase(new_root):
        if os.path.exists(new_root):
            print(f"[跳过] 目录已存在：{new_root}")
        else:
            try:
                os.rename(root, new_root)
            except PermissionError:
                print("[错误] 无法改目录名（Windows 文件占用）。")
                print("       请先 cd 到上一级目录、关闭已打开的报告文档后重试。")
                raise SystemExit(1)
            print(f"[目录] {os.path.basename(root)} -> {os.path.basename(new_root)}")
    root = new_root

    # 2) 报告与 PDF
    for ext in (".docx", ".pdf"):
        src = os.path.join(root, f"姓名_学号_实验一{ext}")
        dst = os.path.join(root, f"{base}_实验一{ext}")
        if os.path.exists(src) and not os.path.exists(dst):
            os.rename(src, dst)
            print(f"[改名] {os.path.basename(src)} -> {os.path.basename(dst)}")

    # 3) 文档类附件（docs/images；跳过 .py 源码与缓存目录）
    for sub in ("docs", "images"):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if name in SKIP_DIRS or name.startswith(prefix):
                continue
            if os.path.splitext(name)[1].lower() in SKIP_EXT:
                continue
            src = os.path.join(d, name)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(d, prefix + name)
            if os.path.exists(dst):
                print(f"[跳过] 已存在：{sub}/{os.path.basename(dst)}")
                continue
            os.rename(src, dst)
            print(f"[改名] {sub}/{name} -> {prefix}{name}")

    # 4) README
    rd = os.path.join(root, "README.md")
    if os.path.exists(rd):
        dst = os.path.join(root, prefix + "README.md")
        if not os.path.exists(dst):
            os.rename(rd, dst)
            print(f"[改名] README.md -> {prefix}README.md")

    print("\n完成。提交前请再核对：")
    print(f"  1) 文件夹名：{base}_实验一")
    print(f"  2) 报告名：{base}_实验一.docx（打开确认个人信息栏已填写）")
    print("  3) 打开报告确认图片、表格完整（若插图缺失，请确认 images/ 未单独挪动）")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法：python tools/rename_for_submission.py 姓名 学号")
        print("建议先 cd 到交付文件夹的上一级目录再运行（避免目录被占用无法改名）。")
        raise SystemExit(1)
    main(sys.argv[1], sys.argv[2])
