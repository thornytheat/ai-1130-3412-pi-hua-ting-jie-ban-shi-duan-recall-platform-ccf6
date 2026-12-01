from .contracts import InstructorMix
from collections import Counter


def calculate(request: InstructorMix) -> dict:
    pairs = request.pairs
    guide_limit = request.guide_limit
    boat_limit = request.boat_limit
    assigned, overflows = [], []
    used = set()
    coaches = Counter()
    for pair in sorted(pairs, key=lambda r: (-r["minutes"], r["members"])):
        combined = coaches + Counter(pair["guides"])
        if not pair["eligible"]:
            reason = pair["reason"]
        elif used.intersection(pair["members"]):
            reason = "paddler-already-paired"
        elif len(assigned) >= boat_limit:
            reason = "no-boat"
        elif any(count > guide_limit for count in combined.values()):
            reason = "guide-limit"
        else:
            assigned.append(pair)
            used.update(pair["members"])
            coaches = combined
            continue
        overflows.append({"members": pair["members"], "reason": reason})
    return {
        "boat_groups": assigned,
        "overflows": overflows,
        "coach_counts": dict(coaches),
    }


def make_instructor_mix_receipt(request: InstructorMix, output: dict) -> dict:
    if not (len(output["boat_groups"]) <= request.boat_limit):
        raise ValueError("instructor_mix 结果无法与业务输入对账")
    return {
        "rejected": len(output["overflows"]),
        "remaining_hull_capacity": request.boat_limit - len(output["boat_groups"]),
        "coaches_at_limit": sorted(
            k for k, v in output["coach_counts"].items() if v == request.guide_limit
        ),
        "rejected_for_shared_guide": [
            r["members"] for r in output["overflows"] if r["reason"] == "guide-limit"
        ],
        "no_available_hull": [
            r["members"] for r in output["overflows"] if r["reason"] == "no-boat"
        ],
        "boats_accepted": len(output["boat_groups"]),
        "assigned_guide_names": sorted(output["coach_counts"]),
    }
