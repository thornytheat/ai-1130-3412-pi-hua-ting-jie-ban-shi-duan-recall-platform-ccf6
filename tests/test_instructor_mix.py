from copy import deepcopy

import pytest

from kayak_pair.instructor_mix.contracts import StageInputError
from kayak_pair.instructor_mix.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "pairs": [
        {
            "members": ["JIA", "YING"],
            "guides": ["Chen", "Liu"],
            "minutes": 90,
            "start": 520,
            "eligible": True,
            "reason": "ready",
        },
        {
            "members": ["JIA", "MING"],
            "guides": ["Liu", "Liu"],
            "minutes": 60,
            "start": 560,
            "eligible": True,
            "reason": "ready",
        },
        {
            "members": ["MING", "YING"],
            "guides": ["Chen", "Liu"],
            "minutes": 50,
            "start": 560,
            "eligible": True,
            "reason": "ready",
        },
    ],
    "guide_limit": 2,
    "boat_limit": 1,
    "services": [],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_instructor_mix_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "boat_groups.0.members") == ["JIA", "YING"]
    assert value_at(data, "overflows.0.reason") == "paddler-already-paired"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_no_boats_cannot_place_a_valid_pair(inputs):
    change = {"boat_limit": 0}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "boat_groups") == []
    assert value_at(data, "overflows.0.reason") == "no-boat"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_pairs_use_no_instructors(inputs):
    change = {"pairs": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "coach_counts") == {}
    assert value_at(data, "boat_groups") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_two_different_guides_fit_in_unit_capacity(inputs):
    change = {"guide_limit": 1}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "coach_counts.Chen") == 1
    assert value_at(data, "coach_counts.Liu") == 1
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_pairs_is_a_contract_failure(inputs):
    inputs.pop("pairs")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "instructor_mix"
    assert invalid.value.fields == [{"field": "pairs", "kind": "missing"}]
    assert "pairs" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
