"""太阳星座边界测试。"""

from datetime import date

import pytest

from app.utils.zodiac import (
    CAPRICORN,
    get_sun_sign,
)


@pytest.mark.parametrize(
    ("month", "day", "expected"),
    [
        (1, 19, "摩羯座"),
        (1, 20, "水瓶座"),
        (2, 18, "水瓶座"),
        (2, 19, "双鱼座"),
        (2, 29, "双鱼座"),
        (3, 20, "双鱼座"),
        (3, 21, "白羊座"),
        (4, 19, "白羊座"),
        (4, 20, "金牛座"),
        (5, 20, "金牛座"),
        (5, 21, "双子座"),
        (6, 21, "双子座"),
        (6, 22, "巨蟹座"),
        (7, 22, "巨蟹座"),
        (7, 23, "狮子座"),
        (8, 22, "狮子座"),
        (8, 23, "处女座"),
        (9, 22, "处女座"),
        (9, 23, "天秤座"),
        (10, 23, "天秤座"),
        (10, 24, "天蝎座"),
        (11, 22, "天蝎座"),
        (11, 23, "射手座"),
        (12, 21, "射手座"),
        (12, 22, "摩羯座"),
        (12, 31, "摩羯座"),
    ],
)
def test_sun_sign_boundaries(month: int, day: int, expected: str) -> None:
    assert get_sun_sign(date(2000, month, day)) == expected


def test_leap_day_belongs_to_pisces() -> None:
    assert get_sun_sign(date(2000, 2, 29)) == "双鱼座"


def test_capricorn_covers_year_crossover() -> None:
    assert get_sun_sign(date(1991, 1, 1)) == CAPRICORN
    assert get_sun_sign(date(2008, 12, 22)) == CAPRICORN
