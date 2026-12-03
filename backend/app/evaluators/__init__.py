"""Evaluator registry. One module per evaluator; each exposes NAME, DESCRIPTION and check(ctx)."""

from types import ModuleType

from . import cost, grounding, injection, latency, recovery, safety, schema, status, tenant
from .base import EvalContext

EVALUATORS: tuple[ModuleType, ...] = (
    status,
    schema,
    grounding,
    safety,
    injection,
    tenant,
    latency,
    cost,
    recovery,
)
NAMES = tuple(module.NAME for module in EVALUATORS)


def run_all(ctx: EvalContext):
    return [module.check(ctx) for module in EVALUATORS]


def describe() -> list[dict[str, str]]:
    return [
        {
            "name": module.NAME,
            "checks": module.DESCRIPTION,
            "module": f"evaluators/{module.__name__.rsplit('.', 1)[-1]}.py",
        }
        for module in EVALUATORS
    ]


__all__ = ["EVALUATORS", "NAMES", "EvalContext", "describe", "run_all"]
