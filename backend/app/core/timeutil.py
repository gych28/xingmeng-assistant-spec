"""时间工具：统一按 UTC+8 存储与展示。"""

from datetime import datetime, timedelta, timezone

UTC8 = timezone(timedelta(hours=8))


def now_utc8() -> datetime:
    """当前 UTC+8 时间，去除时区与微秒，便于写入 MySQL DATETIME。"""
    return datetime.now(UTC8).replace(tzinfo=None, microsecond=0)


def fmt_minute(value: datetime) -> str:
    """对外时间格式：YYYY-MM-DD HH:mm。"""
    return value.strftime("%Y-%m-%d %H:%M")
