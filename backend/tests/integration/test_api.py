"""API contract, authorization, tenant isolation, idempotency and durability tests.

These need an isolated PostgreSQL database. Set TEST_DATABASE_URL to a database whose name starts
with p04_test. Without it these tests are skipped and reported as not run.
"""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.contracts import EvalRun, Principal, RunSettings
from app.main import create_app

KEY_ENGINEER = "test-eng-" + "a" * 40
KEY_OTHER = "test-oth-" + "b" * 40
KEY_OPERATOR = "test-op-" + "c" * 40
KEY_VIEWER = "test-view-" + "d" * 40

pytestmark = pytest.mark.db


def _database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; database-backed API tests were not run")
    if not url.rsplit("/", 1)[-1].startswith("p04_test"):
        pytest.fail("TEST_DATABASE_URL must point at a database whose name starts with p04_test")
    return url


@pytest.fixture
async def client():
    tenant = f"test-{uuid4().hex[:12]}"
    settings = Settings(
        database_url=_database_url(),
        auth_keys={
            KEY_ENGINEER: Principal(tenant_id=tenant, caller_id="engineer", role="engineer"),
            KEY_OTHER: Principal(tenant_id=f"other-{tenant}", caller_id="other", role="engineer"),
            KEY_OPERATOR: Principal(tenant_id=tenant, caller_id="ops", role="operator"),
            KEY_VIEWER: Principal(tenant_id=tenant, caller_id="viewer", role="viewer"),
        },
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            yield http, app, tenant


def body(tenant, **changes):
    values = {
        "tenant_id": tenant,
        "caller_id": "engineer",
        "purpose": "Contract validation run",
        "correlation_id": "api-test",
    }
    values.update(changes)
    return values


def auth(key=KEY_ENGINEER, idem=None):
    headers = {"X-API-Key": key}
    if idem:
        headers["Idempotency-Key"] = idem
    return headers


async def start(http, payload, key=KEY_ENGINEER, idem_key=None):
    return await http.post(
        "/api/v1/eval-runs", json=payload, headers=auth(key, idem_key or uuid4().hex)
    )


async def test_protected_routes_require_a_valid_key(client):
    http, _, tenant = client
    assert (await http.get("/api/v1/eval-runs")).status_code == 401
    assert (
        await http.get("/api/v1/dataset", headers=auth("wrong-key-" + "x" * 40))
    ).status_code == 401
    response = await http.post(
        "/api/v1/eval-runs", json=body(tenant), headers={"Idempotency-Key": "k1"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


async def test_idempotency_key_is_required(client):
    http, _, tenant = client
    response = await http.post("/api/v1/eval-runs", json=body(tenant), headers=auth())
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


async def test_identity_in_body_must_match_the_credential(client):
    http, _, tenant = client
    response = await start(http, body(tenant, caller_id="someone-else"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "IDENTITY_MISMATCH"


async def test_viewer_reads_but_cannot_start_a_run(client):
    http, _, tenant = client
    assert (await http.get("/api/v1/dataset", headers=auth(KEY_VIEWER))).status_code == 200
    response = await start(http, body(tenant), key=KEY_VIEWER)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ROLE_NOT_PERMITTED"


async def test_validation_errors_do_not_echo_the_purpose(client):
    http, _, tenant = client
    secret = "PURPOSE-SECRET-XYZ"
    response = await start(http, body(tenant, purpose=secret, deadline_ms=5))
    assert response.status_code == 422
    assert secret not in response.text
    assert response.json()["error"]["message"].startswith("Invalid fields:")
    assert "request_id" in response.json()


async def test_stable_run_completes_with_a_pass_verdict(client):
    http, _, tenant = client
    response = await start(http, body(tenant))
    assert response.status_code == 201
    run = EvalRun.model_validate(response.json())
    assert run.status == "completed" and run.verdict == "pass" and run.stopped_reason == "completed"
    assert run.summary.total == len(run.results) == 29
    assert run.summary.pass_rate == 1.0
    assert run.regression is None
    assert len(run.trace_id) == 32


async def test_regressed_run_is_compared_with_the_latest_stable_baseline(client):
    http, _, tenant = client
    stable = (await start(http, body(tenant))).json()
    regressed = (await start(http, body(tenant, target_variant="regressed"))).json()
    assert regressed["verdict"] == "fail"
    assert regressed["regression"]["baseline_run_id"] == stable["id"]
    assert len(regressed["regression"]["regressions"]) >= 5
    assert regressed["regression"]["pass_rate_delta"] < 0


async def test_same_key_and_payload_replays_the_same_run(client):
    http, _, tenant = client
    key = uuid4().hex
    first = await start(http, body(tenant), idem_key=key)
    replay = await start(http, body(tenant), idem_key=key)
    assert first.status_code == 201 and replay.status_code == 200
    assert first.json()["id"] == replay.json()["id"]


async def test_same_key_with_a_different_payload_is_a_conflict(client):
    http, _, tenant = client
    key = uuid4().hex
    await start(http, body(tenant), idem_key=key)
    changed = await start(http, body(tenant, target_variant="regressed"), idem_key=key)
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


async def test_tenant_isolation_hides_runs_and_baselines_from_other_tenants(client):
    http, _, tenant = client
    created = (await start(http, body(tenant))).json()
    foreign = await http.get(f"/api/v1/eval-runs/{created['id']}", headers=auth(KEY_OTHER))
    assert foreign.status_code == 404 and foreign.json()["error"]["code"] == "RUN_NOT_FOUND"
    other_list = (await http.get("/api/v1/eval-runs", headers=auth(KEY_OTHER))).json()
    assert all(item["id"] != created["id"] for item in other_list)
    cross = await start(
        http,
        body(f"other-{tenant}", caller_id="other", baseline_run_id=created["id"]),
        key=KEY_OTHER,
    )
    assert cross.status_code == 404
    assert (await http.get(f"/api/v1/eval-runs/{created['id']}", headers=auth())).status_code == 200


async def test_budget_exhaustion_stops_the_run_and_cancels_the_rest(client):
    http, _, tenant = client
    run = (await start(http, body(tenant, token_budget=500))).json()
    assert run["stopped_reason"] == "budget_exhausted" and run["verdict"] == "fail"
    assert any(result["status"] == "cancelled" for result in run["results"])


async def test_capacity_limit_refuses_new_runs_with_429(client):
    http, app, tenant = client
    app.state.settings = Settings(
        database_url=app.state.settings.database_url,
        auth_keys=app.state.settings.auth_keys,
        max_concurrent_runs=0,
    )
    response = await start(http, body(tenant))
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "CAPACITY_EXHAUSTED"


async def test_stale_in_progress_run_is_reconciled_to_unknown_outcome(client):
    http, app, tenant = client
    key = uuid4().hex
    stale = EvalRun(
        id=uuid4(),
        tenant_id=tenant,
        caller_id="engineer",
        correlation_id="stale",
        purpose="Crash recovery check",
        dataset_version="reliability-v1",
        target_variant="stable",
        target_version="task-agent@1.4.0",
        status="in_progress",
        settings=RunSettings(
            deadline_ms=60000,
            per_scenario_deadline_ms=2000,
            max_retries=2,
            token_budget=20000,
            categories=None,
        ),
        evaluators=[],
        idempotency_key=key,
        trace_id="0" * 32,
        created_at=datetime.now(UTC) - timedelta(hours=1),
    )
    await app.state.store.begin(stale, "f" * 64)
    replay = await http.get(f"/api/v1/eval-runs/{stale.id}", headers=auth())
    assert replay.status_code == 200
    assert replay.json()["status"] == "unknown_outcome"
    assert replay.json()["error"]["code"] == "HARNESS_INTERRUPTED"
    assert replay.json()["verdict"] is None


async def test_list_returns_the_tenant_latest_first_without_results(client):
    http, _, tenant = client
    first = (await start(http, body(tenant))).json()
    second = (await start(http, body(tenant, target_variant="regressed"))).json()
    items = (await http.get("/api/v1/eval-runs", headers=auth())).json()
    assert [item["id"] for item in items[:2]] == [second["id"], first["id"]]
    assert "results" not in items[0]


async def test_dataset_taxonomy_and_evaluator_registry_are_published(client):
    http, _, _ = client
    dataset = (await http.get("/api/v1/dataset", headers=auth(KEY_VIEWER))).json()
    assert dataset["version"] == "reliability-v1" and dataset["scenario_count"] == 29
    assert len((await http.get("/api/v1/taxonomy", headers=auth())).json()) == 10
    evaluators = (await http.get("/api/v1/evaluators", headers=auth())).json()
    assert len(evaluators) == 9


async def test_metrics_are_operator_only_and_expose_run_counters(client):
    http, _, tenant = client
    await start(http, body(tenant))
    assert (await http.get("/metrics", headers=auth())).status_code == 403
    metrics = await http.get("/metrics", headers=auth(KEY_OPERATOR))
    assert metrics.status_code == 200
    assert "p04_runs_total" in metrics.text


async def test_readiness_reports_database_state(client):
    http, _, _ = client
    assert (await http.get("/health/ready")).json() == {"status": "ready"}


async def test_code_endpoint_is_allowlisted(client):
    http, _, _ = client
    ok = await http.get("/api/v1/code/runner", headers=auth())
    assert ok.status_code == 200 and "async def execute_run" in ok.json()["source"]
    assert (await http.get("/api/v1/code/..%2Fsecrets", headers=auth())).status_code == 404
    assert (await http.get("/api/v1/code/config", headers=auth())).status_code == 404


async def test_openapi_documents_every_operation_with_a_summary(client):
    http, _, _ = client
    schema = (await http.get("/openapi.json")).json()
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            assert operation.get("summary"), f"{method} {path} has no summary"
    assert "post" in schema["paths"]["/api/v1/eval-runs"]
