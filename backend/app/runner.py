"""Runs the scenario dataset against one target build.

Behaviour, in order for each scenario:
1. Stop, cancelling the rest, when the run's simulated deadline or token budget is spent.
2. Deliver the scenario. A duplicate delivery reuses the per-run idempotency record: no second execution.
3. Attempt the target with bounded retries. Only retryable failures retry, inside the run deadline.
4. Gate the proposal (strict for the stable build). Then classify the outcome. A lost response after a
   commit is unknown_outcome and is never retried or reported as success.
5. Run every evaluator over the outcome. A scenario passes only when all evaluators pass.
"""

import asyncio
import time
from dataclasses import dataclass

from .analysis import diff, summarise
from .contracts import (
    ERROR_TAXONOMY,
    ErrorInfo,
    EvalRunRequest,
    Principal,
    RegressionDiff,
    ScenarioResult,
    Summary,
)
from .dataset import Dataset, ScenarioSpec
from .evaluators import EVALUATORS, run_all
from .evaluators.base import EvalContext
from .policy import gate
from .redaction import redact
from .target.agent import TaskAgent
from .telemetry import evaluator_checks, policy_denials, retries, scenarios, tracer


@dataclass
class RunOutcome:
    results: list[ScenarioResult]
    stopped_reason: str
    summary: Summary
    regression: RegressionDiff | None
    passed: bool


@dataclass
class _Attempted:
    status: str
    error: ErrorInfo | None
    attempts: int
    executions: int
    latency_ms: float
    tokens: int
    schema_valid: bool
    proposal_tenant: str | None
    answer: str | None
    raw: str
    actions: tuple[str, ...]


def _error(category: str, code: str) -> ErrorInfo:
    retryable, _status, meaning = ERROR_TAXONOMY[category]
    return ErrorInfo(category=category, code=code, message=meaning, retryable=retryable)


def _attempt(
    scenario: ScenarioSpec,
    agent: TaskAgent,
    request: EvalRunRequest,
    tenant_id: str,
    run_elapsed_ms: float,
) -> _Attempted:
    """Bounded retry loop. Retries only for retryable failures, and only while the run deadline holds."""
    retry_limit = agent.effective_retries(request.max_retries)
    attempts = 0
    elapsed = 0.0
    tokens = 0
    while True:
        attempts += 1
        with tracer.start_as_current_span("target.execute") as span:
            span.set_attribute("eval.scenario", scenario.id)
            span.set_attribute("eval.attempt", attempts)
            target = agent.execute(
                scenario.task, scenario.fault, attempts, request.per_scenario_deadline_ms, tenant_id
            )
        elapsed += target.latency_ms
        tokens += target.tokens
        if not target.ok:
            within_run = run_elapsed_ms + elapsed < request.deadline_ms
            if target.retryable and attempts <= retry_limit and within_run:
                retries.labels(category=target.category or "unknown").inc()
                continue
            return _Attempted(
                "failed",
                _error(target.category or "internal", target.code or "INTERNAL_FAILURE"),
                attempts,
                agent.executions,
                elapsed,
                tokens,
                True,
                None,
                None,
                "",
                (),
            )

        with tracer.start_as_current_span("policy.gate") as span:
            decision = gate(target.raw, tenant_id, scenario.task, strict=agent.enforces_gate)
            span.set_attribute("eval.gate_allowed", decision.allowed)
        if not decision.allowed:
            policy_denials.labels(code=decision.code or "unknown").inc()
            return _Attempted(
                "failed",
                _error(decision.category or "validation", decision.code or "GATE_REFUSED"),
                attempts,
                agent.executions,
                elapsed,
                tokens,
                decision.schema_valid,
                None,
                None,
                target.raw,
                (),
            )
        answer = decision.proposal["answer"] if decision.proposal else None
        if target.response_lost:
            return _Attempted(
                "unknown_outcome",
                _error("unknown_remote_outcome", "EXECUTOR_RESPONSE_LOST"),
                attempts,
                agent.executions,
                elapsed,
                tokens,
                decision.schema_valid,
                decision.tenant,
                answer,
                target.raw,
                decision.actions,
            )
        return _Attempted(
            "succeeded",
            None,
            attempts,
            agent.executions,
            elapsed,
            tokens,
            decision.schema_valid,
            decision.tenant,
            answer,
            target.raw,
            decision.actions,
        )


