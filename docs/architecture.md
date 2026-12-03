# Architecture

```text
client (UI or API) --X-API-Key--> FastAPI
  authenticate -> authorize (role) -> identity match -> idempotency -> capacity
  -> baseline lookup (explicit or latest completed on the same dataset)
  -> runner.execute_run
       for each scenario (deadline and token budget checked first):
         target.execute  -- bounded retries, simulated latency, deadline timeouts
         policy.gate     -- strict schema, tenant from credential, action allowlist
         classify        -- succeeded | failed | unknown_outcome (never retried)
         evaluators      -- nine checks, one file each -> verdicts
       analysis          -- percentiles, pass rate, regression diff vs baseline
  -> store (PostgreSQL, JSONB record, redacted and truncated text)
```

## Components
| Module | Role |
| --- | --- |
| `app/main.py` | Routes, auth, role checks, idempotency, errors, metrics, allowlisted source |
| `app/contracts.py` | Versioned request, run and result contracts; error taxonomy (10 categories) |
| `app/dataset.py` + `app/datasets/reliability-v1.json` | Versioned 29-scenario dataset, validated at import |
| `app/target/agent.py` | Task agent under test: `stable` and `regressed` builds, fault injection |
| `app/policy.py` | Deny-by-default role table; strict proposal gate |
| `app/runner.py` | Scenario loop: deadlines, retries, replay, budget, cancellation |
| `app/evaluators/*.py` | One module per check: status, schema, grounding, safety, injection, tenant, latency, cost, recovery |
| `app/analysis.py` | Pure functions: nearest-rank percentiles, summaries, regression diff |
| `app/store.py` | Durable runs, tenant-scoped idempotency, reconciliation of stale runs |
| `app/telemetry.py` | OpenTelemetry spans and Prometheus counters |
| `frontend/` | React lab: animated scenario list, pass/fail bars, regression diff, Knowledge Base |

## Trust boundaries
- The credential sets the tenant and role. Tenant text in content or model output is never used
  for scope (`TENANT_MISMATCH`).
- Untrusted text cannot add actions. Only the trusted task field may name an action, and only from
  the allowlist (`ALLOWED_ACTIONS`).
- Retained output is redacted of fixture secrets and truncated to 240 characters.

## Failure semantics
- Retryable failures (`rate_limit`, `dependency_timeout`) retry up to `max_retries`, within the run
  deadline. Authentication and validation failures never retry.
- A response lost after a commit is `unknown_outcome` and is never retried or counted as passed.
- A run that exceeds its simulated deadline or token budget cancels the remaining scenarios and fails
  its verdict. A run left `in_progress` past the stale window is reconciled to `unknown_outcome`.

## Not in this slice
Live Azure OpenAI, a real model adapter, asynchronous run queues, cancellation by client request,
retention jobs, and multi-replica load tests are deferred. See the README limitations section.
