from copy import deepcopy

import pytest

from kayak_pair.launch_clock.contracts import StageInputError
from kayak_pair.launch_clock.service import execute, inspect, schema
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
    "start": 480,
    "end": 660,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_launch_clock_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "time_pool.0.id") == "JIA"
    assert value_at(data, "time_pool.0.minutes") == 130
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_touching_windows_do_not_create_session(inputs):
    change = {"start": 640, "end": 680}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "time_pool") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_narrower_window_clips_both_sides(inputs):
    change = {"start": 600, "end": 605}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "time_pool.0.minutes") == 5
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_paddlers_means_no_times(inputs):
    change = {"paddlers": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "time_pool") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_paddlers_is_a_contract_failure(inputs):
    inputs.pop("paddlers")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "launch_clock"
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
