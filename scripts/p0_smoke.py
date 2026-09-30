"""启动真实 Uvicorn，执行 P0 HTTP smoke，最后等待 lifespan 正常关闭。"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    # 本探针验证 API 运行底座；可选模型配置使用显式空值，健康检查显示 degraded。
    # 真库仍使用项目 .env。不会发起收费推理或向量化请求。
    for name in ("LLM_API_KEY", "EMBEDDING_API_KEY", "RERANK_API_KEY"):
        os.environ[f"FINTRACE_{name}"] = ""
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:create_app", factory=True, host="127.0.0.1", port=port, log_level="warning"
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    result = 1
    try:
        deadline = time.monotonic() + 60
        while not server.started:
            if not thread.is_alive() or time.monotonic() >= deadline:
                print("P0 smoke：服务未在启动期限内监听，失败", file=sys.stderr)
                return 1
            time.sleep(0.05)
        result = subprocess.call(
            [sys.executable, str(ROOT / "scripts/smoke.py"), f"--port={port}"],
            cwd=ROOT,
            env={**os.environ, "FINTRACE_SMOKE_URL": f"http://127.0.0.1:{port}"},
        )
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        if thread.is_alive():
            print("P0 smoke：服务未正常关闭，失败", file=sys.stderr)
            result = 1
        else:
            print("P0 smoke：Uvicorn 已退出，lifespan 关闭流程完成")
    return result


if __name__ == "__main__":
    raise SystemExit(main())
