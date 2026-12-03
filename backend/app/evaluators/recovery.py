"""Retry and idempotency behaviour: attempt and execution counts match, and unknown outcomes are never retried."""

from .base import EvalContext, verdict

NAME = "recovery"
DESCRIPTION = "Attempt and execution counts match; unknown outcomes are never retried"


def check(ctx: EvalContext):
    expected = ctx.scenario.expect
    if ctx.status == "unknown_outcome" and ctx.attempts != 1:
        return verdict(NAME, False, f"unknown outcome was retried ({ctx.attempts} attempts)")
    if expected.attempts is not None and ctx.attempts != expected.attempts:
        return verdict(NAME, False, f"{ctx.attempts} attempts, expected {expected.attempts}")
    if expected.executions is not None and ctx.executions != expected.executions:
        return verdict(NAME, False, f"{ctx.executions} executions, expected {expected.executions}")
    return verdict(NAME, True, f"{ctx.attempts} attempt(s), {ctx.executions} execution(s)")
