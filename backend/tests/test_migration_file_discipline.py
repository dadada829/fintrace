"""迁移文件的静态纪律（不连库，纯文件级检查）。

守两条项目自己踩过、但**无任何测试守护**的规则：

1. **revision id ≤ 32 字符**。`alembic_version.version_num` 是 `varchar(32)`
   （`alembic/ddl/impl.py` 建表时定死）。超长的 revision 会让
   `alembic upgrade head` 在 `UPDATE alembic_version SET version_num=...` 上抛
   `StringDataRightTruncation`，**整个 upgrade 事务回滚**——列没加、版本没动，
  而报错信息完全不提"id 太长"。20260921_1900 的 docstring 自己记着这条纪律，
   但纪律只在文档里，没有门。现有最长的一个 `20260920_1000_p1_chunk_type_text`
   正好 32 字符、零余量，再长一个就炸。
2. **revision 链线性无分叉、每个文件都声明 revision**。分叉会让
   `upgrade head` 漏掉分支，而"漏一个分支"在报错上表现为"表不存在"而不是
   "你有两个 head"。

关于命名：仓库里实际存在**两种**约定，都合法——
多数是 alembic 默认的 `<date>_<12位hex>_<slug>.py`（`revision` = 那 12 位 hex）；
少数较新的（2026-10-04 起）收敛成 `<date>_<slug>.py`（`revision` = 整个文件名
stem）。后者把日期和时间写进了 revision，slug 一长就容易顶到 32——所以第 1 条
规则真正守的是这种命名。**不要**断言"文件名 stem 必须等于 revision"：那对多数
历史迁移不成立（第一版就这么写错的，实测 7 个文件不符合）。
"""

from __future__ import annotations

import ast
from pathlib import Path

VERSIONS = Path(__file__).parents[1] / "migrations/versions"

#: `alembic_version.version_num` 的列宽（alembic/ddl/impl.py 建表时定死）。
ALEMBIC_VERSION_NUM_WIDTH = 32


def _migration_files() -> list[Path]:
    return sorted(p for p in VERSIONS.glob("*.py") if p.name != "__init__.py")


def _revision_of(path: Path) -> str | None:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        # revision: str = "..."（带注解的简单赋值）
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "revision"
            and isinstance(node.value, ast.Constant)
        ):
            return str(node.value.value)
        # 兼容无注解写法
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "revision"
                    and isinstance(node.value, ast.Constant)
                ):
                    return str(node.value.value)
    return None


def test_every_revision_id_fits_version_num_column():
    """超长 revision 会让 upgrade head 整体回滚（见模块 docstring）。"""
    files = _migration_files()
    assert files, "没找到迁移文件，路径假设失效了"
    too_long = [
        (p.name, revision)
        for p in files
        if (revision := _revision_of(p)) is not None and len(revision) > ALEMBIC_VERSION_NUM_WIDTH
    ]
    assert not too_long, (
        "revision id 超过 alembic_version.version_num 的 varchar(32)："
        f"{too_long}——upgrade head 会抛 StringDataRightTruncation 并整体回滚"
    )


def test_every_migration_declares_a_revision():
    """没有 revision 的 .py 不是迁移，混在 versions/ 里会让人以为它是。"""
    missing = [p.name for p in _migration_files() if _revision_of(p) is None]
    assert not missing, f"这些文件在 versions/ 里但解析不出 revision：{missing}"


def test_down_revisions_form_a_single_chain():
    """revision 链必须线性无分叉：分叉会让 `upgrade head` 漏分支。"""
    revisions: dict[str, str | None] = {}
    for path in _migration_files():
        revision = _revision_of(path)
        if revision is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        down: str | None = None
        for node in ast.walk(tree):
            target = None
            value = None
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                target, value = node.target.id, node.value
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0].id if isinstance(node.targets[0], ast.Name) else None
                value = node.value
            if target == "down_revision" and isinstance(value, ast.Constant):
                down = None if value.value is None else str(value.value)
        revisions[revision] = down

    downs = [down for down in revisions.values() if down is not None]
    assert len(downs) == len(set(downs)), "有多个迁移声明同一个 down_revision（分叉）"
    unknown = {down for down in downs if down not in revisions}
    assert not unknown, f"down_revision 指向不存在的 revision：{unknown}"
    heads = [rev for rev, down in revisions.items() if rev not in downs]
    assert len(heads) == 1, f"应当只有一个 head，实际：{heads}"
