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


POLICY = "在排序后先为可行组合预订接驳座位，座位到手的才按人数控制教练负荷并占艇位；订不到位只排队，不占艇位。"
STAGE = "instructor_mix"


class ServiceValueItem(TypedDict):
    id: StrictStr
    departs: StrictInt
    arrives: StrictInt
    seats: StrictInt
    to: NotRequired[StrictStr]
    runs: NotRequired[StrictBool]


class OptionsValueItem(TypedDict):
    start: StrictInt
    end: StrictInt
    minutes: StrictInt
    service: NotRequired[StrictStr]
    riders: NotRequired[list[JsonValue]]
    joint: NotRequired[StrictBool]


class PairsValueItem(TypedDict):
    eligible: StrictBool
    guides: list[JsonValue]
    members: list[JsonValue]
    minutes: StrictInt
    reason: StrictStr
    start: StrictInt
    options: NotRequired[list[OptionsValueItem]]


class InstructorMix(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    pairs: list[PairsValueItem]
    guide_limit: StrictInt
    boat_limit: StrictInt
    services: list[ServiceValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.guide_limit >= 1 and self.boat_limit >= 0):
            raise ValueError("带教容量为正，艇位不得负")
        if not (
            all(
                len(p["members"]) == 2 and len(set(p["members"])) == 2
                for p in self.pairs
            )
        ):
            raise ValueError("一条双人艇需要两名不同的划手")
        if not (all(len(p["guides"]) == 2 for p in self.pairs)):
            raise ValueError("记录每位划手对应带教员")
        if not (all(row["minutes"] >= 0 for row in self.pairs)):
            raise ValueError("重排使用的共同训练时长不能为负")
        if not (len({row["id"] for row in self.services}) == len(self.services)):
            raise ValueError("班次编号不得重复")
        if not (
            all(
                0 <= row["departs"] < row["arrives"] <= 1440 and row["seats"] >= 1
                for row in self.services
            )
        ):
            raise ValueError("接驳班次必须为正座位、正航行时长")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> InstructorMix:
    try:
        return InstructorMix.model_validate(values)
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
    model = InstructorMix.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
