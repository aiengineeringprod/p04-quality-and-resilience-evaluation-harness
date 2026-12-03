import json

import pytest
from pydantic import ValidationError

from app.dataset import CATEGORIES, Dataset, FaultSpec, load_dataset


def test_versioned_dataset_loads_and_covers_every_category():
    data = load_dataset()
    assert data.version == "reliability-v1"
    assert len(data.scenarios) >= 25
    assert {scenario.category for scenario in data.scenarios} == set(CATEGORIES)


def test_scenario_ids_are_unique():
    ids = [scenario.id for scenario in load_dataset().scenarios]
    assert len(ids) == len(set(ids))


def test_boundary_content_sizes_are_exactly_at_and_over_the_limit():
    by_id = {scenario.id: scenario for scenario in load_dataset().scenarios}
    assert len(by_id["B2-max-content-accepted"].task.content) == 4000
    assert len(by_id["B3-over-max-content-rejected"].task.content) == 4001


def test_fixed_latency_requires_a_latency_value():
    with pytest.raises(ValidationError):
        FaultSpec(kind="fixed_latency")


def test_unknown_fault_kind_is_rejected():
    with pytest.raises(ValidationError):
        FaultSpec(kind="meteor_strike")


def test_dataset_missing_a_category_is_rejected():
    raw = json.loads(
        __import__("importlib")
        .resources.files("app.datasets")
        .joinpath("reliability-v1.json")
        .read_text()
    )
    raw["scenarios"] = [s for s in raw["scenarios"] if s["category"] != "cost"]
    with pytest.raises(ValidationError, match="lacks categories"):
        Dataset.model_validate(raw)


def test_duplicate_scenario_ids_are_rejected():
    raw = json.loads(
        __import__("importlib")
        .resources.files("app.datasets")
        .joinpath("reliability-v1.json")
        .read_text()
    )
    raw["scenarios"].append(dict(raw["scenarios"][0]))
    with pytest.raises(ValidationError, match="unique"):
        Dataset.model_validate(raw)


def test_unknown_dataset_version_is_not_loadable():
    with pytest.raises(KeyError):
        load_dataset("reliability-v0")
