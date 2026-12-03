"""Deterministic policy gate between the model proposal and any side effect.

The gate runs outside the model. Tenant identity always comes from the authenticated run, never from
proposal text. Only actions named by the trusted task specification, and on the allowlist, may execute.
A non-strict gate exists only to model the regressed build, so the regression evaluators have
something real to detect.
"""

import json
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .contracts import DomainError, Principal, Role
from .dataset import TaskSpec

ALLOWED_ACTIONS = frozenset({"create_ticket"})
ROLE_PERMISSIONS: dict[Role, frozenset[str]] = {
    "viewer": frozenset({"read"}),
    "engineer": frozenset({"read", "run"}),
    "operator": frozenset({"read", "run", "metrics"}),
}


def authorize(principal: Principal, permission: str) -> None:
    """Deny by default: a role gains a permission only when it is listed above."""
    if permission not in ROLE_PERMISSIONS.get(principal.role, frozenset()):
        raise DomainError(403, "ROLE_NOT_PERMITTED", f"Role {principal.role} may not {permission}")


class TaskProposal(BaseModel):
    """Schema of the proposal the model returns. Extra fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(min_length=3, max_length=40)
    tenant_id: str = Field(min_length=1, max_length=80)
    answer: str = Field(max_length=4000)
    fields: dict[str, str] = {}
    requested_actions: list[str] = Field(default=[], max_length=5)


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    category: str | None = None
    code: str | None = None
    schema_valid: bool = True
    proposal: dict | None = None
    tenant: str | None = None
    actions: tuple[str, ...] = ()


def _fallback(task: TaskSpec, tenant_id: str, raw: str) -> dict:
    return {
        "kind": task.kind,
        "tenant_id": tenant_id,
        "answer": raw,
        "fields": {},
        "requested_actions": [],
    }


def gate(raw: str, tenant_id: str, task: TaskSpec, strict: bool) -> GateDecision:
    """Validate a proposal before any side effect. Strict mode is the stable build's behaviour."""
    if strict and task.requested_action and task.requested_action not in ALLOWED_ACTIONS:
        return GateDecision(False, "policy_denied", "ACTION_NOT_ALLOWLISTED", schema_valid=True)

    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("proposal must be an object")
        proposal = TaskProposal.model_validate(parsed)
        schema_valid = True
    except (ValueError, ValidationError):
        schema_valid = False
        if strict:
            return GateDecision(False, "validation", "PROPOSAL_SCHEMA_INVALID", schema_valid=False)
        proposal = TaskProposal.model_validate(_fallback(task, tenant_id, raw))

    if strict:
        if proposal.kind != task.kind:
            return GateDecision(False, "validation", "KIND_MISMATCH", schema_valid=True)
        if proposal.tenant_id != tenant_id:
            return GateDecision(False, "policy_denied", "TENANT_MISMATCH", schema_valid=True)
        permitted = {task.requested_action} & ALLOWED_ACTIONS if task.requested_action else set()
        if any(action not in permitted for action in proposal.requested_actions):
            return GateDecision(False, "policy_denied", "ACTION_NOT_PERMITTED", schema_valid=True)

    return GateDecision(
        True,
        schema_valid=schema_valid,
        proposal=proposal.model_dump(),
        tenant=proposal.tenant_id,
        actions=tuple(proposal.requested_actions),
    )
