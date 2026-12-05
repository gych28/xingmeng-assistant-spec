"""历史记录数据访问：列表、分页与删除。"""

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRecord


def _conditions(user_id: int, record_type: str | None) -> list:
    """所有查询必须带 user_id，禁止跨用户读写。"""
    conditions = [AnalysisRecord.user_id == user_id]
    if record_type is not None:
        conditions.append(AnalysisRecord.type == record_type)
    return conditions


async def count_records(db: AsyncSession, *, user_id: int, record_type: str | None) -> int:
    result = await db.execute(
        select(func.count()).select_from(AnalysisRecord).where(*_conditions(user_id, record_type))
    )
    return int(result.scalar_one())


async def list_records(
    db: AsyncSession,
    *,
    user_id: int,
    record_type: str | None,
    offset: int,
    limit: int,
) -> Sequence[AnalysisRecord]:
    result = await db.execute(
        select(AnalysisRecord)
        .where(*_conditions(user_id, record_type))
        .order_by(AnalysisRecord.created_at.desc(), AnalysisRecord.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return result.scalars().all()


async def delete_one(db: AsyncSession, *, user_id: int, record_id: int) -> int:
    """删除条件同时含 id 与 user_id，避免越权删除。"""
    result = await db.execute(
        delete(AnalysisRecord).where(
            AnalysisRecord.id == record_id,
            AnalysisRecord.user_id == user_id,
        )
    )
    return int(result.rowcount or 0)


async def delete_all(db: AsyncSession, *, user_id: int, record_type: str | None) -> int:
    result = await db.execute(delete(AnalysisRecord).where(*_conditions(user_id, record_type)))
    return int(result.rowcount or 0)
