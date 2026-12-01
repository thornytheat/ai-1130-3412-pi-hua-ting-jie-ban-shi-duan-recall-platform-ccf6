from pydantic import JsonValue

from .launch_clock import service as launch_clock
from .shore_recall import service as shore_recall
from .session_overlap import service as session_overlap
from .instructor_mix import service as instructor_mix
from .kayak_assignment import service as kayak_assignment
from .documents import read_scenario
from .receipt import seal

STAGES = {
    "launch_clock": launch_clock,
    "shore_recall": shore_recall,
    "session_overlap": session_overlap,
    "instructor_mix": instructor_mix,
    "kayak_assignment": kayak_assignment,
}
CASE_FIELDS = set(
    ["boat_limit", "end", "guide_limit", "minimum_minutes", "paddlers", "pier", "start"]
)
OPTIONAL_FIELDS = {"services"}
SHUTTLE_STAGES = {"shore_recall", "session_overlap", "instructor_mix"}


class WorkflowError(ValueError):
    def __init__(self, code, stage=None, fields=None):
        super().__init__(code)
        self.payload = dict(code=code, stage=stage, fields=fields or [])
        self.code = code
        self.fields = self.payload["fields"]


def known_fields():
    return sorted(CASE_FIELDS)


def run(
    values: dict[str, JsonValue], *, stop_at: str | None = None, summary: bool = False
):
    known = CASE_FIELDS
    if difference := sorted(known ^ (values.keys() & known)) + sorted(
        values.keys() - known - OPTIONAL_FIELDS
    ):
        raise WorkflowError(
            "INVALID_DOCUMENT",
            fields=[
                dict(field=k, kind="missing" if k in known else "unexpected")
                for k in difference
            ],
        )
    if stop_at is not None and stop_at not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", stop_at)
    records, document = [], values.copy()
    services = document.pop("services", None) or []
    for stage in STAGES:
        if stage in SHUTTLE_STAGES:
            document["services"] = services
            document["start"] = values["start"]
            document["end"] = values["end"]
        record = probe(stage, document)
        records.append(record)
        document.update(record["data"])
        if stage == stop_at:
            break
    receipt = seal(
        values, records, record["data"], completed=stage == "kayak_assignment"
    )
    return (
        {key: receipt[key] for key in ("result", "receipt_sha256", "completed")}
        if summary
        else receipt
    )


def probe(name, values=None):
    if name not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", name)
    if values is None:
        return run(read_scenario("regular"), stop_at=name)["stages"][-1]
    try:
        return STAGES[name].inspect(values)
    except ValueError as exc:
        raise WorkflowError(
            "STAGE_INPUT_REJECTED", name, getattr(exc, "fields", [])
        ) from exc
