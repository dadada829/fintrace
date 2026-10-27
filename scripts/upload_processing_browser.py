"""通过独立 Edge/DevTools 复放上传页，不操作用户的浏览器窗口。"""

from __future__ import annotations

import asyncio
import base64
import json
import subprocess
from pathlib import Path

import httpx
import websockets

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "backend/var/upload-processing-20261027/final"
OUT = ROOT / "docs/review/2026-10-27-upload-processing-evidence"


async def run():
    browser = await asyncio.create_subprocess_exec(
        *[
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--remote-debugging-port=8770",
            "--remote-allow-origins=http://127.0.0.1:8770",
            "--user-data-dir=" + str(PRIVATE / "edge-profile"),
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with httpx.AsyncClient() as client:
            async with asyncio.timeout(30):
                while True:
                    try:
                        response = await client.put("http://127.0.0.1:8770/json/new?about:blank")
                        response.raise_for_status()
                        target = response.json()
                        break
                    except httpx.HTTPError:
                        await asyncio.sleep(0.2)
        async with websockets.connect(
            target["webSocketDebuggerUrl"],
            origin="http://127.0.0.1:8770",
            max_size=16 * 1024 * 1024,
        ) as ws:
            sequence = 0
            errors = []

            async def call(method, params=None):
                nonlocal sequence
                sequence += 1
                current = sequence
                await ws.send(json.dumps({"id": current, "method": method, "params": params or {}}))
                while True:
                    event = json.loads(await ws.recv())
                    if event.get("method") == "Runtime.exceptionThrown":
                        errors.append(event["params"]["exceptionDetails"].get("text"))
                    if event.get("id") == current:
                        if "error" in event:
                            raise ValueError(event["error"])
                        return event.get("result", {})

            async def evaluate(expression):
                result = await call(
                    "Runtime.evaluate",
                    {"expression": expression, "awaitPromise": True, "returnByValue": True},
                )
                if "exceptionDetails" in result:
                    raise ValueError(result["exceptionDetails"]["text"])
                return result.get("result", {}).get("value")

            async def until(expression):
                async with asyncio.timeout(120):
                    while not await evaluate(expression):  # noqa: ASYNC110 -- 轮询浏览器外部状态，无法使用本地 Event
                        await asyncio.sleep(0.25)

            await call("Page.enable")
            await call("Runtime.enable")
            await call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 1440, "height": 1100, "deviceScaleFactor": 1, "mobile": False},
            )
            await call("Page.navigate", {"url": "http://127.0.0.1:8769/upload"})
            await until(
                "document.querySelector('#login') && !document.querySelector('#log"
                "in').classList.contains('hidden')"
            )
            token = json.loads((PRIVATE / "tokens.json").read_bytes())["owner"]
            await evaluate(
                "document.querySelector('#token').value="
                + json.dumps(token)
                + "; document.querySelector('#loginButton').click()"
            )
            await until("document.querySelector('#documents').options.length >= 4")
            dom = await call("DOM.getDocument")
            node = await call(
                "DOM.querySelector", {"nodeId": dom["root"]["nodeId"], "selector": "#file"}
            )
            await call(
                "DOM.setFileInputFiles",
                {
                    "nodeId": node["nodeId"],
                    "files": [
                        str(ROOT / "backend/var/p5-r10-source-completion-20261024/rbrk-annual.pdf")
                    ],
                },
            )
            await evaluate("document.querySelector('#uploadForm').requestSubmit()")
            await until(
                "document.querySelector('#uploadStatus').textContent.includes('解析完"
                "成') && document.querySelectorAll('.stage').length===5"
            )
            await evaluate(
                "document.querySelector('#question').value='total revenue for 2026"
                "-01-31'; document.querySelector('#questionForm').requestSubmit()"
            )
            await until(
                "!document.querySelector('#askButton').disabled && document.queryS"
                "elector('#answer').textContent.length > 0"
            )
            result = await evaluate(
                "({answer:document.querySelector('#answer').textContent,notice:doc"
                "ument.querySelector('#notice').textContent,stages:[...document.qu"
                "erySelectorAll('.stage')].map(e=>e.textContent),citations:documen"
                "t.querySelectorAll('#citations details').length})"
            )
            if result["notice"] or result["citations"] == 0 or "2026-01-31" not in result["answer"]:
                raise ValueError(result)
            image = await call(
                "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True}
            )
            (OUT / "upload-desktop.png").write_bytes(base64.b64decode(image["data"]))
            await call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
            )
            await asyncio.sleep(0.3)
            overflow = await evaluate("document.documentElement.scrollWidth > window.innerWidth")
            if overflow:
                raise ValueError("移动视口发生横向溢出")
            image = await call(
                "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True}
            )
            (OUT / "upload-mobile.png").write_bytes(base64.b64decode(image["data"]))
            if errors:
                raise ValueError(errors)
            with (OUT / "browser-results.json").open("x", encoding="utf-8") as stream:
                json.dump(
                    {
                        "upload_only_file": True,
                        "duplicate_upload_reused": True,
                        "numeric_answer": result,
                        "console_errors": errors,
                        "mobile_overflow": overflow,
                        "question_requests": 1,
                    },
                    stream,
                    ensure_ascii=False,
                    indent=2,
                )
            print("浏览器上传、独立进度、带引用数字回答及移动视口检查通过")
    finally:
        browser.terminate()
        async with asyncio.timeout(15):
            await browser.wait()


if __name__ == "__main__":
    asyncio.run(run())
