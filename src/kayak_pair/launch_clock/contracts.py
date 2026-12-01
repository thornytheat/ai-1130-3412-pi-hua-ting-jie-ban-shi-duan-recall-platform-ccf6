from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "在开放时段内召回与服务窗口有正时长交集的划手，按重叠时间排序。"
STAGE = "launch_clock"


class PaddlersValueItem(TypedDict):
    available: StrictInt
    guide: StrictStr
    id: StrictStr
    level: StrictInt
    pier: StrictStr
    until: StrictInt


class LaunchClock(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    paddlers: list[PaddlersValueItem]
    start: StrictInt
    end: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            self.start < self.end
            and all(
                x["available"] < x["until"] and x["level"] >= 0 for x in self.paddlers
            )
            and len({x["id"] for x in self.paddlers}) == len(self.paddlers)
        ):
            raise ValueError("入水窗口不合法或划手重复")
        if not (self.start >= 0 and self.end <= 1440):
            raise ValueError("划水预约只接受单日分钟时段")
        if not (all(p["guide"].strip() and p["pier"].strip() for p in self.paddlers)):
            raise ValueError("划手必须指定码头和教练")
        if not (
            all(
                0 <= member["available"] < 1440 and member["until"] <= 1440
                for member in self.paddlers
            )
        ):
            raise ValueError("结伴预约不得跨过营业日")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> LaunchClock:
    try:
        return LaunchClock.model_validate(values)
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
    model = LaunchClock.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
