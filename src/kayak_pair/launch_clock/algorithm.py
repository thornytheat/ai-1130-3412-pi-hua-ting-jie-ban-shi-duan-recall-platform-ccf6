from .contracts import LaunchClock


def calculate(request: LaunchClock) -> dict:
    paddlers = request.paddlers
    start = request.start
    end = request.end
    rows = []
    for paddler in paddlers:
        opening = max(start, paddler["available"])
        closing = min(end, paddler["until"])
        if opening < closing:
            rows.append(
                {
                    "id": paddler["id"],
                    "open": opening,
                    "close": closing,
                    "minutes": closing - opening,
                }
            )
    return {"time_pool": sorted(rows, key=lambda r: (-r["minutes"], r["id"]))}


def make_launch_clock_receipt(request: LaunchClock, output: dict) -> dict:
    if not (all(x["minutes"] > 0 for x in output["time_pool"])):
        raise ValueError("launch_clock 结果无法与业务输入对账")
    return {
        "overlaps": len(output["time_pool"]),
        "launch_earliest_minute": request.start,
        "launch_latest_minute": request.end,
        "earliest_candidate_start": min(
            (r["open"] for r in output["time_pool"]), default=None
        ),
        "late_arrival_ids": sorted(
            person["id"]
            for person in request.paddlers
            if person["available"] >= request.end
        ),
        "overlap_minutes_by_paddler": {
            row["id"]: row["minutes"] for row in output["time_pool"]
        },
        "best_availability": max(
            (r["minutes"] for r in output["time_pool"]), default=0
        ),
    }
