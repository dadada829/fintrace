"""用户采用助手结论后，保存记录仍不得冒记责任或改变已核算方向。"""

import json
import sys

import pytest
from scripts import p5_record_assisted_direction_review as review


@pytest.fixture(scope="module")
def payloads():
    return review.build_payloads()


@pytest.mark.parametrize("field,value", [("review_actor", "user"), ("review_label", True)])
def test_verify_rejects_misattributed_or_reversed_review(
    tmp_path, monkeypatch, payloads, field, value
):
    for name, raw in payloads.items():
        (tmp_path / name).write_bytes(raw)
    records = json.loads(payloads["review.json"])
    records[0][field] = value
    (tmp_path / "review.json").write_bytes(review.json_bytes(records))
    monkeypatch.setattr(review, "OUT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["review", "--verify-only"])
    with pytest.raises(ValueError, match="重新核算的证据不一致"):
        review.main()
