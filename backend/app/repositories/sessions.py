"""会话表数据访问。"""

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import LoginSession


async def insert(
    db: AsyncSession,
    *,
    user_id: int,
    token_hash: str,
    expires_at: datetime,
    created_at: datetime,
) -> None:
    db.add(
        LoginSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            created_at=created_at,
        )
    )


async def get_by_token_hash(db: AsyncSession, token_hash: str) -> LoginSession | None:
    result = await db.execute(select(LoginSession).where(LoginSession.token_hash == token_hash))
    return result.scalar_one_or_none()


async def delete_by_token_hash(db: AsyncSession, token_hash: str) -> None:
    await db.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash))
