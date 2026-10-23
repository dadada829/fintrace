"""仅回环地址的人工内容审阅；凭据只读自受保护工作目录。"""

import json
import logging
import os
import socket
import sys
from pathlib import Path

import uvicorn
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.api.envelope import make_router
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection, ReportExportSection
from app.config.settings import EnvSettings
from app.gating.report_api import report_content, signoff
from app.gating.report_page import report_page
from app.main import create_app

private = json.loads((WORK / "private.json").read_text(encoding="utf-8"))
env = EnvSettings(
    _env_file=None,
    env="local",
    database_url=private["database_url"],
    redis_enabled=False,
    llm_api_key=None,
    embedding_api_key=None,
    rerank_api_key=None,
    runs_retrieval_database_url=None,
)
file_config = ConfigFile(
    governance=GovernanceSection(
        enabled=True,
        report_export=ReportExportSection(**private["profile"]),
        expiry_scan_enabled=False,
        mcp_cwd=str(ROOT / "backend"),
        audit_anchor_dir=str(WORK / "anchor-unused"),
    )
)
file_config.storage.data_dir = str(WORK / "unused-data")
file_config.runs.fake_provider_dir = str(WORK / "unused-provider")
file_config.http.access_log = False
engine = create_async_engine(private["database_url"], hide_parameters=True)
factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
app = create_app(
    env,
    config=ConfigManager(env, file_config=file_config),
    configure_logging=False,
    load_db_overrides=False,
    runs_session_factory=factory,
)
allowed = {
    "/api/v1/governance/reports/ui": {"GET"},
    "/api/v1/governance/reports/{run_id}": {"GET"},
    "/api/v1/governance/reports/{run_id}/signoffs": {"POST"},
}
review_router = make_router(tags=["local-human-review"])
for path, endpoint in [
    ("/api/v1/governance/reports/ui", report_page),
    ("/api/v1/governance/reports/{run_id}", report_content),
    ("/api/v1/governance/reports/{run_id}/signoffs", signoff),
]:
    review_router.add_api_route(path, endpoint, methods=sorted(allowed[path]))
app.router.routes[:] = review_router.routes
assert len(app.router.routes) == 3
assert not file_config.runs.inline_worker and not file_config.runs.workflow_enabled
assert not file_config.runs.diligence_enabled and not env.redis_enabled
logging.getLogger().setLevel(logging.CRITICAL)
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
port = sock.getsockname()[1]
state = {
    "pid": os.getpid(),
    "host": "127.0.0.1",
    "port": port,
    "url": f"http://127.0.0.1:{port}/api/v1/governance/reports/ui",
    "routes": {path: sorted(methods) for path, methods in allowed.items()},
    "inline_worker": False,
    "production_enabled": False,
}
(WORK / "server-state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False)).run(sockets=[sock])
