"""星座分析请求模型与字段规则校验。"""

import re
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import CODE_PARAM_INVALID, BizError
from app.utils.zodiac import get_sun_sign

BIRTH_YEAR_MIN = 1991
BIRTH_YEAR_MAX = 2008
BIRTH_PLACE_MAX = 20
OCCUPATION_MAX = 20
FOCUS_OTHER_MAX = 20
FOCUS_MAX_EXCLUDING_OTHER = 3

GENDERS = {"male", "female"}
RELATIONSHIPS = {"single", "in_relationship", "married"}
FOCUS_VALUES = {"personality", "career", "emotion", "wealth", "health", "other"}

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ConstellationIn(BaseModel):
    """请求体使用 camelCase；所有字段允许为空，由业务校验统一收集错误。"""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    birth_date: str | None = Field(default=None, alias="birthDate")
    birth_time: str | None = Field(default=None, alias="birthTime")
    birth_time_unknown: bool | None = Field(default=None, alias="birthTimeUnknown")
    birth_place: str | None = Field(default=None, alias="birthPlace")
    gender: str | None = None
    relationship: str | None = None
    occupation: str | None = None
    focus: list[str] | None = None
    focus_other: str | None = Field(default=None, alias="focusOther")


@dataclass(frozen=True)
class ConstellationPayload:
    birth_date: date
    birth_time: str
    birth_time_unknown: bool
    birth_place: str
    gender: str
    relationship: str
    occupation: str
    focus: list[str]
    focus_other: str
    sun_sign: str

    @property
    def raw(self) -> dict[str, object]:
        """保存到 input_cipher 的规范化输入。"""
        return {
            "birthDate": self.birth_date.isoformat(),
            "birthTime": self.birth_time,
            "birthTimeUnknown": self.birth_time_unknown,
            "birthPlace": self.birth_place,
            "gender": self.gender,
            "relationship": self.relationship,
            "occupation": self.occupation,
            "focus": self.focus,
            "focusOther": self.focus_other,
        }


def _raise_fields(fields: dict[str, str]) -> None:
    if fields:
        raise BizError(CODE_PARAM_INVALID, "参数校验失败", 400, {"fields": fields})


def validate_constellation(data: ConstellationIn) -> ConstellationPayload:
    """按前端字段名收集全部错误，一次返回。"""
    fields: dict[str, str] = {}

    # 出生日期
    parsed_date: date | None = None
    raw_date = (data.birth_date or "").strip()
    if not raw_date:
        fields["birthDate"] = "请选择出生日期"
    else:
        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError:
            fields["birthDate"] = "请选择出生日期"
        else:
            if not BIRTH_YEAR_MIN <= parsed_date.year <= BIRTH_YEAR_MAX:
                fields["birthDate"] = "出生日期需在 1991-2008 年之间"
                parsed_date = None

    # 出生时间
    unknown = data.birth_time_unknown
    birth_time = ""
    if unknown is None:
        fields["birthTime"] = '请选择出生时间，或勾选"不确定"'
    elif unknown is True:
        if (data.birth_time or "").strip():
            fields["birthTime"] = "出生时间不确定时无需填写出生时间"
    else:
        birth_time = (data.birth_time or "").strip()
        if not birth_time or not TIME_RE.match(birth_time):
            fields["birthTime"] = '请选择出生时间，或勾选"不确定"'

    # 出生地点
    birth_place = (data.birth_place or "").strip()
    if not birth_place:
        fields["birthPlace"] = "请输入出生地点"
    elif len(birth_place) > BIRTH_PLACE_MAX:
        fields["birthPlace"] = "出生地点不能超过 20 个字符"

    # 性别
    gender = (data.gender or "").strip()
    if gender not in GENDERS:
        fields["gender"] = "请选择性别"

    # 情感状态
    relationship = (data.relationship or "").strip()
    if relationship not in RELATIONSHIPS:
        fields["relationship"] = "请选择情感状态"

    # 职业身份
    occupation = (data.occupation or "").strip()
    if not occupation:
        fields["occupation"] = "请输入职业身份"
    elif len(occupation) > OCCUPATION_MAX:
        fields["occupation"] = "职业身份不能超过 20 个字符"

    # 关注点
    focus = list(dict.fromkeys(data.focus or []))
    focus_other = ""
    if not focus:
        fields["focus"] = "请至少选择一个关注点"
    elif not set(focus).issubset(FOCUS_VALUES):
        fields["focus"] = "关注点不合法"
    else:
        non_other = [item for item in focus if item != "other"]
        if len(non_other) > FOCUS_MAX_EXCLUDING_OTHER:
            fields["focus"] = "最多选择 3 个关注点"
        elif "other" in focus:
            focus_other = (data.focus_other or "").strip()
            if not focus_other:
                fields["focus"] = "请填写关注点内容"
            elif len(focus_other) > FOCUS_OTHER_MAX:
                fields["focus"] = "关注点内容不能超过 20 个字符"

    _raise_fields(fields)

    assert parsed_date is not None and unknown is not None
    return ConstellationPayload(
        birth_date=parsed_date,
        birth_time=birth_time,
        birth_time_unknown=unknown,
        birth_place=birth_place,
        gender=gender,
        relationship=relationship,
        occupation=occupation,
        focus=focus,
        focus_other=focus_other,
        sun_sign=get_sun_sign(parsed_date),
    )
