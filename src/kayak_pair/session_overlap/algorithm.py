from .contracts import SessionOverlap
from itertools import combinations


def calculate(request: SessionOverlap) -> dict:
    reachable = request.reachable
    minimum_minutes = request.minimum_minutes
    pairs = []
    for a, b in combinations(sorted(reachable, key=lambda r: r["id"]), 2):
        begin, finish = max(a["open"], b["open"]), min(a["close"], b["close"])
        minutes = max(finish - begin, 0)
        ready = minutes >= minimum_minutes and max(a["level"], b["level"]) >= 3
        pairs.append(
            {
                "members": [a["id"], b["id"]],
                "guides": sorted([a["guide"], b["guide"]]),
                "minutes": minutes,
                "start": begin,
                "eligible": ready,
                "reason": "ready"
                if ready
                else "too-short"
                if minutes < minimum_minutes
                else "no-senior-paddler",
            }
        )
    pairs.sort(key=lambda row: (-row["minutes"], row["members"]))
    return {"pairs": pairs}


def make_session_overlap_receipt(request: SessionOverlap, output: dict) -> dict:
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
    }
