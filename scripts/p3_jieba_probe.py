#!/usr/bin/env python
"""P3-1 最小探针：目标库的 pg_jieba 分词形态（chunk_fts 的地基决策输入）。

TODO P3-1 要求："先做一个最小探针确认 pg_jieba 的分词结果形态
（中文分词是否会切碎英文科目名），再定落库时生成 tsvector 还是查询时生成"。

只读探针：单条连接，跑完即退，不落任何数据。判定三件事：

1. **扩展在不在**：`pg_extension` 里有没有 pg_jieba（本地镜像没有，
   目标实例 192.168.100.128 有 —— 开发库指哪要当场验）；
2. **配置名**：pg_jieba 注册的 text search configuration 叫什么（不同版本
   可能是 `jiebacfg` 或直接建 default config）；
3. **分词形态**：中英混排的财报文本（英文科目名 + 中文科目名 + 数字标点）
   切出来是什么 —— 特别是英文多词科目名会不会被切碎
   （`Total cash and cash equivalents` 切成一堆单词会让 BM25 的短语语义
   变味，反过来如果是整词保留就好）。

复跑：

    cd backend
    .venv/Scripts/python.exe ../scripts/p3_jieba_probe.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import EnvSettings
from app.db.session import dispose_engine, init_engine

# 探针文本：覆盖三类真实形态（英文科目行 / 中文科目行 / 混排）
PROBES = [
    ("英文多词科目", "Total cash and cash equivalents and short-term investments"),
    (
        "英文长句",
        "Net cash provided by operating activities was 307,003 million in fiscal 2025",
    ),
    ("中文科目", "货币资金 应收账款净额 归属于母公司股东的净利润"),
    ("中英混排", "营业收入 Total net revenue 416,161 百万元 2024年12月31日"),
    ("数字标点", "1,234,567.89 (13,676) -0.24%"),
]


async def probe(session: AsyncSession) -> int:
    # ① 扩展在不在
    rows = (
        await session.execute(
            text("SELECT extname, extversion FROM pg_extension WHERE extname LIKE '%jieba%'")
        )
    ).all()
    print(f"① pg_jieba 扩展：{rows or '未安装'}")
    if not rows:
        print(
            "   → 目标库没有 pg_jieba，P3-1 的 PG 侧分词不可用；"
            "要么换带该扩展的实例，要么走应用层分词（TODO 5 的二选一）"
        )
        return 2

    # ② text search 配置名
    configs = (
        await session.execute(
            text(
                "SELECT cfgname FROM pg_ts_config "
                "WHERE cfgname ILIKE '%jieba%' OR cfgname ILIKE '%zh%'"
            )
        )
    ).all()
    print(f"② text search 配置：{[c[0] for c in configs]}")

    cfg = None
    for candidate in ("jiebacfg", "chinese", "zhparser"):
        if any(candidate == c[0] for c in configs):
            cfg = candidate
            break
    if cfg is None and configs:
        cfg = configs[0][0]
    if cfg is None:
        # 试默认：直接对 jiebacfg 调 to_tsvector，报错说明名字不对
        cfg = "jiebacfg"
    print(f"   用配置：{cfg!r}")

    # ③ 分词形态
    print("③ 分词结果（token → positions/权重）：")
    for label, sample in PROBES:
        try:
            row = (
                await session.execute(
                    text("SELECT to_tsvector(:cfg, :sample)::text"),
                    {"cfg": cfg, "sample": sample},
                )
            ).scalar_one()
            print(f"   [{label}] {sample[:40]!r}\n      → {row}")
        except Exception as exc:  # noqa: BLE001 -- 数据库扩展探针把驱动与 SQL 错误统一报告
            print(f"   [{label}] 失败：{type(exc).__name__}: {str(exc)[:160]}")
            return 3
    return 0


async def main() -> int:
    settings = EnvSettings()
    init_engine(settings.database_url)
    from app.db.session import get_session_factory

    factory = get_session_factory()
    async with factory() as session:
        code = await probe(session)
        await session.rollback()
    await dispose_engine()
    if code == 0:
        print("\n判定依据已收齐：按 §3 的形态决定'落库时生成 tsvector'还是'查询时生成'，再动迁移。")
    return code


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
