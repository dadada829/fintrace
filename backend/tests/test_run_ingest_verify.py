"""`scripts/run_ingest.py` verify 阶段判定逻辑的单测（2026-09-21 审查 R-14）。

脚本不是包，用 importlib 按路径加载。值得为它单独立一个文件的原因：
这条判定曾经读过错数 —— 打印完 rerank 分数，闸门却读向量相似度（两次实测
0.9990 vs 0.5362、0.9995 vs 0.5524）。把判定抽成纯函数后，"重排后不看向量
相似度"才能被测试钉死，否则它随时可能被改回去而没有任何人发现。
"""

from __future__ import annotations

import importlib.util
import json
import sys
import uuid
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "run_ingest.py"


def _load_script() -> ModuleType:
    """按路径加载 run_ingest.py（避免把 scripts/ 变成包或动 sys.path 全局状态）。"""
    spec = importlib.util.spec_from_file_location("run_ingest_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def script() -> ModuleType:
    return _load_script()


class TestVerdict:
    """通过判定的口径：有 rerank 分数时只看 rerank 分数。"""

    def test_reranked_ignores_low_vector_similarity(self, script: ModuleType):
        """GS 答案行片实测向量相似度 0.4679 < 0.5：重排成功不能被判成 SUSPECT。

        这正是 R-14 的原始症状 —— 判定读的是向量相似度，而重排把该片提到
        第 1（score 0.9990）。两个数都构造自实测值。
        """
        assert script.verdict(vector_similarity=0.4679, rerank_score=0.9990) is True

    def test_reranked_ignores_high_vector_similarity(self, script: ModuleType):
        """反向：向量相似度很高但 rerank 不认，同样只能按 rerank 判。"""
        assert script.verdict(vector_similarity=0.95, rerank_score=0.5) is False

    def test_vector_path_uses_vector_similarity(self, script: ModuleType):
        """没有重排分数（纯向量路径）时保持原语义：向量相似度说话。"""
        assert script.verdict(vector_similarity=0.6, rerank_score=None) is True
        assert script.verdict(vector_similarity=0.4, rerank_score=None) is False

    def test_threshold_boundaries(self, script: ModuleType):
        """阈值取 >=（含边界）：0.5 / 0.9 这两个数来自实测分布，钉死防漂移。"""
        assert script.verdict(vector_similarity=0.5, rerank_score=None) is True
        assert script.verdict(vector_similarity=0.4999, rerank_score=None) is False
        assert script.verdict(vector_similarity=0.1, rerank_score=0.9) is True
        assert script.verdict(vector_similarity=0.1, rerank_score=0.8999) is False

    def test_threshold_constants_are_the_documented_ones(self, script: ModuleType):
        """阈值本身也是契约的一部分：改了就是改了判定口径，必须是有意识的。"""
        assert script.VECTOR_VERDICT_THRESHOLD == 0.5
        assert script.RERANK_VERDICT_THRESHOLD == 0.9


class TestResolveScopedLimit:
    """--rerank-candidates 的钳制：可以钳，但必须留一句话。"""

    def test_no_clamp_when_within_budget(self, script: ModuleType):
        effective, note = script.resolve_scoped_limit(50, max_documents=100)
        assert effective == 50
        assert note is None

    def test_clamp_is_announced_not_silent(self, script: ModuleType):
        """传 200 实际用 100：必须打出发生了什么，而不是只在"请求 top-100"里体现。"""
        effective, note = script.resolve_scoped_limit(200, max_documents=100)
        assert effective == 100
        assert note is not None
        assert "200" in note and "100" in note

    def test_equal_to_budget_is_not_a_clamp(self, script: ModuleType):
        """恰好等于上限不是钳制：不给无意义的提示。"""
        effective, note = script.resolve_scoped_limit(100, max_documents=100)
        assert effective == 100
        assert note is None

    def test_default_candidates_fit_max_documents(self, script: ModuleType):
        """默认 50 条候选必须落在默认 max_documents=100 之内，否则默认路径就在钳制。"""
        effective, note = script.resolve_scoped_limit(script.RERANK_CANDIDATES, max_documents=100)
        assert note is None
        assert effective == script.RERANK_CANDIDATES


def test_script_imports_cleanly_under_pytest_capture(script: ModuleType):
    """模块级副作用（stdout reconfigure / sys.path）不能把测试环境搞坏。

    run_ingest.py 在导入时会把 stdout 重配为 UTF-8 + replace 并往 sys.path
    插 backend/。加载后这两样都还在预期范围内，否则这个测试文件本身会变成
    "在我机器上能跑"。
    """
    assert script.RERANK_CANDIDATES > 0
    assert any("backend" in entry for entry in sys.path)
    assert script.find_sample("definitely-not-a-real-sample") is None


class TestBatchMeterRecord:
    """每批计量记录（2026-09-21 优化审查 O-11 第 1 步）。

    这些字段存在的理由只有一个：把"向量化到底慢在哪"变成可裁决的问题 ——
    历史记录里 734.6 s ≈ 4.62 s/批，而今天实测 0.63~0.81 s/批，差 6.6×，
    没有每批计量就只能猜是"服务端限速"还是"服务端慢"。
    """

    def test_record_carries_the_deciding_fields(self, script: ModuleType):
        record = script.batch_meter_record(
            doc_id=uuid.uuid4(),
            batch_index=3,
            model="BAAI/bge-m3",
            texts=["abc", "de"],
            prompt_tokens=42,
            retries=2,
            api_elapsed_s=0.645,
            db_elapsed_s=0.005,
            wall_s=0.651,
            done=96,
            tokens_total=3078,
        )

        assert record["texts"] == 2
        assert record["chars"] == 5, "字符数由文本自己算，不靠调用方传"
        assert record["retries"] == 2
        assert record["batch_index"] == 3
        # 三个耗时都要在：缺任何一个都无法把墙钟拆成"服务端 / DB / 其他"
        for field in ("api_elapsed_s", "db_elapsed_s", "wall_s"):
            assert field in record

    def test_record_is_json_serializable_with_utc_timestamp(self, script: ModuleType):
        record = script.batch_meter_record(
            doc_id=uuid.uuid4(),
            batch_index=1,
            model="m",
            texts=["x"],
            prompt_tokens=1,
            retries=0,
            api_elapsed_s=0.1,
            db_elapsed_s=0.0,
            wall_s=0.1,
            done=1,
            tokens_total=1,
        )

        parsed = json.loads(json.dumps(record))
        assert parsed["ts"].endswith("+00:00"), "时间戳必须是带时区的 UTC（同全项目约定）"

    def test_append_writes_one_line_per_batch(self, script: ModuleType, tmp_path: Path):
        path = tmp_path / "nested" / "meter.jsonl"
        script.append_meter_record(path, {"batch_index": 1})
        script.append_meter_record(path, {"batch_index": 2})

        lines = path.read_text(encoding="utf-8").strip().splitlines()

        assert len(lines) == 2, "只追加、不覆盖历史（每批一行）"
        assert [json.loads(line)["batch_index"] for line in lines] == [1, 2]
