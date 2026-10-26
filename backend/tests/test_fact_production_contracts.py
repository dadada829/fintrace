"""显式启用、名录绑定及确认输入的产品契约。"""

import pytest
from pydantic import ValidationError

from app.api.routers.fact_production import EntityConfirmation
from app.config.models import IngestSection
from app.facts.production import checked_identity


def test_existing_instances_do_not_silently_start_writing_facts():
    assert not IngestSection().auto_facts_enabled


@pytest.mark.parametrize(
    "values", [{"issuer_catalog_file": "catalog.json"}, {"issuer_catalog_sha256": "a" * 64}]
)
def test_catalog_path_and_digest_are_one_binding(values):
    with pytest.raises(ValidationError):
        IngestSection(**values)


def test_confirmation_has_no_paid_or_arbitrary_write_target_options():
    body = {
        "namespace": "sec-cik",
        "value": "320193",
        "name": "Apple Inc.",
        "actor": "reviewer",
        "reason": "核对原文确认",
    }
    for field in ("database_url", "llm", "observations", "producer_version"):
        with pytest.raises(ValidationError):
            EntityConfirmation(**body, **{field: "unexpected"})


@pytest.mark.parametrize(
    "namespace,value",
    [("sec-cik", "0"), ("cn-sse", "000000"), ("cn-szse", "１２３４５６"), ("unknown", "123456")],
)
def test_manual_confirmation_cannot_bypass_identifier_validation(namespace, value):
    with pytest.raises(ValueError):
        checked_identity(namespace, value, "Example")


@pytest.mark.parametrize("field", ["actor", "reason"])
def test_confirmation_cannot_have_blank_audit_declaration(field):
    body = {
        "namespace": "sec-cik",
        "value": "320193",
        "actor": "reviewer",
        "reason": "核对原文确认",
    }
    body[field] = "   "
    with pytest.raises(ValidationError):
        EntityConfirmation(**body)
