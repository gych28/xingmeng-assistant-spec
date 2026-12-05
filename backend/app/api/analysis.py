"""分析接口：星座分析、周公解梦（SSE）。"""

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.core.deps import CurrentUserDep, DbSession, OriginChecked
from app.schemas.analysis import ConstellationIn
from app.schemas.dream import DreamIn
from app.services import analysis as analysis_service
from app.services import dream as dream_service

router = APIRouter(prefix="/analysis", tags=["分析"])

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


@router.post("/constellation")
async def constellation(
    payload: ConstellationIn,
    request: Request,
    db: DbSession,
    user: CurrentUserDep,
    _: OriginChecked,
):
    # 第 1-5 步在建立 SSE 流之前完成，失败返回 JSON
    prepared = await analysis_service.prepare_constellation(db, user_id=user.id, data=payload)
    await db.close()

    return StreamingResponse(
        analysis_service.stream_constellation(
            user_id=user.id,
            prepared=prepared,
            request=request,
        ),
        media_type="text/event-stream; charset=utf-8",
        headers=SSE_HEADERS,
    )


@router.post("/dream")
async def dream(
    payload: DreamIn,
    request: Request,
    db: DbSession,
    user: CurrentUserDep,
    _: OriginChecked,
):
    # 第 1-5 步在建立 SSE 流之前完成，失败返回 JSON
    prepared = await dream_service.prepare_dream(db, user_id=user.id, data=payload)
    await db.close()

    return StreamingResponse(
        dream_service.stream_dream(
            user_id=user.id,
            prepared=prepared,
            request=request,
        ),
        media_type="text/event-stream; charset=utf-8",
        headers=SSE_HEADERS,
    )
