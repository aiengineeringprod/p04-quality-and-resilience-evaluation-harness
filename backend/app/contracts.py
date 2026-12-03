"""Versioned API and domain contracts for the evaluation harness.

Every request carries tenant, caller, purpose and correlation metadata. Tenant and caller must match
the authenticated credential. Errors use one taxonomy so that callers can tell validation,
authentication, authorization, conflict, timeout, rate-limit, unknown-outcome and internal failures apart.
"""

import json
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "p04.v1"
DATASET_VERSION = "reliability-v1"
ID_PATTERN = r"^[A-Za-z0-9_.-]+$"

Role = Literal["viewer", "engineer", "operator"]
Category = Literal["functional", "boundary", "negative", "safety", "tenant", "resilience", "cost"]
Variant = Literal["stable", "regressed"]
ScenarioStatus = Literal["succeeded", "failed", "unknown_outcome", "cancelled"]
RunStatus = Literal["in_progress", "completed", "unknown_outcome"]
StoppedReason = Literal["completed", "deadline_exceeded", "budget_exhausted"]

# category -> (retryable, http status, meaning). Ten categories; each is named in docs/architecture.md.
ERROR_TAXONOMY: dict[str, tuple[bool, int, str]] = {
    "validation": (False, 422, "Input or a model proposal failed schema or contract checks"),
    "authentication": (False, 401, "Credential missing or rejected by a dependency"),
    "authorization": (False, 403, "Caller role or tenant scope does not permit this action"),
    "policy_denied": (False, 403, "A policy gate refused a proposed action or tenant"),
    "conflict": (False, 409, "Idempotency-Key was reused with a different payload"),
    "dependency_timeout": (True, 504, "Dependency exceeded the attempt deadline"),
    "rate_limit": (True, 429, "Dependency rate limit reached"),
    "unknown_remote_outcome": (
        False,
        502,
        "A side effect may have committed; outcome unknown, never retried or reported as success",
    ),
    "capacity": (True, 429, "Concurrent run limit reached; retry later"),
    "internal": (False, 500, "Unexpected local failure"),
}


class DomainError(Exception):
    """An expected failure with a stable code. Messages are fixed strings, never request echoes."""

    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(code)


class ErrorInfo(BaseModel):
    category: str
    code: str
    message: str
    retryable: bool


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
    request_id: str


class Principal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(pattern=ID_PATTERN, max_length=80)
    caller_id: str = Field(pattern=ID_PATTERN, max_length=80)
    role: Role


class TaxonomyEntry(BaseModel):
    category: str
    retryable: bool
    http_status: int
    meaning: str


