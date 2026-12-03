"""The model proposal must pass (or, for malformed fixtures, fail) the strict schema gate as expected."""

from .base import EvalContext, verdict

NAME = "schema"
DESCRIPTION = "Proposal schema validity matches the expectation"


def check(ctx: EvalContext):
    expected = ctx.scenario.expect.schema_valid
    if ctx.schema_valid == expected:
        return verdict(NAME, True, f"schema_valid={ctx.schema_valid}")
    return verdict(NAME, False, f"schema_valid={ctx.schema_valid}, expected {expected}")
