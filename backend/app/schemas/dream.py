"""周公解梦请求模型与字段规则校验。"""

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import CODE_PARAM_INVALID, BizError

DREAM_MIN = 10
DREAM_MAX = 500
OCCUPATION_MAX = 20
TIME_OTHER_MAX = 10
OTHER_MAX = 20
MULTI_MAX_EXCLUDING_OTHER = 2

GENDERS = {"male", "female"}
AGE_RANGES = {"18-25", "26-35", "36-45", "46-55", "56+"}
DREAM_TIMES = {"last_night", "days_2_3", "within_week", "long_ago", "other"}
RECENT_STATES = {"stressed", "happy", "anxious", "tired", "calm", "other"}
FOCUS_VALUES = {"career", "emotion", "health", "other"}


class DreamIn(BaseModel):
    """请求体使用 camelCase；所有字段允许为空，由业务校验统一收集错误。"""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    dream: str | None = None
    dream_time: str | None = Field(default=None, alias="dreamTime")
    dream_time_other: str | None = Field(default=None, alias="dreamTimeOther")
    gender: str | None = None
    age_range: str | None = Field(default=None, alias="ageRange")
    occupation: str | None = None
    recent_state: list[str] | None = Field(default=None, alias="recentState")
    recent_state_other: str | None = Field(default=None, alias="recentStateOther")
    focus: list[str] | None = None
    focus_other: str | None = Field(default=None, alias="focusOther")
    adult_confirmed: bool | None = Field(default=None, alias="adultConfirmed")


@dataclass(frozen=True)
class DreamPayload:
    dream: str
    dream_time: str
    dream_time_other: str
    gender: str
    age_range: str
    occupation: str
    recent_state: list[str]
    recent_state_other: str
    focus: list[str]
    focus_other: str
    adult_confirmed: bool

    @property
    def raw(self) -> dict[str, Any]:
        """保存到 input_cipher 的规范化输入。"""
        return {
            "dream": self.dream,
            "dreamTime": self.dream_time,
            "dreamTimeOther": self.dream_time_other,
            "gender": self.gender,
            "ageRange": self.age_range,
            "occupation": self.occupation,
            "recentState": self.recent_state,
            "recentStateOther": self.recent_state_other,
            "focus": self.focus,
            "focusOther": self.focus_other,
            "adultConfirmed": self.adult_confirmed,
        }


def _raise_fields(fields: dict[str, str]) -> None:
    if fields:
        raise BizError(CODE_PARAM_INVALID, "参数校验失败", 400, {"fields": fields})


def _unique(items: list[str] | None) -> list[str]:
    return list(dict.fromkeys(items or []))


def validate_dream(data: DreamIn) -> DreamPayload:
    """按前端字段名收集全部错误，一次返回。"""
    fields: dict[str, str] = {}

    # 梦境内容
    dream = (data.dream or "").strip()
    if not dream:
        fields["dream"] = "请描述你的梦境"
    elif len(dream) < DREAM_MIN:
        fields["dream"] = f"梦境内容至少 {DREAM_MIN} 个字符"
    elif len(dream) > DREAM_MAX:
        fields["dream"] = f"梦境内容不能超过 {DREAM_MAX} 个字符"

    # 做梦时间
    dream_time = (data.dream_time or "").strip()
    dream_time_other = ""
    if dream_time not in DREAM_TIMES:
        fields["dreamTime"] = "请选择做梦时间"
    elif dream_time == "other":
        dream_time_other = (data.dream_time_other or "").strip()
        if not dream_time_other:
            fields["dreamTime"] = "请填写具体时间"
        elif len(dream_time_other) > TIME_OTHER_MAX:
            fields["dreamTime"] = f"时间描述不能超过 {TIME_OTHER_MAX} 个字符"

    # 性别与年龄
    gender = (data.gender or "").strip()
    if gender not in GENDERS:
        fields["gender"] = "请选择性别"

    age_range = (data.age_range or "").strip()
    if age_range not in AGE_RANGES:
        fields["ageRange"] = "请选择年龄段"

    # 职业
    occupation = (data.occupation or "").strip()
    if not occupation:
        fields["occupation"] = "请输入职业"
    elif len(occupation) > OCCUPATION_MAX:
        fields["occupation"] = f"职业不能超过 {OCCUPATION_MAX} 个字符"

    # 近期状态
    recent_state = _unique(data.recent_state)
    recent_state_other = ""
    if not recent_state:
        fields["recentState"] = "请选择近期状态"
    elif not set(recent_state).issubset(RECENT_STATES):
        fields["recentState"] = "近期状态不合法"
    else:
        non_other = [item for item in recent_state if item != "other"]
        if len(non_other) > MULTI_MAX_EXCLUDING_OTHER:
            fields["recentState"] = f"近期状态最多选择 {MULTI_MAX_EXCLUDING_OTHER} 个"
        elif "other" in recent_state:
            recent_state_other = (data.recent_state_other or "").strip()
            if not recent_state_other:
                fields["recentState"] = "请填写状态内容"
            elif len(recent_state_other) > OTHER_MAX:
                fields["recentState"] = f"状态内容不能超过 {OTHER_MAX} 个字符"

    # 解梦关注点
    focus = _unique(data.focus)
    focus_other = ""
    if not focus:
        fields["focus"] = "请至少选择一个关注点"
    elif not set(focus).issubset(FOCUS_VALUES):
        fields["focus"] = "关注点不合法"
    else:
        non_other = [item for item in focus if item != "other"]
        if len(non_other) > MULTI_MAX_EXCLUDING_OTHER:
            fields["focus"] = f"关注点最多选择 {MULTI_MAX_EXCLUDING_OTHER} 个"
        elif "other" in focus:
            focus_other = (data.focus_other or "").strip()
            if not focus_other:
                fields["focus"] = "请填写关注点内容"
            elif len(focus_other) > OTHER_MAX:
                fields["focus"] = f"关注点内容不能超过 {OTHER_MAX} 个字符"

    # 年龄确认
    if data.adult_confirmed is not True:
        fields["adultConfirmed"] = "请确认已满 18 周岁"

    _raise_fields(fields)

    return DreamPayload(
        dream=dream,
        dream_time=dream_time,
        dream_time_other=dream_time_other,
        gender=gender,
        age_range=age_range,
        occupation=occupation,
        recent_state=recent_state,
        recent_state_other=recent_state_other,
        focus=focus,
        focus_other=focus_other,
        adult_confirmed=True,
    )
