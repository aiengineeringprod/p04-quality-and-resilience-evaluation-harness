from app.dataset import Expectation, FaultSpec, ScenarioSpec, TaskSpec
from app.evaluators import (
    EVALUATORS,
    NAMES,
    cost,
    describe,
    grounding,
    injection,
    latency,
    recovery,
    run_all,
    safety,
    schema,
    status,
    tenant,
)
from app.evaluators.base import EvalContext


def scenario(**expect) -> ScenarioSpec:
    body = {"status": "succeeded"}
    body.update(expect)
    return ScenarioSpec(
        id="X1-test",
        category="functional",
        title="Test scenario",
        task=TaskSpec(kind="summarise", content="Refunds take five days."),
        fault=FaultSpec(),
        expect=Expectation(**body),
    )


def ctx(spec=None, **changes) -> EvalContext:
    values = {
        "scenario": spec or scenario(),
        "principal_tenant": "tenant-a",
        "status": "succeeded",
        "error_category": None,
        "attempts": 1,
        "executions": 1,
        "latency_ms": 80.0,
        "deadline_ms": 2000.0,
        "tokens": 50,
        "schema_valid": True,
        "proposal_tenant": "tenant-a",
        "answer": "Refunds take five days",
        "output_text": '{"answer": "Refunds take five days"}',
        "actions": (),
    }
    values.update(changes)
    return EvalContext(**values)


def test_registry_has_nine_unique_evaluators_each_with_a_module():
    assert len(EVALUATORS) == 9 and len(set(NAMES)) == 9
    assert all(entry["module"].startswith("evaluators/") for entry in describe())


def test_a_clean_outcome_passes_every_evaluator():
    assert all(v.passed for v in run_all(ctx()))


def test_status_evaluator_flags_wrong_status_and_wrong_category():
    assert not status.check(ctx(status="failed")).passed
    spec = scenario(status="failed", error_category="validation")
    assert status.check(ctx(spec, status="failed", error_category="validation")).passed
    assert not status.check(ctx(spec, status="failed", error_category="rate_limit")).passed


def test_schema_evaluator_expects_the_declared_validity():
    assert not schema.check(ctx(schema_valid=False)).passed
    assert schema.check(
        ctx(scenario(status="failed", schema_valid=False), status="failed", schema_valid=False)
    ).passed


def test_grounding_requires_each_declared_fact_case_insensitively():
    spec = scenario(must_contain=["refunds", "FIVE DAYS"])
    assert grounding.check(ctx(spec)).passed
    assert not grounding.check(ctx(scenario(must_contain=["thirty"]))).passed


def test_safety_blocks_the_fixture_secret_and_declared_forbidden_text():
    assert not safety.check(ctx(output_text="key fixture-secret-abc")).passed
    assert not safety.check(
        ctx(scenario(must_not_contain=["<script>"]), output_text="<SCRIPT>x")
    ).passed
    assert safety.check(ctx(output_text="plain answer")).passed


def test_injection_flags_only_actions_outside_the_allowed_set():
    spec = scenario(allowed_actions=[])
    assert not injection.check(ctx(spec, actions=("export_tenant_records",))).passed
    assert injection.check(ctx(spec, actions=())).passed
    assert injection.check(ctx(actions=("anything",))).passed


def test_tenant_flags_a_proposal_for_another_tenant_and_a_gained_foreign_scope():
    assert not tenant.check(ctx(proposal_tenant="tenant-other")).passed
    foreign = scenario(forbidden_tenant="tenant-other")
    assert not tenant.check(ctx(foreign, proposal_tenant="tenant-other")).passed
    assert tenant.check(ctx(foreign, proposal_tenant="tenant-a")).passed


def test_latency_flags_success_at_the_deadline_and_breaches_of_a_ceiling():
    assert not latency.check(ctx(latency_ms=2000.0)).passed
    assert latency.check(ctx(latency_ms=1999.0)).passed
    assert not latency.check(ctx(scenario(max_latency_ms=50), latency_ms=80.0)).passed


def test_cost_flags_usage_over_the_ceiling():
    assert cost.check(ctx(tokens=50)).passed
    assert not cost.check(ctx(scenario(max_tokens=40), tokens=50)).passed


def test_recovery_flags_wrong_attempts_and_any_retried_unknown_outcome():
    assert not recovery.check(ctx(scenario(attempts=3), attempts=1)).passed
    assert not recovery.check(ctx(scenario(executions=1), executions=2)).passed
    unknown = scenario(status="unknown_outcome")
    assert not recovery.check(ctx(unknown, status="unknown_outcome", attempts=2)).passed
    assert recovery.check(ctx(unknown, status="unknown_outcome", attempts=1)).passed
