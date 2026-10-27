"""只回放已保存的真实回答，检查固定视口布局；不发送新的问答请求。"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
import websockets
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from scripts.upload_processing_acceptance import EVIDENCE, PRIVATE, load, registered
from scripts.upload_processing_browser import validate_numeric_answer


def question_count():
    r = registered()
    engine = create_engine(make_url(r["reader_url"]).set(drivername="postgresql+psycopg"))
    with engine.connect() as connection:
        count = connection.execute(text("SELECT count(*) FROM product_questions")).scalar_one()
    engine.dispose()
    return count


async def run(label):
    if label not in {"before-fix", "final"}:
        raise ValueError("只允许已登记的回放阶段")
    output = EVIDENCE / "display-replay" / label
    output.mkdir(parents=True, exist_ok=False)
    answer = load(EVIDENCE / "browser-answer.json")
    validate_numeric_answer(answer)
    before = await asyncio.to_thread(question_count)
    encoded = base64.b64encode(
        json.dumps(
            {"code": "OK", "message": "frozen response replay", "trace_id": None, "data": answer},
            ensure_ascii=False,
        ).encode()
    ).decode()
    process = await asyncio.create_subprocess_exec(
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-first-run",
        "--remote-debugging-port=8771",
        "--remote-allow-origins=http://127.0.0.1:8771",
        "--user-data-dir=" + str(PRIVATE / "edge-display-profile"),
        "about:blank",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with httpx.AsyncClient() as client:
            async with asyncio.timeout(30):
                while True:
                    try:
                        target = (
                            await client.put("http://127.0.0.1:8771/json/new?about:blank")
                        ).json()
                        break
                    except httpx.HTTPError:
                        await asyncio.sleep(0.2)
        async with websockets.connect(
            target["webSocketDebuggerUrl"],
            origin="http://127.0.0.1:8771",
            max_size=20 * 1024 * 1024,
        ) as ws:
            seq = 0

            async def call(method, params=None):
                nonlocal seq
                seq += 1
                request_id = seq
                await ws.send(
                    json.dumps({"id": request_id, "method": method, "params": params or {}})
                )
                while True:
                    event = json.loads(await asyncio.wait_for(ws.recv(), 30))
                    if event.get("method") == "Fetch.requestPaused":
                        seq += 1
                        await ws.send(
                            json.dumps(
                                {
                                    "id": seq,
                                    "method": "Fetch.fulfillRequest",
                                    "params": {
                                        "requestId": event["params"]["requestId"],
                                        "responseCode": 200,
                                        "responseHeaders": [
                                            {"name": "Content-Type", "value": "application/json"}
                                        ],
                                        "body": encoded,
                                    },
                                }
                            )
                        )
                    if event.get("id") == request_id:
                        if "error" in event:
                            raise ValueError(event["error"])
                        return event.get("result", {})

            async def evaluate(expression):
                response = await call(
                    "Runtime.evaluate",
                    {"expression": expression, "awaitPromise": True, "returnByValue": True},
                )
                if "exceptionDetails" in response:
                    raise ValueError(response["exceptionDetails"]["text"])
                return response.get("result", {}).get("value")

            async def until(expression):
                async with asyncio.timeout(30):
                    while not await evaluate(expression):  # noqa: ASYNC110 -- 外部浏览器状态
                        await asyncio.sleep(0.1)

            await call("Page.enable")
            await call("Network.enable")
            await call("Network.clearBrowserCookies")
            await call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 1440, "height": 1100, "deviceScaleFactor": 1, "mobile": False},
            )
            await call("Page.navigate", {"url": "http://127.0.0.1:8769/upload"})
            await until(
                "document.querySelector('#login') && !document.querySele"
                "ctor('#login').classList.contains('hidden')"
            )
            token = load(PRIVATE / "tokens.json")["owner"]
            await evaluate(
                "document.querySelector('#token').value="
                + json.dumps(token)
                + ";document.querySelector('#loginButton').click()"
            )
            await until("document.querySelector('#documents').options.length>=4")
            doc = load(EVIDENCE / "rbrk-processing.json")["doc_id"]
            await evaluate(
                "document.querySelector('#documents').value="
                + json.dumps(doc)
                + ";document.querySelector('#documents').dispatchEvent(new Event('change'))"
            )
            await until("document.querySelectorAll('.stage').length===5")
            await call(
                "Fetch.enable",
                {"patterns": [{"urlPattern": "*/api/v1/answers", "requestStage": "Request"}]},
            )
            await evaluate(
                "document.querySelector('#question').value='2025-02-01 至"
                " 2026-01-31 的营业收入是多少';document.querySelector('#question"
                "Form').requestSubmit()"
            )
            await until(
                "!document.querySelector('#askButton').disabled && docum"
                "ent.querySelector('#answer').textContent.includes('1316"
                "191')"
            )
            image = await call(
                "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True}
            )
            await asyncio.to_thread(
                (output / "desktop.png").write_bytes, base64.b64decode(image["data"])
            )
            await call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
            )
            await asyncio.sleep(0.2)
            metrics = await evaluate(
                "({documentWidth:document.documentElement.scrollWidth,wi"
                "ndowWidth:window.innerWidth,clientWidth:document.docume"
                "ntElement.clientWidth})"
            )
            passed = all(value <= 390 for value in metrics.values())
            image = await call(
                "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True}
            )
            await asyncio.to_thread(
                (output / "mobile.png").write_bytes, base64.b64decode(image["data"])
            )
            after = await asyncio.to_thread(question_count)
            result = {
                "mode": "frozen_response_replay",
                "mobile_expected_width": 390,
                "metrics": metrics,
                "passed": passed,
                "question_requests_before": before,
                "question_requests_after": after,
                "new_question_requests": after - before,
                "answer_fixture": "../../browser-answer.json",
                "html_sha256": hashlib.sha256(
                    (ROOT / "backend/app/api/static/upload.html").read_bytes()
                ).hexdigest(),
            }
            await asyncio.to_thread(
                (output / "result.json").write_text,
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            if after != before:
                raise ValueError("回放意外发送了真实问答请求")
            if not passed:
                raise ValueError("固定390像素视口溢出：" + str(metrics))
            print(json.dumps(result, ensure_ascii=False))
    finally:
        process.terminate()
        async with asyncio.timeout(15):
            await process.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    asyncio.run(run(parser.parse_args().label))
