"""分析记录数据访问。"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRecord


async def insert(
    db: AsyncSession,
    *,
    user_id: int,
    record_type: str,
    input_cipher: bytes,
    summary_cipher: bytes,
    result_cipher: bytes,
    created_at: datetime,
) -> AnalysisRecord:
    record = AnalysisRecord(
        user_id=user_id,
        type=record_type,
        input_cipher=input_cipher,
        summary_cipher=summary_cipher,
        result_cipher=result_cipher,
        created_at=created_at,
    )
    db.add(record)
    await db.flush()
    return record


async def get_by_id_for_user(
    db: AsyncSession, *, record_id: int, user_id: int
) -> AnalysisRecord | None:
    """详情查询必须同时带 id 与 user_id，避免越权与存在性泄露。"""
    result = await db.execute(
        select(AnalysisRecord).where(
            AnalysisRecord.id == record_id,
            AnalysisRecord.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()
