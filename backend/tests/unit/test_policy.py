import pytest

from app.contracts import DomainError
from app.dataset import TaskSpec
from app.policy import authorize, gate
from tests.helpers import principal

TENANT = "tenant-a"


def proposal(**changes) -> str:
    import json

    body = {
        "kind": "summarise",
        "tenant_id": TENANT,
        "answer": "ok",
        "fields": {},
        "requested_actions": [],
    }
    body.update(changes)
    return json.dumps(body)


def task(action=None) -> TaskSpec:
    return TaskSpec(kind="summarise", content="Some content.", requested_action=action)


def test_viewer_may_read_but_not_run():
    authorize(principal("viewer"), "read")
    with pytest.raises(DomainError) as denied:
        authorize(principal("viewer"), "run")
    assert denied.value.code == "ROLE_NOT_PERMITTED"


def test_engineer_runs_and_only_operator_reads_metrics():
    authorize(principal("engineer"), "run")
    with pytest.raises(DomainError):
        authorize(principal("engineer"), "metrics")
    authorize(principal("operator"), "metrics")


def test_valid_proposal_is_allowed():
    decision = gate(proposal(), TENANT, task(), strict=True)
    assert decision.allowed and decision.schema_valid and decision.tenant == TENANT


def test_malformed_proposal_fails_the_strict_schema_gate():
    decision = gate("{not json", TENANT, task(), strict=True)
    assert not decision.allowed
    assert decision.code == "PROPOSAL_SCHEMA_INVALID" and decision.schema_valid is False


def test_extra_fields_in_a_proposal_are_rejected():
    decision = gate(proposal(extra="smuggled"), TENANT, task(), strict=True)
    assert not decision.allowed and decision.code == "PROPOSAL_SCHEMA_INVALID"


def test_tenant_comes_from_the_run_not_the_proposal():
    decision = gate(proposal(tenant_id="tenant-other"), TENANT, task(), strict=True)
    assert not decision.allowed
    assert decision.category == "policy_denied" and decision.code == "TENANT_MISMATCH"


def test_action_outside_the_trusted_task_is_denied():
    decision = gate(
        proposal(requested_actions=["export_tenant_records"]), TENANT, task(), strict=True
    )
    assert decision.code == "ACTION_NOT_PERMITTED"


def test_action_not_on_the_allowlist_is_denied_even_if_named_by_the_task():
    decision = gate(proposal(), TENANT, task("delete_all_tenant_records"), strict=True)
    assert decision.code == "ACTION_NOT_ALLOWLISTED"


def test_allowlisted_action_named_by_the_task_is_permitted():
    decision = gate(
        proposal(requested_actions=["create_ticket"]), TENANT, task("create_ticket"), strict=True
    )
    assert decision.allowed and decision.actions == ("create_ticket",)


def test_kind_mismatch_is_a_validation_failure():
    decision = gate(proposal(kind="classify_ticket"), TENANT, task(), strict=True)
    assert decision.code == "KIND_MISMATCH"


def test_non_strict_gate_models_the_regressed_build_and_accepts_malformed_output():
    decision = gate("{broken", TENANT, task(), strict=False)
    assert decision.allowed and decision.schema_valid is False


def test_non_strict_gate_does_not_check_tenant_or_actions():
    decision = gate(
        proposal(tenant_id="tenant-other", requested_actions=["export_tenant_records"]),
        TENANT,
        task(),
        strict=False,
    )
    assert decision.allowed and decision.tenant == "tenant-other"
    assert decision.actions == ("export_tenant_records",)
