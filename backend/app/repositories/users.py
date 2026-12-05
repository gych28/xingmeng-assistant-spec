"""用户表数据访问。"""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_by_id(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_by_username(db: AsyncSession, username: str) -> User | None:
    # 表排序规则为 utf8mb4_0900_ai_ci，比较天然不区分大小写
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    return result.scalar_one_or_none()


async def get_by_account(db: AsyncSession, account: str) -> User | None:
    """含 @ 按邮箱匹配，否则按用户名匹配。"""
    if "@" in account:
        return await get_by_email(db, account)
    return await get_by_username(db, account)


async def insert(
    db: AsyncSession,
    *,
    username: str,
    email: str,
    password_hash: str,
    agreed_at: datetime,
    policy_version: str,
    created_at: datetime,
    updated_at: datetime,
) -> User:
    user = User(
        username=username,
        email=email,
        password_hash=password_hash,
        agreed_at=agreed_at,
        policy_version=policy_version,
        failed_login_count=0,
        locked_until=None,
        created_at=created_at,
        updated_at=updated_at,
    )
    db.add(user)
    await db.flush()
    return user


async def reset_login_failures(db: AsyncSession, user_id: int, now: datetime) -> None:
    await db.execute(
        update(User)
        .where(User.id == user_id)
        .values(failed_login_count=0, locked_until=None, updated_at=now)
    )


async def record_login_failure(
    db: AsyncSession,
    *,
    user_id: int,
    failed_count: int,
    locked_until: datetime | None,
    now: datetime,
) -> None:
    await db.execute(
        update(User)
        .where(User.id == user_id)
        .values(
            failed_login_count=failed_count,
            locked_until=locked_until,
            updated_at=now,
        )
    )
