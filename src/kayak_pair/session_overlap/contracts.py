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


POLICY = "对所有候选划手配对，记录水平条件和共同时间筛选前后的差异；有接驳班次时按班次选项给出可执行方案。"


STAGE = "session_overlap"


class WindowValueItem(TypedDict):
    start: StrictInt
    end: StrictInt
    minutes: StrictInt
    service: NotRequired[StrictStr]


class ReachableValueItem(TypedDict):
    available: StrictInt
    channels: list[JsonValue]
    close: StrictInt
    guide: StrictStr
    id: StrictStr
    level: StrictInt
    open: StrictInt
    pier: StrictStr
    until: StrictInt
    needs_seat: NotRequired[StrictBool]
    windows: NotRequired[list[WindowValueItem]]


class SessionOverlap(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    reachable: list[ReachableValueItem]
    minimum_minutes: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.minimum_minutes > 0):
            raise ValueError("共同时间门槛必须大于零")
        if not (len({r["id"] for r in self.reachable}) == len(self.reachable)):
            raise ValueError("组合前须按划手去重")
        if not (all(r["open"] < r["close"] for r in self.reachable)):
            raise ValueError("场地交集必须保留有效下水时段")
        if not (len(self.reachable) <= 400):
            raise ValueError("单次配对人数超过码头受理上限")
        for row in self.reachable:
            for window in row.get("windows", ()):
                if not (window["start"] < window["end"]):
                    raise ValueError("接驳窗口必须有正时长")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> SessionOverlap:
    try:
        return SessionOverlap.model_validate(values)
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
    model = SessionOverlap.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
