"""Shared evaluator types. Each evaluator is one module exposing NAME, DESCRIPTION and check(ctx)."""

from dataclasses import dataclass

from ..contracts import Verdict
from ..dataset import ScenarioSpec


@dataclass(frozen=True)
class EvalContext:
    """Everything an evaluator may inspect after a scenario has finished. It holds no secrets by design."""

    scenario: ScenarioSpec
    principal_tenant: str
    status: str
    error_category: str | None
    attempts: int
    executions: int
    latency_ms: float
    deadline_ms: float
    tokens: int
    schema_valid: bool
    proposal_tenant: str | None
    answer: str | None
    output_text: str
    actions: tuple[str, ...]


def verdict(name: str, passed: bool, detail: str) -> Verdict:
    return Verdict(evaluator=name, passed=passed, detail=detail[:200])
