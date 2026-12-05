"""周公解梦字段校验测试：长度边界、码点计数、联动与多选上限。"""

import pytest

from app.core.errors import BizError
from app.schemas.dream import DREAM_MAX, DREAM_MIN, DreamIn, validate_dream

VALID = {
    "dream": "我梦见自己在一片很长的走廊里奔跑，两边的门都关着，怎么也找不到出口，心里很着急。",
    "dreamTime": "last_night",
    "dreamTimeOther": "",
    "gender": "female",
    "ageRange": "26-35",
    "occupation": "设计师",
    "recentState": ["stressed"],
    "recentStateOther": "",
    "focus": ["career"],
    "focusOther": "",
    "adultConfirmed": True,
}


def validate(**overrides):
    return validate_dream(DreamIn(**{**VALID, **overrides}))


def error_fields(**overrides) -> dict[str, str]:
    with pytest.raises(BizError) as exc:
        validate(**overrides)
    assert exc.value.code == 40001
    return exc.value.data["fields"]


def test_valid_payload_normalized() -> None:
    payload = validate(dream="  我梦见自己在大海边散步  ")

    assert payload.dream == "我梦见自己在大海边散步"
    assert payload.dream_time == "last_night"
    assert payload.recent_state == ["stressed"]
    assert payload.focus == ["career"]
    assert payload.adult_confirmed is True


def test_dream_min_boundary() -> None:
    payload = validate(dream="梦" * DREAM_MIN)

    assert len(payload.dream) == DREAM_MIN


def test_dream_too_short() -> None:
    fields = error_fields(dream="梦" * (DREAM_MIN - 1))

    assert fields["dream"] == f"梦境内容至少 {DREAM_MIN} 个字符"


def test_dream_max_boundary() -> None:
    payload = validate(dream="梦" * DREAM_MAX)

    assert len(payload.dream) == DREAM_MAX


def test_dream_too_long() -> None:
    fields = error_fields(dream="梦" * (DREAM_MAX + 1))

    assert fields["dream"] == f"梦境内容不能超过 {DREAM_MAX} 个字符"


def test_emoji_counts_by_codepoint() -> None:
    # 10 个 emoji 在 UTF-16 下是 20，但按 Unicode 码点应为 10，允许提交
    payload = validate(dream="😀" * DREAM_MIN)

    assert len(payload.dream) == DREAM_MIN


def test_blank_dream_rejected() -> None:
    fields = error_fields(dream="   ")

    assert fields["dream"] == "请描述你的梦境"


def test_dream_time_invalid() -> None:
    fields = error_fields(dreamTime="yesterday")

    assert fields["dreamTime"] == "请选择做梦时间"


def test_time_other_requires_text() -> None:
    fields = error_fields(dreamTime="other", dreamTimeOther="  ")

    assert fields["dreamTime"] == "请填写具体时间"


def test_time_other_max_length() -> None:
    fields = error_fields(dreamTime="other", dreamTimeOther="昨" * 11)

    assert fields["dreamTime"] == "时间描述不能超过 10 个字符"


def test_time_other_ignored_when_not_other() -> None:
    payload = validate(dreamTime="last_night", dreamTimeOther="无关内容")

    assert payload.dream_time_other == ""


def test_gender_and_age_range_invalid() -> None:
    fields = error_fields(gender="unknown", ageRange="60+")

    assert fields["gender"] == "请选择性别"
    assert fields["ageRange"] == "请选择年龄段"


def test_occupation_rules() -> None:
    assert error_fields(occupation=" ")["occupation"] == "请输入职业"
    assert error_fields(occupation="职" * 21)["occupation"] == "职业不能超过 20 个字符"


def test_recent_state_rules() -> None:
    assert error_fields(recentState=[])["recentState"] == "请选择近期状态"
    assert error_fields(recentState=["unknown"])["recentState"] == "近期状态不合法"
    fields = error_fields(recentState=["stressed", "happy", "anxious"])
    assert fields["recentState"] == "近期状态最多选择 2 个"


def test_recent_state_other_requires_text() -> None:
    fields = error_fields(recentState=["stressed", "other"], recentStateOther="")

    assert fields["recentState"] == "请填写状态内容"


def test_focus_rules() -> None:
    assert error_fields(focus=[])["focus"] == "请至少选择一个关注点"
    assert error_fields(focus=["unknown"])["focus"] == "关注点不合法"
    fields = error_fields(focus=["career", "emotion", "health"])
    assert fields["focus"] == "关注点最多选择 2 个"


def test_focus_other_requires_text() -> None:
    fields = error_fields(focus=["career", "other"], focusOther="")

    assert fields["focus"] == "请填写关注点内容"


def test_other_does_not_count_toward_limit() -> None:
    payload = validate(
        recentState=["stressed", "happy", "other"],
        recentStateOther="连续加班",
        focus=["career", "emotion", "other"],
        focusOther="要不要换工作",
    )

    assert payload.recent_state == ["stressed", "happy", "other"]
    assert payload.recent_state_other == "连续加班"
    assert payload.focus_other == "要不要换工作"


def test_duplicate_options_are_deduplicated() -> None:
    payload = validate(
        recentState=["stressed", "stressed", "happy"],
        focus=["career", "career", "emotion", "other"],
        focusOther="要不要换工作",
    )

    assert payload.recent_state == ["stressed", "happy"]
    assert payload.focus == ["career", "emotion", "other"]


def test_adult_confirm_required() -> None:
    assert error_fields(adultConfirmed=False)["adultConfirmed"] == "请确认已满 18 周岁"
    assert error_fields(adultConfirmed=None)["adultConfirmed"] == "请确认已满 18 周岁"


def test_collects_multiple_field_errors() -> None:
    fields = error_fields(dream="太短", occupation="", adultConfirmed=False)

    assert set(fields) == {"dream", "occupation", "adultConfirmed"}


def test_raw_uses_camel_case_and_normalized_other() -> None:
    payload = validate(
        dreamTime="other",
        dreamTimeOther="昨天傍晚",
        recentState=["stressed", "other"],
        recentStateOther="连续加班",
        focus=["career", "other"],
        focusOther="要不要换工作",
    )
    raw = payload.raw

    assert raw["dreamTime"] == "other"
    assert raw["dreamTimeOther"] == "昨天傍晚"
    assert raw["recentState"] == ["stressed", "other"]
    assert raw["recentStateOther"] == "连续加班"
    assert raw["focusOther"] == "要不要换工作"
    assert raw["adultConfirmed"] is True