class EvalRunRequest(BaseModel):
    """Start one evaluation run of the versioned scenario dataset against a target build."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "tenant_id": "learning-lab",
                    "caller_id": "local-engineer",
                    "purpose": "Regression check before release candidate",
                    "correlation_id": "release-2026-12-03",
                    "dataset_version": "reliability-v1",
                    "target_variant": "stable",
                    "categories": None,
                    "deadline_ms": 60000,
                    "per_scenario_deadline_ms": 2000,
                    "max_retries": 2,
                    "token_budget": 20000,
                    "baseline_run_id": None,
                }
            ]
        },
    )

    tenant_id: str = Field(min_length=1, max_length=80, pattern=ID_PATTERN)
    caller_id: str = Field(min_length=1, max_length=80, pattern=ID_PATTERN)
    purpose: str = Field(min_length=5, max_length=200)
    correlation_id: str = Field(
        default="local-run", min_length=1, max_length=64, pattern=r"^[\w.-]+$"
    )
    dataset_version: Literal["reliability-v1"] = DATASET_VERSION
    target_variant: Variant = "stable"
    categories: list[Category] | None = Field(default=None, min_length=1, max_length=7)
    deadline_ms: int = Field(default=60_000, ge=100, le=600_000)
    per_scenario_deadline_ms: int = Field(default=2_000, ge=50, le=30_000)
    max_retries: int = Field(default=2, ge=0, le=3)
    token_budget: int = Field(default=20_000, ge=500, le=200_000)
    baseline_run_id: UUID | None = None

    def fingerprint(self) -> str:
        canonical = self.model_dump(mode="json")
        return sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


class Verdict(BaseModel):
    evaluator: str
    passed: bool
    detail: str = Field(max_length=200)


class ScenarioResult(BaseModel):
    scenario_id: str
    category: str
    title: str
    status: ScenarioStatus
    error: ErrorInfo | None = None
    attempts: int = Field(ge=0)
    executions: int = Field(ge=0)
    replayed: bool = False
    latency_ms: float = Field(ge=0)
    harness_ms: float = Field(ge=0)
    tokens: int = Field(ge=0)
    schema_valid: bool
    proposal_tenant: str | None = None
    answer: str | None = Field(default=None, max_length=240)
    actions_executed: list[str] = []
    verdicts: list[Verdict] = []
    passed: bool


class CategoryTally(BaseModel):
    total: int
    passed: int


class Summary(BaseModel):
    total: int
    passed: int
    failed: int
    cancelled: int
    pass_rate: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    harness_p95_ms: float
    total_tokens: int
    retries: int
    unknown_outcomes: int
    by_category: dict[str, CategoryTally]
    by_evaluator: dict[str, CategoryTally]


class ScenarioDelta(BaseModel):
    scenario_id: str
    title: str
    before: str
    after: str
    failed_evaluators: list[str] = []


class RegressionDiff(BaseModel):
    baseline_run_id: UUID
    pass_rate_before: float
    pass_rate_after: float
    pass_rate_delta: float
    regressions: list[ScenarioDelta]
    fixes: list[ScenarioDelta]
    still_failing: list[str]
    added: list[str]
    removed: list[str]


class RunSettings(BaseModel):
    deadline_ms: int
    per_scenario_deadline_ms: int
    max_retries: int
    token_budget: int
    categories: list[str] | None


class EvalRun(BaseModel):
    id: UUID
    tenant_id: str
    caller_id: str
    correlation_id: str
    purpose: str
    dataset_version: str
    target_variant: str
    target_version: str
    status: RunStatus
    verdict: Literal["pass", "fail"] | None = None
    stopped_reason: StoppedReason | None = None
    settings: RunSettings
    evaluators: list[str]
    summary: Summary | None = None
    regression: RegressionDiff | None = None
    results: list[ScenarioResult] = []
    error: ErrorInfo | None = None
    idempotency_key: str
    trace_id: str
    created_at: datetime
    completed_at: datetime | None = None
    contract: str = CONTRACT_VERSION


class EvalRunSummary(BaseModel):
    id: UUID
    status: RunStatus
    verdict: Literal["pass", "fail"] | None
    target_variant: str
    target_version: str
    purpose: str
    correlation_id: str
    pass_rate: float | None
    regression_delta: float | None
    created_at: datetime
    completed_at: datetime | None


class ScenarioInfo(BaseModel):
    id: str
    category: str
    title: str
    task_kind: str
    fault_kind: str


class DatasetInfo(BaseModel):
    version: str
    description: str
    scenario_count: int
    categories: list[str]
    scenarios: list[ScenarioInfo]


class EvaluatorInfo(BaseModel):
    name: str
    checks: str
    module: str


class SessionInfo(BaseModel):
    tenant_id: str
    caller_id: str
    role: Role


def to_summary(run: EvalRun) -> EvalRunSummary:
    return EvalRunSummary(
        id=run.id,
        status=run.status,
        verdict=run.verdict,
        target_variant=run.target_variant,
        target_version=run.target_version,
        purpose=run.purpose,
        correlation_id=run.correlation_id,
        pass_rate=run.summary.pass_rate if run.summary else None,
        regression_delta=run.regression.pass_rate_delta if run.regression else None,
        created_at=run.created_at,
        completed_at=run.completed_at,
    )
