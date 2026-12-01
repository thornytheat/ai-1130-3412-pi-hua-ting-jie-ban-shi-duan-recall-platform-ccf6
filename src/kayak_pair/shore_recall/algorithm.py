from .contracts import ShoreRecall


def calculate(request: ShoreRecall) -> dict:
    paddlers = request.paddlers
    time_pool = request.time_pool
    pier = request.pier
    matched = {p["id"]: p for p in paddlers if p["pier"] == pier}
    coords = {t["id"]: t for t in time_pool}
    reachable = [
        matched[key]
        | {
            "open": coords[key]["open"],
            "close": coords[key]["close"],
            "channels": ["pier", "time"],
        }
        for key in sorted(matched.keys() & coords.keys())
    ]
    return {
        "reachable": reachable,
        "pier_only": sorted(matched.keys() - coords.keys()),
        "time_only": sorted(coords.keys() - matched.keys()),
    }


def make_shore_recall_receipt(request: ShoreRecall, output: dict) -> dict:
    if not (all(len(r["channels"]) == 2 for r in output["reachable"])):
        raise ValueError("shore_recall 结果无法与业务输入对账")
    return {
        "dock_overlap": len(output["reachable"]),
        "expected_pier": request.pier,
        "wrong_pier_ids": output["time_only"],
        "unavailable_at_right_pier": output["pier_only"],
        "shortlisted_guides": sorted({row["guide"] for row in output["reachable"]}),
        "reachable_levels": sorted({row["level"] for row in output["reachable"]}),
        "reachable_minutes_extent": [
            min((r["open"] for r in output["reachable"]), default=None),
            max((r["close"] for r in output["reachable"]), default=None),
        ],
    }
