from .workflow import run


def _booked_services(handoff):
    booked = {}
    for crew in handoff["launch_list"]:
        services = {
            seat["service"]
            for seat in crew.get("seats", ())
            if seat.get("service")
        }
        booked[crew["boat"]] = services
    return booked


def _revoked(before_handoff, amendment):
    """旧单占座的班次在修订单里停航（或已不存在）时，旧单失效。"""
    services = {
        service["id"]: service.get("runs", True)
        for service in amendment.get("services") or []
    }
    revoked = []
    for crew in before_handoff["launch_list"]:
        stopped = sorted(
            seat["service"]
            for seat in crew.get("seats", ())
            if seat.get("service") and not services.get(seat["service"], False)
        )
        if stopped:
            revoked.append(
                {
                    "boat": crew["boat"],
                    "members": crew["members"],
                    "services": stopped,
                    "reason": "service-cancelled",
                    "dock_clearance": "refuse-release",
                }
            )
    return revoked


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    revoked = _revoked(before["handoff"], amendment)
    action = business_action(before, after, revoked)
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        invalidated_orders=revoked,
        action=action,
    )


def business_action(before, after, revoked=()):
    acknowledged = {crew["boat"]: crew for crew in before["handoff"]["launch_list"]}
    forecast = {crew["boat"]: crew for crew in after["handoff"]["launch_list"]}
    moves = []
    for boat in sorted(acknowledged.keys() | forecast.keys()):
        if acknowledged.get(boat) != forecast.get(boat):
            moves.append(
                {
                    "boat": boat,
                    "cancel": acknowledged.get(boat),
                    "confirm": forecast.get(boat),
                }
            )
    return {
        "dock_changes": moves,
        "pier": after["handoff"]["pier"],
        "waiting_parties": after["handoff"]["hold_pairs"],
        "supervision": after["handoff"]["coaches"],
        "dock_refusal": [
            {"boat": order["boat"], "reason": order["reason"]} for order in revoked
        ],
    }
