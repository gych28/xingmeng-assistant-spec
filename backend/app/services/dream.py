"""周公解梦编排：校验 → 输入过滤 → 配额/锁 → AI → 输出过滤 → 落库 → SSE。"""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CODE_CONTENT_FORBIDDEN, CODE_SELF_HARM, BizError
from app.core.timeutil import now_utc8
from app.schemas.dream import DreamIn, DreamPayload, validate_dream
from app.services import filters
from app.services import quota as quota_service
from app.services.analysis_common import (
    PreparedGeneration,
    record_filter_hit,
    stream_generation,
)
from app.services.prompts.dream_v1 import build_prompts

RECORD_TYPE = "dream"
SUMMARY_MAX = 30
SUMMARY_ELLIPSIS = "…"


def build_summary(payload: DreamPayload) -> str:
    """摘要：梦境内容前 30 个码点，超出加省略号。"""
    if len(payload.dream) <= SUMMARY_MAX:
        return payload.dream
    return payload.dream[:SUMMARY_MAX] + SUMMARY_ELLIPSIS


async def prepare_dream(db: AsyncSession, *, user_id: int, data: DreamIn) -> PreparedGeneration:
    payload = validate_dream(data)
    now = now_utc8()

    hit = filters.find_input_hit(
        payload.dream,
        payload.dream_time_other,
        payload.occupation,
        payload.recent_state_other,
        payload.focus_other,
    )
    if hit is not None:
        await record_filter_hit(db, user_id=user_id, hit_type=hit, scene=RECORD_TYPE)
        if hit == "self_harm":
            raise BizError(
                CODE_SELF_HARM,
                filters.SELF_HARM_HELP_TEXT,
                422,
                {"helpText": filters.SELF_HARM_HELP_TEXT},
            )
        raise BizError(CODE_CONTENT_FORBIDDEN, filters.FORBIDDEN_MESSAGE, 400)

    usage_date = await quota_service.ensure_allowed(
        db, user_id=user_id, record_type=RECORD_TYPE, now=now
    )
    system_prompt, user_prompt = build_prompts(payload)
    return PreparedGeneration(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        usage_date=usage_date,
        summary=build_summary(payload),
        input_raw=payload.raw,
    )


async def stream_dream(
    *,
    user_id: int,
    prepared: PreparedGeneration,
    request: Request,
) -> AsyncIterator[str]:
    async for event in stream_generation(
        user_id=user_id,
        record_type=RECORD_TYPE,
        prepared=prepared,
        request=request,
    ):
        yield event
