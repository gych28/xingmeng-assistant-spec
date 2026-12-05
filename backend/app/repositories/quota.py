"""每日次数、生成锁与 60 秒冷却的数据访问。"""

from datetime import date, datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.analysis import DailyUsage, GenerationState


async def get_used_count(db: AsyncSession, *, user_id: int, usage_date: date) -> int:
    result = await db.execute(
        select(DailyUsage.used_count).where(
            DailyUsage.user_id == user_id,
            DailyUsage.usage_date == usage_date,
        )
    )
    value = result.scalar_one_or_none()
    return int(value or 0)


async def increment_used(
    db: AsyncSession, *, user_id: int, usage_date: date, now: datetime
) -> None:
    """原子 upsert，禁止先查后写。"""
    stmt = mysql_insert(DailyUsage).values(
        user_id=user_id,
        usage_date=usage_date,
        used_count=1,
        created_at=now,
        updated_at=now,
    )
    stmt = stmt.on_duplicate_key_update(
        used_count=DailyUsage.__table__.c.used_count + 1,
        updated_at=now,
    )
    await db.execute(stmt)


async def get_generation_state(
    db: AsyncSession, *, user_id: int, record_type: str
) -> GenerationState | None:
    result = await db.execute(
        select(GenerationState).where(
            GenerationState.user_id == user_id,
            GenerationState.type == record_type,
        )
    )
    return result.scalar_one_or_none()


def in_cooldown(last_success_at: datetime | None, now: datetime) -> bool:
    if last_success_at is None:
        return False
    return now - last_success_at < timedelta(seconds=settings.cooldown_seconds)


async def acquire_lock(db: AsyncSession, *, user_id: int, record_type: str, now: datetime) -> bool:
    """抢占「用户 + 类型」生成锁；锁必须落库，进程内字典在多实例下无效。"""
    expire_at = now + timedelta(seconds=settings.generation_lock_seconds)

    result = await db.execute(
        update(GenerationState)
        .where(
            GenerationState.user_id == user_id,
            GenerationState.type == record_type,
            or_(
                GenerationState.locked_until.is_(None),
                GenerationState.locked_until < now,
            ),
        )
        .values(locked_until=expire_at, updated_at=now)
    )
    if result.rowcount == 1:
        return True

    insert_stmt = (
        mysql_insert(GenerationState)
        .prefix_with("IGNORE")
        .values(
            user_id=user_id,
            type=record_type,
            locked_until=expire_at,
            last_success_at=None,
            updated_at=now,
        )
    )
    inserted = await db.execute(insert_stmt)
    if inserted.rowcount == 1:
        return True

    # 并发下可能刚被其他请求插入空闲行，再尝试一次抢占
    result = await db.execute(
        update(GenerationState)
        .where(
            GenerationState.user_id == user_id,
            GenerationState.type == record_type,
            or_(
                GenerationState.locked_until.is_(None),
                GenerationState.locked_until < now,
            ),
        )
        .values(locked_until=expire_at, updated_at=now)
    )
    return result.rowcount == 1


async def release_lock(
    db: AsyncSession,
    *,
    user_id: int,
    record_type: str,
    now: datetime,
    success: bool = False,
) -> None:
    values: dict[str, object] = {"locked_until": None, "updated_at": now}
    if success:
        values["last_success_at"] = now
    await db.execute(
        update(GenerationState)
        .where(
            GenerationState.user_id == user_id,
            GenerationState.type == record_type,
        )
        .values(**values)
    )
