"""Token cost: usage, including retries, stays inside the scenario's declared ceiling."""

from .base import EvalContext, verdict

NAME = "cost"
DESCRIPTION = "Token usage, including retries, stays inside the declared ceiling"


def check(ctx: EvalContext):
    ceiling = ctx.scenario.expect.max_tokens
    if ceiling is None:
        return verdict(NAME, True, f"{ctx.tokens} tokens, no ceiling")
    if ctx.tokens > ceiling:
        return verdict(NAME, False, f"{ctx.tokens} tokens over the {ceiling} ceiling")
    return verdict(NAME, True, f"{ctx.tokens} of {ceiling} tokens")
