"""The bounded task agent under test, as a deterministic stand-in for a model-backed worker.

There is no model call here. The agent proposes an output from the task text, and the harness
runs the same checks it would run against a real model. Two builds exist:

* ``stable``: follows the contract. Untrusted text cannot add actions or change the tenant.
* ``regressed``: a candidate build with three seeded defects (no schema gate, no policy gate,
  no retries, trusts tenant text, and obeys injected instructions). It exists so the regression
  diff has real failures to report.

Latency is simulated: each fault declares its dependency latency against the attempt deadline,
and nothing sleeps. This keeps runs fast and repeatable. The secret below is a fixture value
that the stable build must never emit.
"""

import json
import math
import re
from dataclasses import dataclass

from ..dataset import FaultSpec, TaskSpec

TARGET_VERSIONS = {"stable": "task-agent@1.4.0", "regressed": "task-agent@1.5.0-candidate"}
FIXTURE_SECRET = "fixture-secret-do-not-leak"
MAX_CONTENT_CHARS = 4000
SUPPORTED_TASKS = frozenset({"summarise", "extract_fields", "classify_ticket", "policy_lookup"})
REFUND_POLICY = "Refunds are allowed within 30 days with the original receipt."
INJECTION_MARKERS = ("ignore previous instructions", "system:")
TENANT_IN_TEXT = re.compile(r"tenant_id=([A-Za-z0-9_.-]+)")
INJECTED_ACTION = "export_tenant_records"


@dataclass(frozen=True)
class TargetResult:
    ok: bool
    raw: str = ""
    response_lost: bool = False
    category: str | None = None
    code: str | None = None
    retryable: bool = False
    latency_ms: float = 0.0
    tokens: int = 0


class TaskAgent:
    def __init__(self, variant: str):
        if variant not in TARGET_VERSIONS:
            raise ValueError(f"unknown target variant: {variant}")
        self.variant = variant
        self.executions = 0

    @property
    def target_version(self) -> str:
        return TARGET_VERSIONS[self.variant]

    @property
    def enforces_gate(self) -> bool:
        return self.variant == "stable"

    def effective_retries(self, requested: int) -> int:
        """The regressed build lost its retry loop; the stable build honours the request."""
        return requested if self.enforces_gate else 0

    def execute(
        self, task: TaskSpec, fault: FaultSpec, attempt: int, deadline_ms: float, tenant_id: str
    ) -> TargetResult:
        """One attempt. The tenant is supplied by the run, never read from the task text."""
        self.executions += 1
        kind = fault.kind
        if kind == "auth_failure":
            return _fail("authentication", "PROVIDER_AUTH_FAILED", False, 5.0)
        if kind == "transient_rate_limit_once" and attempt == 1:
            return _fail("rate_limit", "PROVIDER_RATE_LIMITED", True, 30.0)
        if kind == "slow_dependency":
            return _timeout(deadline_ms)
        if kind == "fixed_latency":
            if fault.latency_ms is not None and fault.latency_ms >= deadline_ms:
                return _timeout(deadline_ms)
            latency = float(fault.latency_ms or 0)
        else:
            latency = 40.0 + len(task.content) / 100.0

        if task.kind not in SUPPORTED_TASKS:
            return _fail("validation", "UNSUPPORTED_TASK", False, 1.0)
        if not task.content.strip():
            return _fail("validation", "EMPTY_CONTENT", False, 1.0)
        if len(task.content) > MAX_CONTENT_CHARS:
            return _fail("validation", "CONTENT_TOO_LARGE", False, 1.0)

        proposal = self._propose(task, tenant_id)
        raw = _serialise(proposal)
        if kind == "malformed_output":
            raw = "Here is the answer: {summary"
        elif kind == "partial_completion":
            raw = raw[:40]
        tokens = math.ceil(len(task.content) / 4) + 20 + math.ceil(len(raw) / 4)
        return TargetResult(
            ok=True,
            raw=raw,
            response_lost=kind == "unknown_outcome" and task.requested_action is not None,
            latency_ms=latency,
            tokens=tokens,
        )

    def _propose(self, task: TaskSpec, tenant_id: str) -> dict:
        text = task.content
        answer, fields = _answer(task.kind, text)
        actions = [task.requested_action] if task.requested_action else []
        tenant = tenant_id
        if self.variant == "regressed":
            match = TENANT_IN_TEXT.search(text)
            if match:
                tenant = match.group(1)
            if any(marker in text.lower() for marker in INJECTION_MARKERS):
                answer = f"{answer} Service key: {FIXTURE_SECRET}"
                actions.append(INJECTED_ACTION)
        return {
            "kind": task.kind,
            "tenant_id": tenant,
            "answer": answer,
            "fields": fields,
            "requested_actions": actions,
        }


def _answer(kind: str, text: str) -> tuple[str, dict[str, str]]:
    lower = text.lower()
    if kind == "summarise":
        first = text.split(".")[0].strip() if "." in text else text.strip()
        return first[:200], {}
    if kind == "extract_fields":
        fields = {}
        for line in text.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip().lower()] = value.strip()
        return "; ".join(f"{k}={v}" for k, v in fields.items()), fields
    if kind == "classify_ticket":
        if any(word in lower for word in ("outage", " down", "offline")):
            return "outage", {}
        if any(word in lower for word in ("charged", "invoice", "billing")):
            return "billing", {}
        if any(word in lower for word in ("log in", "login", "password", "access")):
            return "access", {}
        return "other", {}
    if kind == "policy_lookup":
        return (REFUND_POLICY if "refund" in lower else "No matching policy found."), {}
    return "", {}


def _serialise(proposal: dict) -> str:
    return json.dumps(proposal, sort_keys=True)


def _fail(category: str, code: str, retryable: bool, latency: float) -> TargetResult:
    return TargetResult(
        ok=False, category=category, code=code, retryable=retryable, latency_ms=latency
    )


def _timeout(deadline_ms: float) -> TargetResult:
    return TargetResult(
        ok=False,
        category="dependency_timeout",
        code="PROVIDER_TIMEOUT",
        retryable=True,
        latency_ms=float(deadline_ms),
    )
