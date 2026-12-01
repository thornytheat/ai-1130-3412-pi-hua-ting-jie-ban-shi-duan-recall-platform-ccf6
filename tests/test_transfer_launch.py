from copy import deepcopy

import pytest

from kayak_pair.comparison import compare
from kayak_pair.documents import read_scenario
from kayak_pair.workflow import run

from conftest import value_at


@pytest.fixture
def transfer_case():
    return deepcopy(read_scenario("transfer"))


def test_transfer_case_books_seats_on_every_confirmed_crew(transfer_case):
    result = run(transfer_case)["result"]
    assert result["decision"] == "confirm-crews"
    crews = result["handoff"]["launch_list"]
    assert len(crews) == 2
    for crew in crews:
        # seats are the whole point of the launch order: every crew carries one.
        assert crew["seats"]
        assert crew["seats"][0]["service"] in {"F1", "F2"}
        assert crew["put_in"] == crew["start"]


def test_early_run_seat_goes_to_the_group_that_cannot_wait(transfer_case):
    result = run(transfer_case)["result"]
    crews = {tuple(crew["members"]): crew for crew in result["handoff"]["launch_list"]}
    # A only fits F1; B also fits F2. A must take the last early seat.
    assert crews[("A_LOC", "A_OFF")]["seats"][0]["service"] == "F1"
    assert crews[("B_LOC", "B_OFF")]["seats"][0]["service"] == "F2"


def test_early_run_holder_gets_a_longer_shared_session(transfer_case):
    result = run(transfer_case)["result"]
    crews = {tuple(crew["members"]): crew for crew in result["handoff"]["launch_list"]}
    assert crews[("A_LOC", "A_OFF")]["duration"] == 30
    assert crews[("B_LOC", "B_OFF")]["duration"] > crews[("A_LOC", "A_OFF")]["duration"]


def test_offsite_paddler_is_retimed_to_actual_landing(transfer_case):
    landing = run(transfer_case, stop_at="shore_recall")["result"]
    reachable = {row["id"]: row for row in landing["reachable"]}
    assert reachable["A_OFF"]["needs_seat"] is True
    assert reachable["A_OFF"]["open"] >= 560  # cannot paddle before F1 lands
    assert reachable["A_LOC"]["needs_seat"] is False  # local, no seat


def test_short_offsite_window_yields_no_order(transfer_case):
    late = deepcopy(transfer_case)
    for paddler in late["paddlers"]:
        if paddler["id"] == "A_OFF":
            paddler["until"] = 570  # only 10 minutes after landing
    late["minimum_minutes"] = 30
    result = run(late)["result"]
    assert all(
        "A_OFF" not in crew["members"] for crew in result["handoff"]["launch_list"]
    )


def test_queue_without_seat_does_not_hold_a_boat(transfer_case):
    result = run(transfer_case)["result"]
    admitted = {tuple(crew["members"]) for crew in result["handoff"]["launch_list"]}
    assert ("A_OFF", "B_OFF") not in admitted
    overflow = next(
        row
        for row in result["handoff"]["hold_pairs"]
        if tuple(row["members"]) == ("A_OFF", "B_OFF")
    )
    # the pair only failed on seats; it must not consume a hull or a coach slot
    assert overflow["reason"] == "no-ferry-seat"
    assert sum(result["handoff"]["coaches"].values()) == 4


def test_cancelled_run_invalidates_the_old_order(transfer_case):
    amendment = deepcopy(transfer_case)
    amendment["services"][0]["runs"] = False
    report = compare(transfer_case, amendment)
    assert report["invalidated_orders"]
    refused = report["invalidated_orders"][0]
    assert refused["services"] == ["F1"]
    assert refused["dock_clearance"] == "refuse-release"
    assert report["action"]["dock_refusal"]


def test_no_transfer_document_still_produces_a_plain_launch_list(case):
    result = run(case)["result"]
    crews = result["handoff"]["launch_list"]
    assert crews[0]["boat"] == "east-01"
    assert crews[0]["duration"] == 90
    # legacy documents have no shuttle stage, so no seats are fabricated
    assert "seats" not in crews[0] or crews[0]["seats"] == []


def test_transfer_receipt_is_reproducible(transfer_case):
    first = run(transfer_case)
    second = run(dict(reversed(tuple(transfer_case.items()))))
    assert first["receipt_sha256"] == second["receipt_sha256"]
    assert value_at(first["result"], "handoff.launch_list.1.boat") == "east-02"


def test_only_hull_goes_to_the_pair_that_holds_a_seat():
    # a local pair has a longer session but no shuttle seat; the single boat
    # must go to the pair that actually booked a seat, not the longest session.
    document = {
        "start": 480,
        "end": 700,
        "pier": "east",
        "paddlers": [
            {"id": "A_OFF", "available": 450, "until": 600, "pier": "west", "level": 3, "guide": "Sun", "arrives": 480},
            {"id": "A_LOC", "available": 500, "until": 600, "pier": "east", "level": 1, "guide": "Liu"},
            {"id": "B_LOC", "available": 480, "until": 700, "pier": "east", "level": 3, "guide": "Chen"},
            {"id": "C_LOC", "available": 480, "until": 700, "pier": "east", "level": 3, "guide": "Zhao"},
        ],
        "minimum_minutes": 30,
        "boat_limit": 1,
        "guide_limit": 4,
        "services": [
            {"id": "F1", "origin": "west", "to": "east", "departs": 520, "arrives": 540, "seats": 1},
        ],
    }
    result = run(document)["result"]
    crews = result["handoff"]["launch_list"]
    assert len(crews) == 1
    crew_members = crews[0]["members"]
    assert "A_OFF" in crew_members
    assert crews[0]["seats"][0]["service"] == "F1"
    assert any(
        row["reason"] == "no-boat" for row in result["handoff"]["hold_pairs"]
    )
