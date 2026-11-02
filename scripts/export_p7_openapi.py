"""导出 P7 读取面的 OpenAPI 子集，作为前端契约快照。

只构造 FastAPI 应用并读取其 OpenAPI 文档：不进入 lifespan、不连数据库、
不读取 `.env` 之外的任何业务数据。前端契约测试比对该快照与 zod schema。

用法：
    python scripts/export_p7_openapi.py            # 写入 frontend/contracts/p7-openapi.json
    python scripts/export_p7_openapi.py --check    # 快照与当前后端不一致时退出码 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings
from app.main import create_app

TARGET = ROOT / "frontend" / "contracts" / "p7-openapi.json"
PATH_PREFIX = "/api/v1/p7/"


def _refs(node: Any, found: set[str]) -> None:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            found.add(ref.rsplit("/", 1)[-1])
        for value in node.values():
            _refs(value, found)
    elif isinstance(node, list):
        for value in node:
            _refs(value, found)


def build() -> dict[str, Any]:
    app = create_app(EnvSettings(), configure_logging=False, load_db_overrides=False)
    document = app.openapi()
    paths = {
        path: item
        for path, item in sorted(document["paths"].items())
        if path.startswith(PATH_PREFIX) or path == PATH_PREFIX.rstrip("/") + "/runs"
    }
    schemas = document.get("components", {}).get("schemas", {})
    needed: set[str] = set()
    _refs(paths, needed)
    # 传递闭包：组件之间互相引用。
    while True:
        before = len(needed)
        for name in list(needed):
            _refs(schemas.get(name, {}), needed)
        if len(needed) == before:
            break
    return {
        "openapi": document["openapi"],
        "info": {
            "title": document["info"]["title"],
            "version": document["info"]["version"],
            "note": "P7 读取面子集；由 scripts/export_p7_openapi.py 生成，勿手改",
        },
        "paths": paths,
        "components": {"schemas": {name: schemas[name] for name in sorted(needed)}},
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != rendered:
            print(f"契约快照已过期：{TARGET.relative_to(ROOT)}", file=sys.stderr)
            return 1
        print("契约快照与后端一致")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"已写入 {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
