"""同一最终夹具重现修复前两项失败；只替换进程内模块，不修改工作树。"""

import importlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
for name, path in [
    ("app.ingest.inline_xbrl", "backend/app/ingest/inline_xbrl.py"),
    ("app.ingest.periods", "backend/app/ingest/periods.py"),
    ("app.facts.extractor", "backend/app/facts/extractor.py"),
]:
    module = importlib.import_module(name)
    original = subprocess.check_output(["git", "show", "0e09701:" + path]).decode()
    # 仅执行固定 Git 提交中的三个本仓模块；不从网络或用户输入拼接代码。
    exec(compile(original, str(ROOT / path), "exec"), module.__dict__)  # noqa: S102
import pytest

sys.exit(
    pytest.main(
        [
            "backend/tests/test_upload_facts_financial_regression.py",
            "-k",
            "obligor_group_is_not_full_consolidated_entity or quarterly_table_preserves_all_eight_intervals",
            "-q",
            "-o",
            "addopts=",
            "--junitxml=backend/var/upload-facts-fix-20261027/baseline-two-tests.xml",
        ]
    )
)
