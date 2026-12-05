"""敏感命中审计：只记录类型、场景与时间，不记录任何内容。"""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import FilterHit


async def insert(
    db: AsyncSession,
    *,
    user_id: int,
    hit_type: str,
    scene: str,
    created_at: datetime,
) -> None:
    db.add(
        FilterHit(
            user_id=user_id,
            hit_type=hit_type,
            scene=scene,
            created_at=created_at,
        )
    )
