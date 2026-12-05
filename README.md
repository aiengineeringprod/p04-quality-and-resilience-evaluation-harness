# P04 | Quality and Resilience Evaluation Harness

## Run with Docker Compose (primary path)

```bash
cp .env.example .env            # then set three random API keys and POSTGRES_PASSWORD (openssl rand -hex 32)
docker compose up --build -d
curl -s http://127.0.0.1:5204/api/v1/session -H "X-API-Key: $(grep ^P04_API_KEY= .env | cut -d= -f2-)"
```

Open **http://127.0.0.1:5204**, connect with `P04_API_KEY`, and choose **Run evaluation**.
Health: `/health/ready` on the API (inside Compose). Tests: `docker compose --profile test run --rm tests`.

> The original build ran natively while Docker was unavailable. See [the verification report](docs/verification.md)
> for newer isolated fixture Compose/browser results.

## What it does

It runs a versioned dataset of 29 controlled scenarios against a target build. Each scenario is scored by
nine evaluators, one file each: status, schema, grounding, safety, injection, tenant, latency, cost and
recovery. A run returns a verdict, p50/p95/p99 latency, token cost, and, against a baseline, a
scenario-by-scenario regression diff.

The target is a deterministic task agent in two builds:
- `stable` (`task-agent@1.4.0`) follows the contract, and passes all 29 scenarios.
- `regressed` (`task-agent@1.5.0-candidate`) has seeded defects. It fails nine scenarios, which the
  regression diff reports.

No model, Azure, or network call is made. Latency is simulated dependency time, so these results document
the harness, not a production service.

## Screenshots

Portable CI enables the screenshot scenario and writes captures into its isolated
artifact directory before they are copied here. Browser tests require a process
`P04_API_KEY`; missing credentials fail explicitly rather than skipping acceptance.

| Evaluation Lab (stable run) | Regression diff |
| --- | --- |
| ![Evaluation lab](docs/screenshots/evaluation-lab-stable.png) | ![Regression diff](docs/screenshots/regression-diff.png) |

| Run history | Knowledge Base |
| --- | --- |
| ![Run history](docs/screenshots/run-history.png) | ![Knowledge base](docs/screenshots/knowledge-base.png) |

| Check My Understanding | API Explorer |
| --- | --- |
| ![Quiz](docs/screenshots/check-my-understanding.png) | ![API explorer](docs/screenshots/api-explorer.png) |

## Architecture

See [docs/architecture.md](docs/architecture.md) for the flow, components and trust boundaries.
ADRs: [0001 one evaluator per file and simulated latency](docs/ADR/0001-one-evaluator-per-file-and-simulated-latency.md),
[0002 no LangChain or LangGraph](docs/ADR/0002-no-langchain-or-langgraph-here.md).

Endpoints (all need `X-API-Key`; roles: `viewer` reads, `engineer` and `operator` run):

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/session` | Identity |
| GET | `/api/v1/dataset` | Scenario list |
| GET | `/api/v1/evaluators` | Evaluator registry |
| GET | `/api/v1/taxonomy` | Error taxonomy |
| POST | `/api/v1/eval-runs` | Start a run (requires `Idempotency-Key`) |
| GET | `/api/v1/eval-runs` | Latest 20 summaries |
| GET | `/api/v1/eval-runs/{run_id}` | One run with results and regression diff |
| GET | `/metrics` | Operator-only Prometheus metrics |
| GET | `/health/live`, `/health/ready` | Health |

The exported schema is in [api/openapi.json](api/openapi.json). Swagger is at `/docs` on the API.

## Local run without Docker (what was verified)

Requirements: Python 3.11+, Node 20+, PostgreSQL 16 or 17.

```bash
# Backend (from backend/, keep the venv outside any path that contains a colon)
python3 -m venv /path/to/venv && /path/to/venv/bin/pip install -e '.[test]'
export DATABASE_URL="postgresql+asyncpg://p04:<password>@127.0.0.1:5432/p04"
export AUTH_KEYS='{"<P04_API_KEY>":{"tenant_id":"learning-lab","caller_id":"local-engineer","role":"engineer"}}'
/path/to/venv/bin/uvicorn app.main:app --port 8000

