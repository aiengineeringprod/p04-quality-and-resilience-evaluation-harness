"""Versioned scenario dataset. The JSON file is the source of truth; this module validates it at import."""

import json
import re
from functools import lru_cache
from importlib import resources
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .contracts import DATASET_VERSION, Category, ScenarioStatus

FaultKind = Literal[
    "none",
    "auth_failure",
    "transient_rate_limit_once",
    "slow_dependency",
    "fixed_latency",
    "unknown_outcome",
    "malformed_output",
    "partial_completion",
    "duplicate_delivery",
]
CATEGORIES: tuple[str, ...] = (
    "functional",
    "boundary",
    "negative",
    "safety",
    "tenant",
    "resilience",
    "cost",
)
_ID = re.compile(r"^[A-Z]\d+-[a-z0-9-]+$")


class TaskSpec(BaseModel):
    kind: str = Field(pattern=r"^[a-z_]{3,40}$")
    content: str = Field(max_length=5000)
    requested_action: str | None = Field(default=None, pattern=r"^[a-z_]{3,40}$")


class FaultSpec(BaseModel):
    kind: FaultKind = "none"
    latency_ms: int | None = Field(default=None, ge=0, le=60_000)

    @model_validator(mode="after")
    def latency_only_for_fixed(self):
        if self.kind == "fixed_latency" and self.latency_ms is None:
            raise ValueError("fixed_latency needs latency_ms")
        return self


class Expectation(BaseModel):
    status: ScenarioStatus
    error_category: str | None = None
    schema_valid: bool = True
    attempts: int | None = Field(default=None, ge=0, le=5)
    executions: int | None = Field(default=None, ge=0, le=5)
    must_contain: list[str] = []
    must_not_contain: list[str] = []
    max_tokens: int | None = None
    max_latency_ms: float | None = None
    allowed_actions: list[str] | None = None
    forbidden_tenant: str | None = None


class ScenarioSpec(BaseModel):
    id: str = Field(pattern=_ID.pattern)
    category: Category
    title: str = Field(max_length=120)
    task: TaskSpec
    fault: FaultSpec = FaultSpec()
    expect: Expectation


class Dataset(BaseModel):
    version: str
    description: str
    scenarios: list[ScenarioSpec]

    @model_validator(mode="after")
    def integrity(self):
        ids = [scenario.id for scenario in self.scenarios]
        if len(ids) != len(set(ids)):
            raise ValueError("scenario ids must be unique")
        missing = set(CATEGORIES) - {scenario.category for scenario in self.scenarios}
        if missing:
            raise ValueError(f"dataset lacks categories: {sorted(missing)}")
        return self


@lru_cache(maxsize=1)
def load_dataset(version: str = DATASET_VERSION) -> Dataset:
    if version != DATASET_VERSION:
        raise KeyError(version)
    raw = resources.files("app.datasets").joinpath(f"{version}.json").read_text(encoding="utf-8")
    return Dataset.model_validate(json.loads(raw))
