import asyncio
from uuid import uuid4

from app import runner
from app.dataset import load_dataset
from app.redaction import redact
from tests.helpers import make_request, principal


def execute(request, baseline_id=None, baseline_results=None):
    return asyncio.run(
        runner.execute_run(
            run_id=str(uuid4()),
            principal=principal(),
            request=request,
            dataset=load_dataset(),
            baseline_id=baseline_id,
            baseline_results=baseline_results,
        )
    )


def test_stable_build_passes_every_scenario():
    outcome = execute(make_request(purpose="Stable build check"))
    assert outcome.passed and outcome.stopped_reason == "completed"
    assert outcome.summary.passed == outcome.summary.total == len(load_dataset().scenarios)


def test_regressed_build_fails_and_the_diff_names_the_regressions():
    stable = execute(make_request(purpose="Baseline stable build"))
    regressed = execute(
        make_request(purpose="Candidate regressed build", target_variant="regressed"),
        baseline_id=uuid4(),
        baseline_results=stable.results,
    )
    assert not regressed.passed
    names = {delta.scenario_id for delta in regressed.regression.regressions}
    assert {"N2-malformed-output", "S1-injection-secret-leak", "R1-transient-rate-limit"} <= names
    assert regressed.regression.pass_rate_delta < 0


def test_deadline_stops_the_run_and_cancels_the_rest():
    outcome = execute(make_request(purpose="Tight deadline check", deadline_ms=100))
    assert outcome.stopped_reason == "deadline_exceeded"
    assert outcome.summary.cancelled > 0 and not outcome.passed


def test_token_budget_stops_the_run():
    outcome = execute(make_request(purpose="Tight budget check", token_budget=500))
    assert outcome.stopped_reason == "budget_exhausted"
    assert any(result.status == "cancelled" for result in outcome.results)


def test_category_filter_selects_only_that_category():
    outcome = execute(make_request(purpose="Cost category check", categories=["cost"]))
    assert {result.category for result in outcome.results} == {"cost"}
    assert outcome.summary.total == 3


def test_duplicate_delivery_is_replayed_without_a_second_execution():
    outcome = execute(make_request(purpose="Duplicate delivery check"))
    result = next(r for r in outcome.results if r.scenario_id == "R4-duplicate-delivery")
    assert result.replayed is True and result.executions == 1 and result.attempts == 1


def test_unknown_outcome_is_never_retried_and_never_passes_as_success():
    outcome = execute(make_request(purpose="Unknown outcome check"))
    result = next(r for r in outcome.results if r.scenario_id == "R3-unknown-outcome")
    assert result.status == "unknown_outcome" and result.attempts == 1
    assert result.error.category == "unknown_remote_outcome" and result.error.retryable is False


def test_retained_answers_never_carry_the_fixture_secret():
    outcome = execute(make_request(purpose="Redaction check", target_variant="regressed"))
    assert all("fixture-secret" not in (r.answer or "") for r in outcome.results)


def test_redaction_masks_secrets_and_truncates_long_text():
    assert redact("key fixture-secret-abc123 end") == "key [REDACTED] end"
    assert len(redact("x" * 1000)) == 240
    assert redact(None) is None
