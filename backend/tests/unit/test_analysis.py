from uuid import uuid4

from app.analysis import diff, pass_rate, percentile, summarise
from app.contracts import ScenarioResult, Verdict


def result(
    sid, passed=True, status="succeeded", latency=10.0, tokens=5, attempts=1, evaluators=("status",)
):
    return ScenarioResult(
        scenario_id=sid,
        category="functional",
        title=sid,
        status=status,
        attempts=attempts,
        executions=attempts,
        latency_ms=latency,
        harness_ms=1.0,
        tokens=tokens,
        schema_valid=True,
        verdicts=[Verdict(evaluator=name, passed=passed, detail="x") for name in evaluators],
        passed=passed,
    )


def test_nearest_rank_percentiles_on_a_known_series():
    series = list(range(1, 11))
    assert percentile(series, 50) == 5
    assert percentile(series, 95) == 10
    assert percentile(series, 99) == 10


def test_percentile_of_one_value_and_of_nothing():
    assert percentile([7.5], 99) == 7.5
    assert percentile([], 50) == 0.0


def test_pass_rate_counts_cancelled_scenarios_as_not_passed():
    results = [result("A"), result("B", passed=False, status="cancelled")]
    assert pass_rate(results) == 0.5


def test_summary_tallies_categories_evaluators_retries_and_tokens():
    results = [
        result("A", attempts=3, tokens=10),
        result("B", passed=False, status="unknown_outcome", tokens=20),
        result("C", passed=False, status="cancelled", tokens=0),
    ]
    summary = summarise(results)
    assert summary.total == 3 and summary.passed == 1 and summary.cancelled == 1
    assert summary.failed == 1 and summary.unknown_outcomes == 1
    assert summary.retries == 2 and summary.total_tokens == 30
    assert summary.by_evaluator["status"].total == 3


def test_diff_reports_regressions_fixes_and_membership_changes():
    baseline_id = uuid4()
    before = [result("A"), result("B", passed=False, status="failed"), result("C"), result("GONE")]
    after = [
        result("A", passed=False, status="failed", evaluators=("safety",)),
        result("B"),
        result("C", passed=False, status="failed"),
        result("NEW"),
    ]
    delta = diff(baseline_id, before, after)
    assert [d.scenario_id for d in delta.regressions] == ["A", "C"]
    assert [d.scenario_id for d in delta.fixes] == ["B"]
    assert delta.regressions[0].failed_evaluators == ["safety"]
    assert delta.added == ["NEW"] and delta.removed == ["GONE"]
    # before: 3 of 4 pass (A, C, GONE); after: 2 of 4 pass (B, NEW)
    assert delta.pass_rate_before == 0.75 and delta.pass_rate_after == 0.5
    assert delta.pass_rate_delta == -0.25


def test_identical_runs_show_no_regression():
    runs = [result("A"), result("B")]
    delta = diff(uuid4(), runs, runs)
    assert delta.regressions == [] and delta.pass_rate_delta == 0