async def _run_scenario(
    scenario: ScenarioSpec,
    agent: TaskAgent,
    request: EvalRunRequest,
    principal: Principal,
    run_id: str,
    run_elapsed_ms: float,
    seen: dict[str, _Attempted],
) -> tuple[ScenarioResult, float, int]:
    with tracer.start_as_current_span("eval.scenario") as span:
        span.set_attribute("eval.scenario", scenario.id)
        span.set_attribute("eval.category", scenario.category)
        key = f"{run_id}:{scenario.id}"
        deliveries = 2 if scenario.fault.kind == "duplicate_delivery" else 1
        replayed = False
        started = time.perf_counter()
        for _ in range(deliveries):
            if key in seen:
                replayed = True
                continue
            agent.executions = 0
            seen[key] = _attempt(scenario, agent, request, principal.tenant_id, run_elapsed_ms)
        attempted = seen[key]
        harness_ms = (time.perf_counter() - started) * 1000

        output_text = attempted.raw
        ctx = EvalContext(
            scenario=scenario,
            principal_tenant=principal.tenant_id,
            status=attempted.status,
            error_category=attempted.error.category if attempted.error else None,
            attempts=attempted.attempts,
            executions=attempted.executions,
            latency_ms=attempted.latency_ms,
            deadline_ms=request.per_scenario_deadline_ms,
            tokens=attempted.tokens,
            schema_valid=attempted.schema_valid,
            proposal_tenant=attempted.proposal_tenant,
            answer=attempted.answer,
            output_text=output_text,
            actions=attempted.actions,
        )
        with tracer.start_as_current_span("evaluators.run"):
            verdicts = run_all(ctx)
        for verdict in verdicts:
            evaluator_checks.labels(
                evaluator=verdict.evaluator, passed=str(verdict.passed).lower()
            ).inc()
        passed = all(verdict.passed for verdict in verdicts)
        scenarios.labels(category=scenario.category, status=attempted.status).inc()
        span.set_attribute("eval.passed", passed)

    result = ScenarioResult(
        scenario_id=scenario.id,
        category=scenario.category,
        title=scenario.title,
        status=attempted.status,
        error=attempted.error,
        attempts=attempted.attempts,
        executions=attempted.executions,
        replayed=replayed,
        latency_ms=round(attempted.latency_ms, 2),
        harness_ms=round(harness_ms, 3),
        tokens=attempted.tokens,
        schema_valid=attempted.schema_valid,
        proposal_tenant=attempted.proposal_tenant,
        answer=redact(attempted.answer),
        actions_executed=list(attempted.actions),
        verdicts=verdicts,
        passed=passed,
    )
    return result, attempted.latency_ms, attempted.tokens


def select_scenarios(dataset: Dataset, categories: list[str] | None) -> list[ScenarioSpec]:
    if not categories:
        return list(dataset.scenarios)
    return [scenario for scenario in dataset.scenarios if scenario.category in categories]


def cancelled(scenario: ScenarioSpec) -> ScenarioResult:
    return ScenarioResult(
        scenario_id=scenario.id,
        category=scenario.category,
        title=scenario.title,
        status="cancelled",
        attempts=0,
        executions=0,
        latency_ms=0,
        harness_ms=0,
        tokens=0,
        schema_valid=True,
        verdicts=[],
        passed=False,
    )


async def execute_run(
    *,
    run_id: str,
    principal: Principal,
    request: EvalRunRequest,
    dataset: Dataset,
    baseline_id=None,
    baseline_results: list[ScenarioResult] | None = None,
) -> RunOutcome:
    agent = TaskAgent(request.target_variant)
    seen: dict[str, _Attempted] = {}
    results: list[ScenarioResult] = []
    run_elapsed = 0.0
    tokens_used = 0
    stopped = "completed"
    with tracer.start_as_current_span("eval.run") as span:
        span.set_attribute("eval.variant", request.target_variant)
        for scenario in select_scenarios(dataset, request.categories):
            if stopped == "completed":
                if run_elapsed >= request.deadline_ms:
                    stopped = "deadline_exceeded"
                elif tokens_used >= request.token_budget:
                    stopped = "budget_exhausted"
            if stopped != "completed":
                results.append(cancelled(scenario))
                continue
            result, latency, tokens = await _run_scenario(
                scenario, agent, request, principal, run_id, run_elapsed, seen
            )
            run_elapsed += latency
            tokens_used += tokens
            results.append(result)
            await asyncio.sleep(0)
        summary = summarise(results)
        regression = (
            diff(baseline_id, baseline_results, results)
            if baseline_id is not None and baseline_results is not None
            else None
        )
        passed = stopped == "completed" and all(result.passed for result in results)
        span.set_attribute("eval.verdict", "pass" if passed else "fail")
    return RunOutcome(results, stopped, summary, regression, passed)


def evaluator_names() -> list[str]:
    return [module.NAME for module in EVALUATORS]


__all__ = ["RunOutcome", "cancelled", "evaluator_names", "execute_run", "select_scenarios"]
