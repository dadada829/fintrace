"""统一入口不能接受缺用例、跳过、异源回执或被改写的原始结果。"""

import pytest
from scripts import p6_unified_acceptance as acceptance


def junit(tmp_path, content):
    path = tmp_path / "junit.xml"
    path.write_text(f"<testsuites><testsuite>{content}</testsuite></testsuites>", encoding="utf-8")
    return path


EXPECTED = [{"classname": "tests.test_sample", "name": "test_bound[x]"}]


def test_exact_passed_case_is_accepted(tmp_path):
    path = junit(tmp_path, '<testcase classname="tests.test_sample" name="test_bound[x]"/>')
    assert acceptance.read_junit(path, EXPECTED)["passed"]


@pytest.mark.parametrize(
    "content",
    [
        "",
        '<testcase classname="tests.test_other" name="test_bound[x]"/>',
        '<testcase classname="tests.test_sample" name="test_bound[y]"/>',
        '<testcase classname="tests.test_sample" name="test_bound[x]"><skipped/></testcase>',
        '<testcase classname="tests.test_sample" name="test_bound[x]"><failure/></testcase>',
        '<testcase classname="tests.test_sample" name="test_bound[x]"><error/></testcase>',
        '<testcase classname="tests.test_sample" name="test_bound[x]"/>' * 2,
    ],
)
def test_incomplete_or_wrong_cases_never_pass(tmp_path, content):
    assert not acceptance.read_junit(junit(tmp_path, content), EXPECTED)["passed"]


def test_changed_source_is_rejected(tmp_path):
    path = tmp_path / "source.py"
    path.write_text("original", encoding="utf-8")
    candidate = {"sources": [{"path": "source.py", "sha256": acceptance.digest(path)}]}
    acceptance.verify_sources(candidate, tmp_path)
    path.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="冻结源码已变化"):
        acceptance.verify_sources(candidate, tmp_path)


def test_junit_dtd_is_rejected(tmp_path):
    path = tmp_path / "junit.xml"
    path.write_text('<!DOCTYPE x [<!ENTITY a "expanded">]><testsuites/>', encoding="utf-8")
    with pytest.raises(ValueError, match="DTD"):
        acceptance.read_junit(path, EXPECTED)


@pytest.mark.parametrize("mutation", ["foreign", "raw_tamper", "interrupted"])
def test_status_rejects_foreign_tampered_or_incomplete_latest_attempt(
    tmp_path, monkeypatch, mutation
):
    candidate = {
        "groups": {"unit": {"expected": EXPECTED}},
        "external_gates": ["windows_two_identities"],
    }
    monkeypatch.setattr(acceptance, "load_candidate", lambda _: (candidate, "frozen"))
    directory = tmp_path / "unit" / "attempt-001"
    directory.mkdir(parents=True)
    path = junit(directory, '<testcase classname="tests.test_sample" name="test_bound[x]"/>')
    (directory / "pytest.log").write_text("passed", encoding="utf-8")
    receipt = {
        "candidate_sha256": "frozen",
        "returncode": 0,
        "junit_sha256": acceptance.digest(path),
        "log_sha256": acceptance.digest(directory / "pytest.log"),
    }
    acceptance.write_json(directory / "receipt.json", receipt)
    assert acceptance.status(tmp_path)["groups"]["unit"]["passed"]
    if mutation == "foreign":
        receipt["candidate_sha256"] = "old-candidate"
        acceptance.write_json(directory / "receipt.json", receipt)
    elif mutation == "raw_tamper":
        path.write_text("<testsuites/>", encoding="utf-8")
    else:
        (tmp_path / "unit" / "attempt-002").mkdir()
    result = acceptance.status(tmp_path)
    assert not result["groups"]["unit"]["passed"]
    assert result["status"] == "incomplete" and result["external_pending"]
