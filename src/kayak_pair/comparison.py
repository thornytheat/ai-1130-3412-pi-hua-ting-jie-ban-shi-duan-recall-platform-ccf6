from .workflow import run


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
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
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
    }
