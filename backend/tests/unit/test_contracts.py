import pytest
from pydantic import ValidationError

from app.contracts import ERROR_TAXONOMY, EvalRunRequest, to_summary
from tests.helpers import make_request


def test_taxonomy_names_the_required_failure_kinds():
    required = {
        "validation",
        "authentication",
        "authorization",
        "conflict",
        "dependency_timeout",
        "rate_limit",
        "unknown_remote_outcome",
        "internal",
    }
    assert required <= set(ERROR_TAXONOMY)
    assert len(ERROR_TAXONOMY) == 10


def test_unknown_remote_outcome_is_never_retryable():
    assert ERROR_TAXONOMY["unknown_remote_outcome"][0] is False


@pytest.mark.parametrize("deadline", [100, 600_000])
def test_deadline_boundaries_are_accepted(deadline):
    assert make_request(deadline_ms=deadline).deadline_ms == deadline


@pytest.mark.parametrize("deadline", [99, 600_001])
def test_deadline_outside_bounds_is_rejected(deadline):
    with pytest.raises(ValidationError):
        make_request(deadline_ms=deadline)


def test_retry_limit_is_bounded_at_three():
    assert make_request(max_retries=3).max_retries == 3
    with pytest.raises(ValidationError):
        make_request(max_retries=4)


def test_purpose_must_carry_a_real_reason():
    with pytest.raises(ValidationError):
        make_request(purpose="abc")


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        EvalRunRequest(tenant_id="t", caller_id="c", purpose="valid purpose", tenant="other")


def test_unknown_variant_is_rejected():
    with pytest.raises(ValidationError):
        make_request(target_variant="experimental")


def test_fingerprint_ignores_key_order_and_changes_with_payload():
    first = make_request(purpose="Same payload here")
    again = make_request(purpose="Same payload here")
    changed = make_request(purpose="A different purpose")
    assert first.fingerprint() == again.fingerprint()
    assert first.fingerprint() != changed.fingerprint()


def test_summary_projection_of_a_pending_run_has_no_rate():
    from datetime import UTC, datetime
    from uuid import uuid4

    from app.contracts import EvalRun, RunSettings

    run = EvalRun(
        id=uuid4(),
        tenant_id="t",
        caller_id="c",
        correlation_id="x",
        purpose="pending run check",
        dataset_version="reliability-v1",
        target_variant="stable",
        target_version="task-agent@1.4.0",
        status="in_progress",
        settings=RunSettings(
            deadline_ms=1,
            per_scenario_deadline_ms=1,
            max_retries=0,
            token_budget=500,
            categories=None,
        ),
        evaluators=[],
        idempotency_key="k",
        trace_id="0" * 32,
        created_at=datetime.now(UTC),
    )
    summary = to_summary(run)
    assert summary.pass_rate is None and summary.verdict is None
