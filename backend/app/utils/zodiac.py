"""太阳星座推算。

边界完全取自 需求文档/PRD-星座分析.md 第六章：
区间首尾相接，2/29 归双鱼座，边界日不做偏移。
"""

from datetime import date

CAPRICORN = "摩羯座"
AQUARIUS = "水瓶座"
PISCES = "双鱼座"
ARIES = "白羊座"
TAURUS = "金牛座"
GEMINI = "双子座"
CANCER = "巨蟹座"
LEO = "狮子座"
VIRGO = "处女座"
LIBRA = "天秤座"
SCORPIO = "天蝎座"
SAGITTARIUS = "射手座"

# (起始月日, 结束月日, 星座)，按自然年顺序排列
_SIGN_SEGMENTS: tuple[tuple[tuple[int, int], tuple[int, int], str], ...] = (
    ((1, 20), (2, 18), AQUARIUS),
    ((2, 19), (3, 20), PISCES),
    ((3, 21), (4, 19), ARIES),
    ((4, 20), (5, 20), TAURUS),
    ((5, 21), (6, 21), GEMINI),
    ((6, 22), (7, 22), CANCER),
    ((7, 23), (8, 22), LEO),
    ((8, 23), (9, 22), VIRGO),
    ((9, 23), (10, 23), LIBRA),
    ((10, 24), (11, 22), SCORPIO),
    ((11, 23), (12, 21), SAGITTARIUS),
)

SIGN_RANGES: dict[str, str] = {
    CAPRICORN: "12/22-1/19",
    AQUARIUS: "1/20-2/18",
    PISCES: "2/19-3/20",
    ARIES: "3/21-4/19",
    TAURUS: "4/20-5/20",
    GEMINI: "5/21-6/21",
    CANCER: "6/22-7/22",
    LEO: "7/23-8/22",
    VIRGO: "8/23-9/22",
    LIBRA: "9/23-10/23",
    SCORPIO: "10/24-11/22",
    SAGITTARIUS: "11/23-12/21",
}


def get_sun_sign(birth_date: date) -> str:
    """按出生日期返回中文太阳星座；摩羯座覆盖 12/22-1/19 的跨年区间。"""
    month_day = (birth_date.month, birth_date.day)
    for start, end, sign in _SIGN_SEGMENTS:
        if start <= month_day <= end:
            return sign
    return CAPRICORN
