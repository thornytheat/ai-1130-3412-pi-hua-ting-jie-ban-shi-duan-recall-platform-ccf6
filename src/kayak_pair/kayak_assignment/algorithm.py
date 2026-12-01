from .contracts import KayakAssignment


def calculate(request: KayakAssignment) -> dict:
    boat_groups = request.boat_groups
    overflows = request.overflows
    coach_counts = request.coach_counts
    pier = request.pier
    confirmed = []
    for number, pair in enumerate(boat_groups, 1):
        transport = pair.get("transport")
        start = transport["start"] if transport else pair["start"]
        duration = transport["minutes"] if transport else pair["minutes"]
        crew = {
            "boat": f"{pier}-{number:02d}",
            "members": pair["members"],
            "start": start,
            "duration": duration,
        }
        if transport is not None:
            crew["transport"] = transport
            crew["seats"] = transport.get("seats", [])
            crew["put_in"] = transport["start"]
        confirmed.append(crew)
    return {
        "decision": "confirm-crews" if confirmed else "return-waitlist",
        "reason": "paired-with-capacity" if confirmed else "no-confirmed-crew",
        "handoff": {
            "pier": pier,
            "launch_list": confirmed,
            "hold_pairs": overflows,
            "coaches": coach_counts,
        },
    }


def make_kayak_assignment_receipt(request: KayakAssignment, output: dict) -> dict:
    if not (
        (output["decision"] == "confirm-crews")
        == bool(output["handoff"]["launch_list"])
    ):
        raise ValueError("kayak_assignment 结果无法与业务输入对账")
    if not (
        all(
            all(seat["service"] for seat in crew.get("seats", ()))
            for crew in output["handoff"]["launch_list"]
        )
    ):
        raise ValueError("下水单接驳座位必须指向具体班次")
    return {
        "members": sum(len(pair["members"]) for pair in request.boat_groups),
        "boat_numbers": [row["boat"] for row in output["handoff"]["launch_list"]],
        "returning_time_by_boat": {
            r["boat"]: r["start"] + r["duration"]
            for r in output["handoff"]["launch_list"]
        },
        "queue_cases": len(request.overflows),
        "total_guide_cover": sum(request.coach_counts.values()),
        "assigned_pier": request.pier,
        "earliest_push_off": min(
            (row["start"] for row in output["handoff"]["launch_list"]), default=None
        ),
        "seats_on_launch_list": {
            crew["boat"]: [
                {"service": seat["service"], "seat": seat["seat"]}
                for seat in crew.get("seats", ())
            ]
            for crew in output["handoff"]["launch_list"]
            if crew.get("seats")
        },
        "waitlisted_parties": [
            pair["members"]
            for pair in output["handoff"]["hold_pairs"]
            if pair["reason"] == "no-ferry-seat"
        ],
    }
