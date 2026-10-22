"""独立延迟门的固定用例、运行配置和原始证据语义；status 必须重新计算。"""

import json

from scripts.p6_governance_latency_summary import summarize

NODE = (
    "tests/test_p6_decision_races_integration.py::"
    "test_fifty_uncontended_create_approve_read_baseline"
)
EXPECTED = [
    {
        "nodeid": NODE,
        "path": "tests/test_p6_decision_races_integration.py",
        "classname": "tests.test_p6_decision_races_integration",
        "name": "test_fifty_uncontended_create_approve_read_baseline",
    }
]
TRANSPORT = "本机 ASGI + 真实 PostgreSQL；不含浏览器/HTTP 网络与人工等待"
CONFIG = {"samples": 50, "warmup_excluded": 0, "concurrency": 1, "pool_size": 8}
FILES = ("execution.json", "junit.xml", "pytest.log", "evidence/baseline.json", "latency.json")


def read(path):
    if path.is_symlink() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("延迟证据大小/路径无效")
    return json.loads(path.read_text(encoding="utf-8"))


def summary(source):
    return {
        "definition": "nearest-rank; all samples; ns; no excluded warmup",
        "rows": [
            {"operation": op, **summarize([row[f"{op}_ns"] for row in source["samples"]])}
            for op in ("create", "approve", "read")
        ],
        "scope": source["transport"],
    }


def validate(attempt, candidate, fingerprint):
    from scripts.p6_unified_acceptance import read_junit

    for name in FILES:
        path = attempt / name
        if path.is_symlink() or not path.resolve().is_relative_to(attempt.resolve()):
            raise ValueError("延迟证据路径越界")
    plan = candidate["isolated_latency"]
    if plan != {"expected": EXPECTED, "config": CONFIG}:
        raise ValueError("延迟门用例/配置不符")
    run = read(attempt / "execution.json")
    source = read(attempt / "evidence/baseline.json")
    nonce = candidate.get("external_nonce")
    if not nonce or any(
        row.get("candidate_sha256") != fingerprint or row.get("candidate_nonce") != nonce
        for row in (run, source)
    ):
        raise ValueError("延迟证据不属于当前候选")
    if (
        run["kind"] != "isolated_latency"
        or run["expected"] != EXPECTED
        or run["exclusive"] is not True
        or run["returncode"] != 0
        or type(run["returncode"]) is not int
        or not isinstance(run["run_id"], str)
        or len(run["run_id"]) != 64
        or run["run_id"] != source["run_id"]
        or type(run["pid"]) is not int
        or run["pid"] <= 0
        or run["pid"] != source["pid"]
        or type(run["started_ns"]) is not int
        or type(run["finished_ns"]) is not int
        or not 0 < run["started_ns"] < run["finished_ns"]
    ):
        raise ValueError("延迟必须是固定用例的完整独立串行进程")
    report = read_junit(attempt / "junit.xml", EXPECTED)
    if not report["passed"]:
        raise ValueError("延迟 JUnit 用例身份/成功数不符")
    if any(
        type(source[k]) is not int or source[k] != v for k, v in CONFIG.items() if k != "samples"
    ):
        raise ValueError("延迟测量配置不符")
    rows = source["samples"]
    if not isinstance(rows, list) or len(rows) != CONFIG["samples"]:
        raise ValueError("延迟每操作必须恰有 50 样本")
    if any(type(r["sample"]) is not int for r in rows) or [r["sample"] for r in rows] != list(
        range(1, 51)
    ):
        raise ValueError("延迟样本序号不完整")
    current, login, version, max_connections = source["environment"]
    if (
        not isinstance(current, str)
        or not current.startswith("p6_application_")
        or current != login
        or not isinstance(version, str)
        or not version.startswith("PostgreSQL ")
        or not isinstance(max_connections, str)
        or not max_connections.isdigit()
        or int(max_connections) <= 0
        or source["audit_direct_write"] is not False
        or type(source["business_sends"]) is not int
        or source["business_sends"] != 0
        or source["transport"] != TRANSPORT
    ):
        raise ValueError("延迟缺少实际受限登录/权限/传输证据")
    computed = summary(source)
    if read(attempt / "latency.json") != computed:
        raise ValueError("延迟汇总与原始样本重算不符")
    return {"passed": True, **report, "summary": computed}
