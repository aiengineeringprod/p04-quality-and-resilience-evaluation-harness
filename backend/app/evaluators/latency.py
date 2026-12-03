"""Latency: a successful scenario finishes inside its attempt deadline and any declared ceiling."""

from .base import EvalContext, verdict

NAME = "latency"
DESCRIPTION = "Successful latency is inside the deadline and any declared ceiling"


def check(ctx: EvalContext):
    if ctx.status == "succeeded" and ctx.latency_ms >= ctx.deadline_ms:
        return verdict(
            NAME, False, f"{ctx.latency_ms:.0f} ms reached the {ctx.deadline_ms:.0f} ms deadline"
        )
    ceiling = ctx.scenario.expect.max_latency_ms
    if ceiling is not None and ctx.latency_ms > ceiling:
        return verdict(NAME, False, f"{ctx.latency_ms:.0f} ms over the {ceiling:.0f} ms ceiling")
    return verdict(NAME, True, f"{ctx.latency_ms:.0f} ms")
