from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "生成一艇一单的分组、教练负荷和未成组转派，不把原始召回当作安排；含接驳座位时下水单同时签出班次与座位。"
STAGE = "kayak_assignment"


class SeatsValueItem(TypedDict):
    service: NotRequired[StrictStr]
    seat: StrictInt


class TransportValueItem(TypedDict):
    start: StrictInt
    minutes: StrictInt
    service: NotRequired[StrictStr]
    seats: NotRequired[list[SeatsValueItem]]


class BoatGroupsValueItem(TypedDict):
    eligible: StrictBool
    guides: list[JsonValue]
    members: list[JsonValue]
    minutes: StrictInt
    reason: StrictStr
    start: StrictInt
    transport: NotRequired[TransportValueItem]


class OverflowsValueItem(TypedDict):
    members: list[JsonValue]
    reason: StrictStr


class KayakAssignment(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    boat_groups: list[BoatGroupsValueItem]
    overflows: list[OverflowsValueItem]
    coach_counts: dict[StrictStr, StrictInt]
    pier: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.pier) and all(v > 0 for v in self.coach_counts.values())):
            raise ValueError("教练使用计数须为正")
        if not (
            len({member for pair in self.boat_groups for member in pair["members"]})
            == 2 * len(self.boat_groups)
        ):
            raise ValueError("同一划手不得出现在多个出发小队")
        if not (sum(self.coach_counts.values()) == 2 * len(self.boat_groups)):
            raise ValueError("带教计数须覆盖每个成组划手")
        if not (all(pair["minutes"] > 0 for pair in self.boat_groups)):
            raise ValueError("签发的下水编组必须有正时长")
        if not (
            all(
                "transport" not in pair
                or (
                    pair["transport"]["minutes"] > 0
                    and all(
                        seat["service"].strip() and seat["seat"] >= 1
                        for seat in pair["transport"].get("seats", ())
                    )
                )
                for pair in self.boat_groups
            )
        ):
            raise ValueError("接驳座位必须正班次、正座号")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> KayakAssignment:
    try:
        return KayakAssignment.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = KayakAssignment.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
