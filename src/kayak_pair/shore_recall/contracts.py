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


POLICY = "同码头搜索名单和窗口名单保留为独立证据，二者交集用于进入排班候选。"
STAGE = "shore_recall"


class PaddlersValueItem(TypedDict):
    available: StrictInt
    guide: StrictStr
    id: StrictStr
    level: StrictInt
    pier: StrictStr
    until: StrictInt


class TimePoolValueItem(TypedDict):
    close: StrictInt
    id: StrictStr
    minutes: StrictInt
    open: StrictInt


class ShoreRecall(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    paddlers: list[PaddlersValueItem]
    time_pool: list[TimePoolValueItem]
    pier: StrictStr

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
