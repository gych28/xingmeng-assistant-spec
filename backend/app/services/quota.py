"""生成前置检查：60 秒冷却、并发锁、每日次数。"""

from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import CODE_DAILY_LIMIT, CODE_DUPLICATE_SUBMIT, BizError
from app.repositories import quota as quota_repo


async def ensure_allowed(
    db: AsyncSession, *, user_id: int, record_type: str, now: datetime
) -> date:
    """按 API设计 4.1 的顺序执行冷却/锁/次数预检；失败抛 BizError。"""
    state = await quota_repo.get_generation_state(db, user_id=user_id, record_type=record_type)
    if state is not None and quota_repo.in_cooldown(state.last_success_at, now):
        raise BizError(CODE_DUPLICATE_SUBMIT, "请勿重复提交，请稍候", 429)

    acquired = await quota_repo.acquire_lock(db, user_id=user_id, record_type=record_type, now=now)
    await db.commit()
    if not acquired:
        raise BizError(CODE_DUPLICATE_SUBMIT, "请勿重复提交，请稍候", 429)

    usage_date = now.date()
    used = await quota_repo.get_used_count(db, user_id=user_id, usage_date=usage_date)
    if used >= settings.daily_limit:
        await quota_repo.release_lock(db, user_id=user_id, record_type=record_type, now=now)
        await db.commit()
        raise BizError(CODE_DAILY_LIMIT, "今日次数已达上限", 429)

    return usage_date


async def finish_success(
    db: AsyncSession,
    *,
    user_id: int,
    record_type: str,
    usage_date: date,
    now: datetime,
) -> None:
    """成功落库时与记录写入共用同一事务：次数 +1 + 更新冷却时间 + 释放锁。"""
    await quota_repo.increment_used(db, user_id=user_id, usage_date=usage_date, now=now)
    await quota_repo.release_lock(
        db, user_id=user_id, record_type=record_type, now=now, success=True
    )


async def release(db: AsyncSession, *, user_id: int, record_type: str, now: datetime) -> None:
    await quota_repo.release_lock(db, user_id=user_id, record_type=record_type, now=now)
    await db.commit()
