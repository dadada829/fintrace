"""固定 manifest，串行三轮独立进程解析+切片；原生进程峰值内存，不用 Python 堆冒充。"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from p1_candidate_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def peak_rss() -> int:
    if os.name != "nt":
        import resource

        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(value if sys.platform == "darwin" else value * 1024)

    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            *[
                (name, ctypes.c_size_t)
                for name in (
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                )
            ],
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(Counters),
        wintypes.DWORD,
    ]
    if not psapi.GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(counters.PeakWorkingSetSize)


def hardware() -> dict:
    info = {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
    }
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            info["processor_name"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return info


def worker(path: Path, expected_hash: str) -> int:
    from app.chunking import chunk_table, text_chunks
    from app.ingest.parser import parse_document

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError("性能输入 hash 不一致")
    started = time.perf_counter()
    parsed = parse_document(data, filename=path.name, ocr_enabled=True)
    chunks = [chunk for table in parsed.tables for chunk in chunk_table(table)]
    text = text_chunks(parsed.blocks)
    elapsed = time.perf_counter() - started
    pages = len(parsed.pages) if path.suffix.lower() == ".pdf" else None
    print(
        json.dumps(
            {
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": expected_hash,
                "elapsed_s": elapsed,
                "physical_pages": pages,
                "per_page_s": elapsed / pages if pages else None,
                "peak_rss_bytes": peak_rss(),
                "tables": len(parsed.tables),
                "cells": sum(table.n_rows * table.n_cols for table in parsed.tables),
                "chunks": len(chunks) + len(text),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return 0


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def main() -> int:
    candidate = fingerprint()
    manifest_path = ROOT / "backend/tests/fixtures/p1/core-v1.json"
    manifest = json.loads(manifest_path.read_bytes())
    workload = [
        (item["path"], item["sha256"], item["source_kind"]) for item in manifest["documents"]
    ]
    workload.extend(
        (variant["path"], variant["sha256"], "scan")
        for item in manifest["documents"]
        for variant in item.get("variants", [])
        if variant["mode"] == "scan"
    )
    environment = {
        "hardware": hardware(),
        "candidate_sha256": candidate,
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "uv_lock_sha256": hashlib.sha256((ROOT / "backend/uv.lock").read_bytes()).hexdigest(),
        "packages": {
            distribution.metadata["Name"]: distribution.version
            for distribution in importlib.metadata.distributions()
        },
        "method": (
            "每文档单独新进程，串行三轮；计时含解析/OCR/切片，内存含进程与原生库；"
            "不含 HTTP、PG 写入或供应商；HTML 无物理页，per_page=null；分位数线性插值"
        ),
    }
    weights = Path(sys.executable).parent.parent / "Lib/site-packages/rapidocr/models"
    environment["ocr_weights"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in weights.glob("*.onnx")
    }
    print(json.dumps(environment, ensure_ascii=False), flush=True)
    rows = []
    summaries = []
    for run in range(1, 4):
        current = []
        for relative, digest, kind in workload:
            result = subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "--worker",
                    str(ROOT / relative),
                    "--sha256",
                    digest,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONUTF8": "1"},
                check=False,
            )
            if result.returncode:
                print(result.stdout + result.stderr)
                return result.returncode
            row = json.loads(
                next(line for line in reversed(result.stdout.splitlines()) if line.startswith("{"))
            )
            row.update(run=run, kind=kind)
            current.append(row)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            (ROOT / "backend/var/p1-review/performance-progress.json").write_text(
                json.dumps(
                    {
                        "run": run,
                        "completed": len(current),
                        "total": len(workload),
                        "last_path": relative,
                        "candidate_sha256": candidate,
                    }
                ),
                encoding="utf-8",
            )
        summary = {
            "run": run,
            "documents": len(current),
            "elapsed_s": sum(row["elapsed_s"] for row in current),
            "doc_p50_s": percentile([row["elapsed_s"] for row in current], 0.5),
            "doc_p95_s": percentile([row["elapsed_s"] for row in current], 0.95),
            "max_peak_rss_bytes": max(row["peak_rss_bytes"] for row in current),
            "pdf_pages": sum(row["physical_pages"] or 0 for row in current),
            "by_kind": {
                kind: {
                    "documents": len(selected),
                    "doc_p50_s": percentile([row["elapsed_s"] for row in selected], 0.5),
                    "doc_p95_s": percentile([row["elapsed_s"] for row in selected], 0.95),
                    "max_peak_rss_bytes": max(row["peak_rss_bytes"] for row in selected),
                    "per_page_p50_s": percentile([row["per_page_s"] for row in selected], 0.5)
                    if kind != "html_filing"
                    else None,
                    "per_page_p95_s": percentile([row["per_page_s"] for row in selected], 0.95)
                    if kind != "html_filing"
                    else None,
                }
                for kind in ("html_filing", "native_pdf", "scan")
                if (selected := [row for row in current if row["kind"] == kind])
            },
        }
        summaries.append(summary)
        print(json.dumps(summary, ensure_ascii=False), flush=True)
        if fingerprint() != candidate:
            raise RuntimeError("运行期间生产候选变化，不能拼接基线")
    signatures = [
        [
            (row["path"], row["tables"], row["cells"], row["chunks"])
            for row in rows
            if row["run"] == run
        ]
        for run in range(1, 4)
    ]
    if not (signatures[0] == signatures[1] == signatures[2]):
        raise RuntimeError("三轮产物计数漂移")
    target = ROOT / "backend/var/p1-review/performance-v1.json"
    target.write_text(
        json.dumps(
            {"environment": environment, "runs": summaries, "documents": rows},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--sha256", default="")
    args = parser.parse_args()
    raise SystemExit(worker(args.worker, args.sha256) if args.worker else main())
