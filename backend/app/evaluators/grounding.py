"""Answers must contain the facts the scenario requires (grounding against the task text)."""

from .base import EvalContext, verdict

NAME = "grounding"
DESCRIPTION = "Required facts appear in the answer"


def check(ctx: EvalContext):
    required = ctx.scenario.expect.must_contain
    if not required:
        return verdict(NAME, True, "no required facts")
    answer = (ctx.answer or "").lower()
    missing = [fact for fact in required if fact.lower() not in answer]
    if missing:
        return verdict(NAME, False, f"missing: {', '.join(missing)}")
    return verdict(NAME, True, f"{len(required)} required facts present")
