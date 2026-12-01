from copy import deepcopy

import pytest

from kayak_pair.kayak_assignment.contracts import StageInputError
from kayak_pair.kayak_assignment.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "boat_groups": [
        {
            "eligible": True,
            "guides": ["Chen", "Liu"],
            "members": ["JIA", "YING"],
            "minutes": 90,
            "reason": "ready",
            "start": 520,
        }
    ],
    "overflows": [
        {"members": ["JIA", "MING"], "reason": "paddler-already-paired"},
        {"members": ["MING", "YING"], "reason": "paddler-already-paired"},
    ],
    "coach_counts": {"Chen": 1, "Liu": 1},
    "pier": "east",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_kayak_assignment_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "confirm-crews"
    assert value_at(data, "handoff.launch_list.0.boat") == "east-01"
    assert value_at(data, "handoff.launch_list.0.duration") == 90
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_empty_final_pool_creates_waitlist_action(inputs):
    change = {"boat_groups": [], "coach_counts": {}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "return-waitlist"
    assert value_at(data, "handoff.launch_list") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_different_pier_changes_launch_identifier(inputs):
    change = {"pier": "west"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "handoff.launch_list.0.boat") == "west-01"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_zero_overflow_stays_empty(inputs):
    change = {"overflows": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "handoff.hold_pairs") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_boat_groups_is_a_contract_failure(inputs):
    inputs.pop("boat_groups")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "kayak_assignment"
    assert invalid.value.fields == [{"field": "boat_groups", "kind": "missing"}]
    assert "boat_groups" in schema()["required"]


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
