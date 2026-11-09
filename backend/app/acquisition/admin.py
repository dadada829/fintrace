"""Local deployment operation; never exposed as a model tool or product API."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys
from pathlib import Path

from app.acquisition.source_store import SourceStore


def main() -> None:
    parser = argparse.ArgumentParser(description="追加官方来源启停记录，保留原账目与配额")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--enabled", choices=("true", "false"), required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args()
    source = SourceStore(args.manifest, args.sha256)
    result = asyncio.run(
        source.set_enabled(args.enabled == "true", actor=getpass.getuser(), reason=args.reason)
    )
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
