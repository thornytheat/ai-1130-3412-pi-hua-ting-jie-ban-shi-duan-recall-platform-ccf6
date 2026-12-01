from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "同码头搜索名单和窗口名单保留为独立证据，二者交集用于进入排班候选；有接驳班次时按到岸时刻重算。"
STAGE = "shore_recall"


class PaddlersValueItem(TypedDict):
    available: StrictInt
    guide: StrictStr
    id: StrictStr
    level: StrictInt
    pier: StrictStr
    until: StrictInt
    arrives: NotRequired[StrictInt]


class TimePoolValueItem(TypedDict):
    close: StrictInt
    id: StrictStr
    minutes: StrictInt
    open: StrictInt


class ServiceValueItem(TypedDict):
    id: StrictStr
    departs: StrictInt
    arrives: StrictInt
    seats: StrictInt
    origin: StrictStr
    to: NotRequired[StrictStr]
    runs: NotRequired[StrictBool]


class ShoreRecall(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    paddlers: list[PaddlersValueItem]
    time_pool: list[TimePoolValueItem]
    pier: StrictStr
    services: list[ServiceValueItem]
    start: StrictInt
    end: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.pier.strip())):
            raise ValueError("必须指定下水点")
        if not (len({t["id"] for t in self.time_pool}) == len(self.time_pool)):
            raise ValueError("同一选手不能提交多个有效时间窗")
        if not (all(t["open"] < t["close"] for t in self.time_pool)):
            raise ValueError("时间候选必须有正时长")
        if not (len({row["id"] for row in self.paddlers}) == len(self.paddlers)):
            raise ValueError("下水点目录以一人一行登记")
        if not (
            all(0 <= row.get("arrives", row["available"]) < 1440 for row in self.paddlers)
        ):
            raise ValueError("到岸时刻必须落在营业日内")
        if not (self.start < self.end):
            raise ValueError("接驳班次必须落在有效营业时段")
        if not (len({row["id"] for row in self.services}) == len(self.services)):
            raise ValueError("班次编号不得重复")
        for service in self.services:
            if not (
                bool(service["id"].strip())
                and bool(service["origin"].strip())
                and bool(service.get("to", self.pier).strip())
                and 0 <= service["departs"] < service["arrives"] <= 1440
                and service["seats"] >= 1
            ):
                raise ValueError("接驳班次必须有始发码头、正座位和正航行时长")
            if not (self.start <= service["departs"] and service["arrives"] <= self.end):
                raise ValueError("接驳班次必须落在开放时段内")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ShoreRecall:
    try:
        return ShoreRecall.model_validate(values)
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
    model = ShoreRecall.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
