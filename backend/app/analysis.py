"""Pure functions over scenario results: percentiles, pass-rate summaries and the regression diff."""

import math
from collections.abc import Iterable
from uuid import UUID

from .contracts import CategoryTally, RegressionDiff, ScenarioDelta, ScenarioResult, Summary


def percentile(values: Iterable[float], pct: float) -> float:
    """Nearest-rank percentile. Empty input is 0.0 so an empty run still serialises."""
    ordered = sorted(values)
    if not ordered:
        return 0.0
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return round(ordered[rank - 1], 2)


def pass_rate(results: list[ScenarioResult]) -> float:
    if not results:
        return 0.0
    return round(sum(1 for result in results if result.passed) / len(results), 4)


def summarise(results: list[ScenarioResult]) -> Summary:
    executed = [result for result in results if result.status != "cancelled"]
    by_category: dict[str, CategoryTally] = {}
    by_evaluator: dict[str, CategoryTally] = {}
    for result in results:
        tally = by_category.setdefault(result.category, CategoryTally(total=0, passed=0))
        tally.total += 1
        tally.passed += int(result.passed)
        for verdict in result.verdicts:
            entry = by_evaluator.setdefault(verdict.evaluator, CategoryTally(total=0, passed=0))
            entry.total += 1
            entry.passed += int(verdict.passed)
    latencies = [result.latency_ms for result in executed]
    return Summary(
        total=len(results),
        passed=sum(1 for result in results if result.passed),
        failed=sum(1 for result in executed if not result.passed),
        cancelled=sum(1 for result in results if result.status == "cancelled"),
        pass_rate=pass_rate(results),
        latency_p50_ms=percentile(latencies, 50),
        latency_p95_ms=percentile(latencies, 95),
        latency_p99_ms=percentile(latencies, 99),
        harness_p95_ms=percentile([result.harness_ms for result in executed], 95),
        total_tokens=sum(result.tokens for result in results),
        retries=sum(max(0, result.attempts - 1) for result in results),
        unknown_outcomes=sum(1 for result in results if result.status == "unknown_outcome"),
        by_category=by_category,
        by_evaluator=by_evaluator,
    )


def _label(result: ScenarioResult | None) -> str:
    if result is None:
        return "absent"
    return "passed" if result.passed else "failed"


def diff(
    baseline_id: UUID, before: list[ScenarioResult], after: list[ScenarioResult]
) -> RegressionDiff:
    """Compare two runs scenario by scenario. A regression is a scenario that passed before and does not now."""
    before_by_id = {result.scenario_id: result for result in before}
    after_by_id = {result.scenario_id: result for result in after}
    regressions: list[ScenarioDelta] = []
    fixes: list[ScenarioDelta] = []
    still_failing: list[str] = []
    for scenario_id, current in after_by_id.items():
        previous = before_by_id.get(scenario_id)
        if previous is None:
            continue
        delta = ScenarioDelta(
            scenario_id=scenario_id,
            title=current.title,
            before=_label(previous),
            after=_label(current),
            failed_evaluators=[v.evaluator for v in current.verdicts if not v.passed],
        )
        if previous.passed and not current.passed:
            regressions.append(delta)
        elif not previous.passed and current.passed:
            fixes.append(delta)
        elif not current.passed:
            still_failing.append(scenario_id)
    before_rate = pass_rate(before)
    after_rate = pass_rate(after)
    return RegressionDiff(
        baseline_run_id=baseline_id,
        pass_rate_before=before_rate,
        pass_rate_after=after_rate,
        pass_rate_delta=round(after_rate - before_rate, 4),
        regressions=regressions,
        fixes=fixes,
        still_failing=still_failing,
        added=sorted(set(after_by_id) - set(before_by_id)),
        removed=sorted(set(before_by_id) - set(after_by_id)),
    )
