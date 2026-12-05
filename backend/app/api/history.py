"""历史记录接口：列表、详情、删除与清空。"""

from typing import Any

from fastapi import APIRouter, Query

from app.core.deps import CurrentUserDep, DbSession, OriginChecked
from app.core.errors import ok
from app.services import history as history_service

router = APIRouter(prefix="/history", tags=["历史记录"])


@router.get("")
async def list_history(
    db: DbSession,
    user: CurrentUserDep,
    record_type: str = Query("all", alias="type"),
    page: int = Query(1),
    page_size: int = Query(10, alias="pageSize"),
) -> dict[str, Any]:
    # pageSize 固定 10，服务端忽略传入值
    del page_size
    return ok(
        await history_service.list_history(db, user_id=user.id, type_value=record_type, page=page)
    )


@router.get("/{record_id}")
async def get_detail(record_id: int, db: DbSession, user: CurrentUserDep) -> dict[str, Any]:
    return ok(await history_service.get_detail(db, user_id=user.id, record_id=record_id))


@router.delete("")
async def clear_history(
    db: DbSession,
    user: CurrentUserDep,
    _: OriginChecked,
    record_type: str = Query("all", alias="type"),
) -> dict[str, Any]:
    return ok(await history_service.clear_history(db, user_id=user.id, type_value=record_type))


@router.delete("/{record_id}")
async def delete_record(
    record_id: int, db: DbSession, user: CurrentUserDep, _: OriginChecked
) -> dict[str, Any]:
    return ok(await history_service.delete_record(db, user_id=user.id, record_id=record_id))
