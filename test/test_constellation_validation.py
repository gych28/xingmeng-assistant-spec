"""星座分析请求字段校验测试。"""

import pytest

from app.core.errors import BizError
from app.schemas.analysis import ConstellationIn, validate_constellation

VALID = {
    "birthDate": "1998-10-01",
    "birthTime": "14:30",
    "birthTimeUnknown": False,
    "birthPlace": "杭州",
    "gender": "female",
    "relationship": "single",
    "occupation": "设计师",
    "focus": ["career", "emotion"],
    "focusOther": "",
}


def make(**overrides) -> ConstellationIn:
    data = dict(VALID)
    data.update(overrides)
    return ConstellationIn(**data)


def field_error(**overrides) -> dict[str, str]:
    with pytest.raises(BizError) as exc:
        validate_constellation(make(**overrides))
    assert exc.value.code == 40001
    assert exc.value.status_code == 400
    return exc.value.data["fields"]


def test_valid_payload_computes_sign_and_trims() -> None:
    payload = validate_constellation(
        make(birthPlace="  杭州  ", occupation="  设计师  ", focusOther="   ")
    )

    assert payload.sun_sign == "天秤座"
    assert payload.birth_place == "杭州"
    assert payload.occupation == "设计师"
    assert payload.birth_date.isoformat() == "1998-10-01"


def test_birth_date_required() -> None:
    assert field_error(birthDate="")["birthDate"] == "请选择出生日期"


def test_birth_year_out_of_range() -> None:
    for value in ("1990-12-31", "2009-01-01"):
        assert field_error(birthDate=value)["birthDate"] == "出生日期需在 1991-2008 年之间"


def test_invalid_birth_date_format() -> None:
    assert field_error(birthDate="1998-02-30")["birthDate"] == "请选择出生日期"


def test_birth_time_unknown_requires_boolean() -> None:
    assert field_error(birthTimeUnknown=None)["birthTime"] == '请选择出生时间，或勾选"不确定"'


def test_birth_time_unknown_must_be_empty() -> None:
    assert (
        field_error(birthTimeUnknown=True, birthTime="14:30")["birthTime"]
        == "出生时间不确定时无需填写出生时间"
    )


def test_birth_time_required_when_known() -> None:
    assert field_error(birthTime="")["birthTime"] == '请选择出生时间，或勾选"不确定"'


@pytest.mark.parametrize("value", ["24:00", "9:30", "12:60", "12:3"])
def test_birth_time_format(value: str) -> None:
    assert field_error(birthTime=value)["birthTime"] == '请选择出生时间，或勾选"不确定"'


def test_unknown_time_is_cleared() -> None:
    payload = validate_constellation(make(birthTimeUnknown=True, birthTime=""))
    assert payload.birth_time == ""
    assert payload.birth_time_unknown is True


def test_birth_place_rules() -> None:
    assert field_error(birthPlace="")["birthPlace"] == "请输入出生地点"
    assert field_error(birthPlace="城" * 21)["birthPlace"] == "出生地点不能超过 20 个字符"
    assert validate_constellation(make(birthPlace="城" * 20)).birth_place == "城" * 20


def test_gender_and_relationship_rules() -> None:
    assert field_error(gender="unknown")["gender"] == "请选择性别"
    assert field_error(relationship="")["relationship"] == "请选择情感状态"


def test_occupation_rules() -> None:
    assert field_error(occupation="")["occupation"] == "请输入职业身份"
    assert field_error(occupation="职" * 21)["occupation"] == "职业身份不能超过 20 个字符"


def test_focus_required() -> None:
    assert field_error(focus=[])["focus"] == "请至少选择一个关注点"


def test_focus_max_three_excluding_other() -> None:
    assert (
        field_error(focus=["personality", "career", "emotion", "wealth"])["focus"]
        == "最多选择 3 个关注点"
    )


def test_focus_other_does_not_take_slot() -> None:
    payload = validate_constellation(
        make(
            focus=["personality", "career", "emotion", "other"],
            focusOther="学业",
        )
    )
    assert payload.focus == ["personality", "career", "emotion", "other"]
    assert payload.focus_other == "学业"

    with pytest.raises(BizError):
        validate_constellation(
            make(
                focus=["personality", "career", "emotion", "wealth", "other"],
                focusOther="学业",
            )
        )


def test_focus_other_required_and_limited() -> None:
    assert field_error(focus=["other"], focusOther="")["focus"] == "请填写关注点内容"
    assert (
        field_error(focus=["other"], focusOther="关" * 21)["focus"]
        == "关注点内容不能超过 20 个字符"
    )


def test_only_other_is_valid() -> None:
    payload = validate_constellation(make(focus=["other"], focusOther="学业"))
    assert payload.focus == ["other"]
    assert payload.focus_other == "学业"


def test_codepoint_length() -> None:
    payload = validate_constellation(make(birthPlace="😀" * 20))
    assert payload.birth_place == "😀" * 20

    assert field_error(birthPlace="😀" * 21)["birthPlace"] == "出生地点不能超过 20 个字符"


def test_multiple_errors_returned_together() -> None:
    fields = field_error(
        birthDate="",
        birthPlace="",
        gender="",
        relationship="",
        occupation="",
        focus=[],
    )

    assert set(fields) == {
        "birthDate",
        "birthPlace",
        "gender",
        "relationship",
        "occupation",
        "focus",
    }
