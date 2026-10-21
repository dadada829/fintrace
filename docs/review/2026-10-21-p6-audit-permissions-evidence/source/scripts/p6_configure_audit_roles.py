"""由受信任部署者显式配置 P6 审计数据库角色，不创建用户或修改共享 schema。"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine

from app.config.settings import EnvSettings
from app.gating.permissions import configure_audit_permissions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("schema", "owner", "application", "anchor"):
        parser.add_argument(f"--{name}", required=True)
    args = vars(parser.parse_args())
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with engine.begin() as connection:
            configure_audit_permissions(connection, **args)
    finally:
        engine.dispose()
    print(json.dumps({"status": "configured", **args, "os_isolation_verified": False}))


if __name__ == "__main__":
    main()
