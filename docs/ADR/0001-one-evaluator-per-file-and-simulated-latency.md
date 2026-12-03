# ADR 0001: One evaluator per file, simulated latency, deterministic target

**Status:** accepted

## Context
The harness must show which property failed and must be repeatable. A combined score hides the cause,
and wall-clock latency from a live model would make results depend on the environment.

## Decision
- Each evaluator is one module with `NAME`, `DESCRIPTION` and `check(ctx)`. A registry lists them.
- Dependency latency is simulated: each fault declares its latency and the attempt deadline is compared
  arithmetically. Nothing sleeps. `harness_ms` records measured wall time separately.
- The system under test is a deterministic stand-in with two builds (`stable`, `regressed`). The
  regressed build has seeded defects so the regression diff has real failures to report.

## Consequences
- Runs are reproducible byte for byte on the stable build. The tests rely on that.
- Latency percentiles document the harness and the scenario set. They are not a service benchmark.
  The docs say so, and the UI labels latency as simulated.
- A real model adapter would replace `app/target/agent.py` behind the same `execute` contract. That
  swap is deferred and not verified.
