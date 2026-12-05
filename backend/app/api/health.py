"""运维探活接口。"""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.deps import DbSession
from app.core.errors import ok

logger = logging.getLogger(__name__)

router = APIRouter(tags=["运维"])


@router.get("/health")
async def health(db: DbSession):
    try:
        await db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - 探活必须吞掉所有数据库异常
        logger.warning("健康检查：数据库连接失败")
        return JSONResponse(
            status_code=503,
            content={
                "code": 50001,
                "message": "service unavailable",
                "data": {"status": "degraded", "db": "error"},
            },
        )
    return ok({"status": "ok", "db": "ok"})
