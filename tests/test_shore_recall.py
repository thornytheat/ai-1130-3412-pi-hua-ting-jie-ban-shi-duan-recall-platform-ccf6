from copy import deepcopy

import pytest

from kayak_pair.shore_recall.contracts import StageInputError
from kayak_pair.shore_recall.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "paddlers": [
        {
            "id": "JIA",
            "available": 490,
            "until": 620,
            "pier": "east",
            "level": 1,
            "guide": "Liu",
        },
        {
            "id": "YING",
            "available": 520,
            "until": 610,
            "pier": "east",
            "level": 3,
            "guide": "Chen",
        },
        {
            "id": "MING",
            "available": 560,
            "until": 630,
            "pier": "east",
            "level": 3,
            "guide": "Liu",
        },
        {
            "id": "QI",
            "available": 550,
            "until": 640,
            "pier": "west",
            "level": 3,
            "guide": "Sun",
        },
    ],
    "time_pool": [
        {"id": "JIA", "open": 490, "close": 620, "minutes": 130},
        {"id": "QI", "open": 550, "close": 640, "minutes": 90},
        {"id": "YING", "open": 520, "close": 610, "minutes": 90},
        {"id": "MING", "open": 560, "close": 630, "minutes": 70},
    ],
    "pier": "east",
    "services": [],
    "start": 480,
    "end": 660,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_shore_recall_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "reachable.0.id") == "JIA"
    assert value_at(data, "time_only") == ["QI"]
    assert value_at(data, "pier_only") == []
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_right_time_at_wrong_pier_is_not_eligible(inputs):
    change = {"pier": "west"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "reachable.0.id") == "QI"
    assert value_at(data, "time_only") == ["JIA", "MING", "YING"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_time_has_pier_only_receipts(inputs):
    change = {"time_pool": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "reachable") == []
    assert value_at(data, "pier_only") == ["JIA", "MING", "YING"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_absent_pier_has_time_reasons(inputs):
    change = {"pier": "south"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "reachable") == []
    assert value_at(data, "time_only") == ["JIA", "MING", "QI", "YING"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_paddlers_is_a_contract_failure(inputs):
    inputs.pop("paddlers")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "shore_recall"
    assert invalid.value.fields == [{"field": "paddlers", "kind": "missing"}]
    assert "paddlers" in schema()["required"]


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
