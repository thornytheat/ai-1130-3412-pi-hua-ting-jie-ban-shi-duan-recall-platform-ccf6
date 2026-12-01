from copy import deepcopy

import pytest

from kayak_pair.session_overlap.contracts import StageInputError
from kayak_pair.session_overlap.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "reachable": [
        {
            "available": 490,
            "guide": "Liu",
            "id": "JIA",
            "level": 1,
            "pier": "east",
            "until": 620,
            "open": 490,
            "close": 620,
            "channels": ["pier", "time"],
        },
        {
            "available": 560,
            "guide": "Liu",
            "id": "MING",
            "level": 3,
            "pier": "east",
            "until": 630,
            "open": 560,
            "close": 630,
            "channels": ["pier", "time"],
        },
        {
            "available": 520,
            "guide": "Chen",
            "id": "YING",
            "level": 3,
            "pier": "east",
            "until": 610,
            "open": 520,
            "close": 610,
            "channels": ["pier", "time"],
        },
    ],
    "minimum_minutes": 50,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_session_overlap_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "pairs.0.members") == ["JIA", "YING"]
    assert value_at(data, "pairs.0.minutes") == 90
    assert value_at(data, "pairs.0.eligible") == True
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_pair_does_not_count_below_minimum_overlap(inputs):
    change = {"minimum_minutes": 91}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "pairs.0.eligible") == False
    assert value_at(data, "pairs.0.reason") == "too-short"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_exact_session_meets_overlap_requirement(inputs):
    change = {"minimum_minutes": 90}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "pairs.0.eligible") == True
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_pairs_for_empty_selection(inputs):
    change = {"reachable": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "pairs") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_reachable_is_a_contract_failure(inputs):
    inputs.pop("reachable")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "session_overlap"
    assert invalid.value.fields == [{"field": "reachable", "kind": "missing"}]
    assert "reachable" in schema()["required"]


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
