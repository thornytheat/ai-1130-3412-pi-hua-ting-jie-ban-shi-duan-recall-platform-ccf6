from collections import Counter

from .contracts import InstructorMix


class SeatLedger:
    """按班次登记剩余座位；停航班次不再接受预订。"""

    def __init__(self, services):
        self.services = {service["id"]: service for service in services}
        self.remaining = {
            service_id: service["seats"]
            for service_id, service in self.services.items()
        }

    def runs(self, service_id):
        return bool(self.services.get(service_id, {}).get("runs", True))

    @staticmethod
    def riders(option):
        return len(set(option.get("riders", ())))

    def fits(self, option):
        service = option.get("service")
        if service is None:
            return True
        return self.runs(service) and self.riders(option) <= self.remaining.get(
            service, 0
        )

    def book(self, option):
        service = option.get("service")
        if service is None:
            return []
        needed = self.riders(option)
        self.remaining[service] -= needed
        return [
            {"service": service, "seat": number} for number in range(1, needed + 1)
        ]


def _options(pair):
    """可执行方案：带 service 的须占接驳座位，不带的是本地直发。"""
    if pair.get("options"):
        return [option for option in pair["options"] if option.get("minutes", 0) > 0]
    return (
        [{"start": pair["start"], "minutes": pair["minutes"]}]
        if pair["minutes"] > 0
        else []
    )


def _needs_seat(pair):
    return any(option.get("service") is not None for option in _options(pair))


def _reachable_runs(pair, ledger):
    return {
        option["service"]
        for option in _options(pair)
        if option.get("service") is not None and ledger.fits(option)
    }


def _priority(pair, ledger):
    """有座的组合优先进艇；都能赶多班时把最紧的班次先让给没后续班次的组合。"""
    members = tuple(pair["members"])
    if not _needs_seat(pair):
        return (1, 0, -pair["minutes"], members)
    return (0, len(_reachable_runs(pair, ledger)), -pair["minutes"], members)


def _choose(pair, ledger):
    """取座位仍有余量的方案；可赶班次按到岸时长降序。"""
    return next(
        (option for option in _options(pair) if ledger.fits(option)), None
    )


def calculate(request: InstructorMix) -> dict:
    guide_limit = request.guide_limit
    boat_limit = request.boat_limit
    ledger = SeatLedger(request.services)
    pending = sorted(
        (pair for pair in request.pairs if pair["eligible"]),
        key=lambda pair: _priority(pair, ledger),
    )
    assigned, overflows = [], []
    used, coaches = set(), Counter()

    while pending:
        pending.sort(key=lambda pair: _priority(pair, ledger))
        pair = pending.pop(0)
        combined = coaches + Counter(pair["guides"])
        plan = _choose(pair, ledger)
        if used & set(pair["members"]):
            reason = "paddler-already-paired"
        elif plan is None:
            reason = "no-ferry-seat"
        elif len(assigned) >= boat_limit:
            reason = "no-boat"
        elif any(count > guide_limit for count in combined.values()):
            reason = "guide-limit"
        else:
            transport = {
                "start": plan["start"],
                "minutes": plan["minutes"],
                "seats": ledger.book(plan),
            }
            if plan.get("service") is not None:
                transport["service"] = plan["service"]
            assigned.append(pair | {"transport": transport})
            used.update(pair["members"])
            coaches = combined
            continue
        overflows.append({"members": pair["members"], "reason": reason})

    for pair in request.pairs:
        if not pair["eligible"]:
            overflows.append({"members": pair["members"], "reason": pair["reason"]})
    overflows.sort(key=lambda row: row["members"])
    return {
        "boat_groups": assigned,
        "overflows": overflows,
        "coach_counts": dict(coaches),
        "seats_remaining": dict(ledger.remaining),
    }


def make_instructor_mix_receipt(request: InstructorMix, output: dict) -> dict:
    if not (len(output["boat_groups"]) <= request.boat_limit):
        raise ValueError("instructor_mix 结果无法与业务输入对账")
    if not (
        all(
            len(set(group["members"])) == 2
            and group["transport"]["minutes"] > 0
            for group in output["boat_groups"]
        )
    ):
        raise ValueError("instructor_mix 成组必须有两人和正时长")
    if not (
        all(
            seat["seat"] <= seats
            for group in output["boat_groups"]
            for seat in group["transport"]["seats"]
            for service_id, seats in (
                (service["id"], service["seats"]) for service in request.services
            )
            if service_id == seat["service"]
        )
    ):
        raise ValueError("instructor_mix 座位不得超过班次容量")
    booked = [
        seat["service"]
        for group in output["boat_groups"]
        for seat in group["transport"]["seats"]
    ]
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
        "waitlisted_without_seat": [
            r["members"] for r in output["overflows"] if r["reason"] == "no-ferry-seat"
        ],
        "boats_accepted": len(output["boat_groups"]),
        "assigned_guide_names": sorted(output["coach_counts"]),
        "seats_booked": {
            service: booked.count(service)
            for service in sorted(set(booked)) if service
        },
        "seats_free_after": output["seats_remaining"],
    }
