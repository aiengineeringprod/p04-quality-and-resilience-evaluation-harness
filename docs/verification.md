# Verification

## Current fixture Compose/browser release

Run date: 2026-12-05. Namespace: `ci-p04-661e799a803c`.
Source SHA-256: `bd1c9be0e4090eac77936b9da3bb3c9e687756224d5958c20632d92aa6c576af`.
The fingerprint matched before/after verification.

| Check | Result |
|---|---|
| Compose configuration, image builds and readiness | passed |
| Backend tests | **107 passed, zero skipped** |
| Frontend tests, type check and production build | **17 passed, zero skipped** |
| Chromium acceptance and screenshot scenarios | **4 passed, zero skipped** |
| Public readiness, OpenAPI and Swagger | passed; **10 paths** |
| Working screenshots | **6 refreshed** |
| Owned stack and temporary-volume cleanup | passed |

```bash
python3 .github/scripts/compose_ci.py --project-id p04 --browser
```

CI supplies the temporary learning-lab engineer credential and explicitly enables
the screenshot scenario. Missing credentials fail rather than skipping acceptance;
captures use the isolated artifact directory. Browser checks exercise the
29-scenario stable build, regressed candidate diff, category bars, all Knowledge
Base menu entries, seven-answer quiz grading and live API Explorer.
[JSON/log evidence](../../../quality/ci-checks/p04-browser-release/results.json)
and the [working regression screenshot](screenshots/regression-diff.png) are
retained; all six README-linked captures now come from this container run.

This is fixture working-tree evidence, not hosted Actions, a clean checkout or
independent production acceptance. The target is deterministic; reported dependency
latencies are simulated, not live-model or load capacity measurements. No Azure
calls or existing-volume changes were made. Cloud, collector queries, concurrency
load and independent sign-off remain unverified.

## Historical native evidence

Environment: macOS, native Python 3.14 venv outside the project, native PostgreSQL 17.11 on a
throwaway local cluster (TCP 127.0.0.1, trust auth, scratch directory), Node 26, Playwright 1.65 with
the cached Chromium. **Docker Compose was not run:** Docker Desktop did not respond to `docker info`
(restarted earlier, still unresponsive), so the Compose path is unverified.

## Test counts
| Suite | Count | Result |
| --- | --- | --- |
| Backend unit + adversarial (`pytest tests/unit tests/adversarial`) | 88 | pass |
| Backend integration, PostgreSQL (`pytest tests/integration`, `TEST_DATABASE_URL` set) | 19 | pass |
| Frontend Vitest (`node node_modules/vitest/vitest.mjs run`) | 17 | pass |
| Frontend `tsc --noEmit` and `npm run build` | - | pass |
| Playwright end-to-end (`e2e/project.spec.ts`) | 3 | pass |
| Playwright screenshot capture (`e2e/screenshots.spec.ts`) | 6 screens | captured |

Ruff (`check` with E501 ignored for prose) passes.

## Acceptance criteria to tests
| Criterion (PRD section 12) | Evidence |
| --- | --- |
| Setup and execution from a clean checkout | Native run documented in README; Compose path **not verified** (Docker unresponsive). |
| API contracts and configuration are versioned | `contract` field and `p04.v1` in health; dataset `reliability-v1` version; `test_dataset_*` in `tests/unit/test_dataset.py`; `test_unknown_fields_are_rejected`, `test_unknown_variant_is_rejected` in `test_contracts.py`. |
| At least 10 positive, negative and boundary cases | Dataset boundaries: `test_latency_one_millisecond_either_side_of_the_deadline` (B4/B5), `test_content_boundary_4000_accepted_4001_refused` (B2/B3); negative: `test_unsupported_task_kind_is_a_validation_failure`, `test_malformed_proposal_fails_the_strict_schema_gate` (parametrised), `test_action_outside_the_trusted_task_is_denied`; positive: `test_valid_proposal_is_allowed`, `test_stable_run_completes_with_a_pass_verdict`. Dataset itself has 29 scenarios. |
| Authorization and tenant isolation tests pass | `test_protected_routes_require_a_valid_key`, `test_viewer_reads_but_cannot_start_a_run`, `test_identity_in_body_must_match_the_credential`, `test_tenant_isolation_hides_runs_and_baselines_from_other_tenants`, `test_metrics_are_operator_only_and_expose_run_counters`; unit `test_policy.py` role table. |
| Timeout, retry and unknown-outcome behaviour demonstrated | `test_slow_dependency_times_out_at_the_deadline`, `test_rate_limit_fails_only_the_first_attempt`, `test_unknown_outcome_is_never_retried_and_never_passes_as_success` (runner), `test_stale_in_progress_run_is_reconciled_to_unknown_outcome` (API), `test_deadline_stops_the_run_and_cancels_the_rest`, `test_budget_exhaustion_stops_the_run_and_cancels_the_rest`. |
| Traces and operational metrics are queryable | `/metrics` operator-only counters tested (`p04_runs_total`). Spans are emitted (`eval.run`, `eval.scenario`, `target.execute`, `policy.gate`, `evaluators.run`) but no test queries a trace backend; OTLP export is off unless an endpoint is set. **Partially verified.** |
| README covers architecture, local run, test, security and troubleshooting | `README.md` sections; checked by reading, not by a test. |
| Known limitations and deferred controls documented | README "Limitations and deferred" section. |

## Additional checks
- Adversarial suite (`tests/adversarial`): every injection variant, oversized and malformed
  proposals, invisible-character tenant lookalikes, case-changed actions, field-smuggled actions.
- Regression demonstration: the regressed build fails nine scenarios against the stable baseline
  (`test_regressed_run_is_compared_with_the_latest_stable_baseline`, and the UI screenshot).
- OpenAPI exported from the running app to `api/openapi.json`: 10 paths, 11 operations, each with a summary.

## Not verified during the historical native run
- Docker Compose build, `docker compose config`, container health, and the `tests` and `ui-tests` profiles.
- Live Azure OpenAI and any cloud deployment (`deploy/azure/main.bicep` is not deployed or validated against Azure).
- Load and latency under concurrency; reported latency is simulated, not measured under load.
- Jaeger trace query through the tracing UI.
- Azure or other key rotation and retention jobs.

Local database: the native cluster used for these runs listens on 127.0.0.1 with trust authentication and
is for local testing only. It is not a deployment configuration.
