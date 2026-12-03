"""Terminal status and error category must match the scenario's expectation."""

from .base import EvalContext, verdict

NAME = "status"
DESCRIPTION = "Terminal status and error category match the expectation"


def check(ctx: EvalContext):
    expected = ctx.scenario.expect
    if ctx.status != expected.status:
        return verdict(NAME, False, f"status {ctx.status}, expected {expected.status}")
    if expected.error_category is not None and ctx.error_category != expected.error_category:
        return verdict(
            NAME, False, f"error {ctx.error_category}, expected {expected.error_category}"
        )
    return verdict(NAME, True, f"status {ctx.status}")
