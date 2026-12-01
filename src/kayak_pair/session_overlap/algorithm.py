from itertools import combinations

from .contracts import SessionOverlap


def _windows(row):
    if row.get("windows"):
        return [(window, window["start"], window["end"]) for window in row["windows"]]
    return [({}, row["open"], row["close"])]


def _service_of(row, window):
    if not row.get("needs_seat"):
        return None
    return window.get("service")


def _joint_options(left, right, minimum_minutes):
    """两人共划同一时段；异地报名者须同乘一班接驳，本地划手不占座位。"""
    options = []
    longest = 0
    for a, a_start, a_end in _windows(left):
        for b, b_start, b_end in _windows(right):
            begin, finish = max(a_start, b_start), min(a_end, b_end)
            if begin >= finish:
                continue
            minutes = finish - begin
            longest = max(longest, minutes)
            if minutes < minimum_minutes:
                continue
            service_a, service_b = _service_of(left, a), _service_of(right, b)
            if service_a is not None and service_b is not None and service_a != service_b:
                continue
            service = service_a if service_a is not None else service_b
            option = {"start": begin, "end": finish, "minutes": minutes}
            if service is not None:
                option["service"] = service
                option["riders"] = sorted(
                    row["id"]
                    for row, candidate in ((left, service_a), (right, service_b))
                    if candidate is not None
                )
            options.append(option)
    options.sort(
        key=lambda row: (-row["minutes"], row["start"], row.get("service") or "")
    )
    return longest, options


def calculate(request: SessionOverlap) -> dict:
    reachable = request.reachable
    minimum_minutes = request.minimum_minutes
    pairs = []
    for left, right in combinations(sorted(reachable, key=lambda r: r["id"]), 2):
        longest, options = _joint_options(left, right, minimum_minutes)
        ready = longest >= minimum_minutes and max(left["level"], right["level"]) >= 3
        pair = {
            "members": [left["id"], right["id"]],
            "guides": sorted([left["guide"], right["guide"]]),
            "minutes": longest,
            "start": options[0]["start"] if options else max(left["open"], right["open"]),
            "eligible": ready,
            "reason": "ready"
            if ready
            else "too-short"
            if longest < minimum_minutes
            else "no-senior-paddler",
        }
        if any(row.get("needs_seat") for row in (left, right)):
            pair["options"] = options
        pairs.append(pair)
    pairs.sort(key=lambda row: (-row["minutes"], row["members"]))
    return {"pairs": pairs}


def make_session_overlap_receipt(request: SessionOverlap, output: dict) -> dict:
    if not (
        all(
            all(option["minutes"] > 0 for option in pair.get("options", ()))
            for pair in output["pairs"]
        )
    ):
        raise ValueError("session_overlap 接驳方案必须有正时长")
    if not (
        all(
            all(len(option.get("riders", ())) <= 2 for option in pair.get("options", ()))
            for pair in output["pairs"]
        )
    ):
        raise ValueError("session_overlap 每条方案最多两名接驳乘客")
    if not (
        all(
            pair["minutes"] >= request.minimum_minutes or not pair["eligible"]
            for pair in output["pairs"]
        )
    ):
        raise ValueError("session_overlap 结果无法与业务输入对账")
    return {
        "generated": len(output["pairs"]),
        "required_training_minutes": request.minimum_minutes,
        "compatible_pair_count": sum(row["eligible"] for row in output["pairs"]),
        "overflow_by_time": [
            r["members"] for r in output["pairs"] if r["reason"] == "too-short"
        ],
        "lack_senior_companion": [
            r["members"] for r in output["pairs"] if r["reason"] == "no-senior-paddler"
        ],
        "longest_pair_window": max(
            (r["minutes"] for r in output["pairs"]), default=None
        ),
        "shortlisted_participants": len(request.reachable),
        "co_ride_options": sum(len(pair.get("options", ())) for pair in output["pairs"]),
    }