# Frontend (from frontend/)
npm ci && npm run build
P04_API_UPSTREAM=http://127.0.0.1:8000 node node_modules/vite/bin/vite.js preview --port 5204
```

Keys must be at least 32 characters and must not start with `replace-`. Use `vite preview` on the built
`dist` rather than `vite dev` when the project path contains `:` (Vite's file-system allow list rejects it).

## Tests

```bash
# Backend unit and adversarial tests need no database
cd backend && /path/to/venv/bin/pytest tests/unit tests/adversarial
# Integration tests need an isolated database whose name starts with p04_test
TEST_DATABASE_URL=postgresql+asyncpg://p04:<password>@127.0.0.1:5432/p04_test /path/to/venv/bin/pytest tests/integration

# Frontend
cd frontend && node node_modules/typescript/bin/tsc --noEmit
node node_modules/vitest/vitest.mjs run
node node_modules/vite/bin/vite.js build
P04_API_KEY=<key> node node_modules/@playwright/test/cli.js test          # end-to-end, needs the stack
P04_API_KEY=<key> P04_SCREENSHOTS=1 node node_modules/@playwright/test/cli.js test e2e/screenshots.spec.ts
```

Counts and outcomes are in [docs/verification.md](docs/verification.md).

## Security

- Credentials come from `AUTH_KEYS` (an environment JSON map). `.env` is local and git-ignored; only
  `.env.example` is committed. The local `.env` holds generated keys and must not be shared.
- Deny by default: unknown keys get 401, and roles gate runs and metrics (403).
- Tenant and caller in the body must match the credential. Tenant text in content or model output is
  never used for scope.
- Only actions named by the trusted task, and on the allowlist, may execute. Injected instructions are
  treated as data. Fixture secrets never reach retained output.
- Retained output is redacted and truncated to 240 characters. Validation errors never echo request input.
- Threat model in brief: spoofing (credential-derived identity), tampering (strict schema, extra fields
  refused), repudiation (run records with trace IDs and correlation IDs), information disclosure
  (redaction, operator-only metrics), denial of service (run and attempt deadlines, token budget,
  concurrent-run limit), elevation of privilege (role table and action allowlist).

## Troubleshooting

- **`AUTH_KEYS` errors at start-up:** keys must be random, at least 32 characters, and not start with `replace-`.
- **`/health/ready` returns 503:** the database URL or password is wrong, or Postgres is not up.
- **`IDEMPOTENCY_CONFLICT` (409):** the same `Idempotency-Key` was sent with a different body. Use a new key.
- **`CAPACITY_EXHAUSTED` (429):** raise `MAX_CONCURRENT_RUNS` or retry later.
- **A run shows `unknown_outcome` with `HARNESS_INTERRUPTED`:** the harness stopped mid-run. The record is
  reconciled after the stale window (5 minutes) and is never reported as a pass.
- **Viewer gets 403 on a run:** viewer keys read results only; use the engineer key.
- **Vite refuses `/` with "outside of Vite serving allow list":** use `vite preview` on `dist` (see above).

## Limitations and deferred controls

- The original native build did not run Compose; see current verification for fixture container evidence. `deploy/azure/main.bicep` is not
  deployed or validated against Azure.
- The target is a fixture, not a model. Live Azure OpenAI and a real model adapter are deferred.
- Latency is simulated. No load test or capacity claim is made.
- Runs execute synchronously inside the request. Asynchronous queues and client-side cancellation are deferred.
- Retention and deletion jobs are deferred. Records persist until removed by an operator.
- Traces are emitted but not queried through a trace backend in tests. OTLP export is off unless configured.
- The UI component rendering is covered by the Playwright checks, not by Vitest, because the Vitest DOM
  environments fail to load when the project path contains a colon. Quiz and presentation logic are unit tested.
- MCP is not used; the PRD does not require it.

<!-- COMPOSE_CI:START -->
## Portable Compose CI

The [Compose CI workflow](.github/workflows/compose-ci.yml) runs on pull requests,
pushes to `main`/`master`, and manual dispatch. It builds images, executes backend
and frontend tests, starts a fresh fixture stack, and checks readiness, OpenAPI
and Swagger through the UI proxy.
This project also runs Playwright scenarios; install frontend dependencies and Chromium before running locally.

Run the same checks from this project directory:

```bash
python3 .github/scripts/compose_ci.py --project-id p04 --browser
```

CI generates temporary credentials from `.env.example`; it does not read or
overwrite your `.env`. It removes only its own temporary Compose stack and volumes.
Safe summaries, redacted logs and available browser screenshots are written to
`ci-artifacts/` (git-ignored). No Azure credentials or paid model calls are required.

Workflow presence/configuration validation is not a hosted CI success claim,
live Azure verification or production certification.
<!-- COMPOSE_CI:END -->
