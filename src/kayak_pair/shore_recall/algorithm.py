from .contracts import ShoreRecall


def calculate(request: ShoreRecall) -> dict:
    paddlers = request.paddlers
    time_pool = request.time_pool
    pier = request.pier
    services = [
        service
        for service in request.services
        if service.get("runs", True) and service.get("to", pier) == pier
    ]
    coords = {t["id"]: t for t in time_pool}

    def is_offsite(paddler):
        # 异地报名以实际到岸时刻 arrives 登记，须自行接驳到出发点
        return "arrives" in paddler

    def options_for(paddler):
        close = min(paddler["until"], coords[paddler["id"]]["close"])
        if is_offsite(paddler):
            ready = paddler["arrives"]
            options = []
            for service in services:
                if service["origin"] != paddler["pier"]:
                    continue
                if service["departs"] < ready or service["arrives"] >= close:
                    continue
                options.append(
                    {
                        "start": service["arrives"],
                        "end": close,
                        "minutes": close - service["arrives"],
                        "service": service["id"],
                        "board_at": service["departs"],
                    }
                )
            return sorted(
                options, key=lambda o: (-o["minutes"], o["start"], o["service"])
            )
        open_at = max(coords[paddler["id"]]["open"], paddler["available"])
        return (
            [{"start": open_at, "end": close, "minutes": close - open_at}]
            if open_at < close
            else []
        )

    matched = {
        p["id"]: p for p in paddlers if p["pier"] == pier or is_offsite(p)
    }
    reachable, pier_only, retimed = [], [], {}
    for key in sorted(matched.keys() & coords.keys()):
        paddler = matched[key]
        options = options_for(paddler)
        if not options:
            pier_only.append(key)
            continue
        offsite = is_offsite(paddler)
        if offsite:
            retimed[key] = {
                "planned": paddler["available"],
                "on_shore": paddler["arrives"],
                "window": [options[0]["start"], max(o["end"] for o in options)],
            }
        reachable.append(
            paddler
            | {
                "open": min(o["start"] for o in options),
                "close": max(o["end"] for o in options),
                "channels": ["pier", "time"] + (["shuttle"] if offsite else []),
                "needs_seat": offsite,
                "windows": options,
            }
        )
    return {
        "reachable": reachable,
        "pier_only": sorted((set(matched) - set(coords)) | set(pier_only)),
        "time_only": sorted(coords.keys() - set(matched)),
        "retimed": retimed,
        "offsite": sorted(p["id"] for p in paddlers if is_offsite(p)),
    }


def make_shore_recall_receipt(request: ShoreRecall, output: dict) -> dict:
    if not (all(len(set(r["channels"])) >= 2 for r in output["reachable"])):
        raise ValueError("shore_recall 结果无法与业务输入对账")
    if not (
        all(
            window["start"] < window["end"]
            for r in output["reachable"]
            for window in r["windows"]
        )
    ):
        raise ValueError("shore_recall 接驳窗口必须有正时长")
    if not (
        all("service" in r["windows"][0] for r in output["reachable"] if r["needs_seat"])
    ):
        raise ValueError("异地划手必须落到具体接驳班次")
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
        "offsite_on_shore": output["retimed"],
        "transfer_options": sum(len(r["windows"]) for r in output["reachable"]),
        "riders_needing_seats": sum(r["needs_seat"] for r in output["reachable"]),
        "unserved_ids": output["pier_only"],
    }
