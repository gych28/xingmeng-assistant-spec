"""历史记录业务逻辑：列表、详情、删除与清空。"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CODE_NOT_FOUND, CODE_PARAM_INVALID, BizError
from app.core.timeutil import fmt_minute
from app.models.analysis import AnalysisRecord
from app.repositories import analysis as analysis_repo
from app.repositories import history as history_repo
from app.utils.crypto import decrypt_text

PAGE_SIZE = 10
TYPE_LABELS = {"constellation": "星座分析", "dream": "周公解梦"}
VALID_FILTERS = {"all", "constellation", "dream"}


def _resolve_type(type_value: str) -> str | None:
    """all 返回 None 表示不过滤；非法值按参数错误处理。"""
    if type_value not in VALID_FILTERS:
        raise BizError(
            CODE_PARAM_INVALID,
            "参数校验失败",
            400,
            {"fields": {"type": "参数格式不正确"}},
        )
    return None if type_value == "all" else type_value


def _not_found() -> BizError:
    return BizError(CODE_NOT_FOUND, "记录不存在或无权查看", 404)


def _list_item(record: AnalysisRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "type": record.type,
        "typeLabel": TYPE_LABELS.get(record.type, record.type),
        "summary": decrypt_text(record.summary_cipher),
        "createdAt": fmt_minute(record.created_at),
    }


async def list_history(
    db: AsyncSession, *, user_id: int, type_value: str, page: int
) -> dict[str, Any]:
    """pageSize 固定 10，忽略客户端传入值；非法页码按 1。"""
    record_type = _resolve_type(type_value)
    current = max(page, 1)
    total = await history_repo.count_records(db, user_id=user_id, record_type=record_type)
    records = await history_repo.list_records(
        db,
        user_id=user_id,
        record_type=record_type,
        offset=(current - 1) * PAGE_SIZE,
        limit=PAGE_SIZE,
    )
    return {
        "total": total,
        "page": current,
        "pageSize": PAGE_SIZE,
        "items": [_list_item(record) for record in records],
    }


async def get_detail(db: AsyncSession, *, user_id: int, record_id: int) -> dict[str, Any]:
    record = await analysis_repo.get_by_id_for_user(db, record_id=record_id, user_id=user_id)
    if record is None:
        raise _not_found()
    return {
        "id": record.id,
        "type": record.type,
        "typeLabel": TYPE_LABELS.get(record.type, record.type),
        "summary": decrypt_text(record.summary_cipher),
        "createdAt": fmt_minute(record.created_at),
        "resultText": decrypt_text(record.result_cipher),
    }


async def delete_record(db: AsyncSession, *, user_id: int, record_id: int) -> dict[str, Any]:
    deleted = await history_repo.delete_one(db, user_id=user_id, record_id=record_id)
    if deleted == 0:
        raise _not_found()
    await db.commit()
    return {"deleted": deleted}


async def clear_history(db: AsyncSession, *, user_id: int, type_value: str) -> dict[str, Any]:
    record_type = _resolve_type(type_value)
    deleted = await history_repo.delete_all(db, user_id=user_id, record_type=record_type)
    await db.commit()
    return {"deleted": deleted}
