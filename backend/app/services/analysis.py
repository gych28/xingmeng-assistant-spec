"""星座分析编排：校验 → 输入过滤 → 配额/锁 → AI → 输出过滤 → 落库 → SSE。"""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CODE_CONTENT_FORBIDDEN, CODE_SELF_HARM, BizError
from app.core.timeutil import now_utc8
from app.schemas.analysis import (
    ConstellationIn,
    ConstellationPayload,
    validate_constellation,
)
from app.services import filters
from app.services import quota as quota_service
from app.services.analysis_common import (
    PreparedGeneration,
    iter_chunks,
    record_filter_hit,
    stream_generation,
)
from app.services.prompts.constellation_v1 import FOCUS_LABELS, build_prompts

RECORD_TYPE = "constellation"

# 供测试与其他模块复用
__all__ = [
    "PreparedGeneration",
    "build_summary",
    "iter_chunks",
    "prepare_constellation",
    "stream_constellation",
]


def build_summary(payload: ConstellationPayload) -> str:
    """摘要格式：星座 · 关注点；多个关注点按选择顺序用 / 分隔。"""
    labels: list[str] = []
    for item in payload.focus:
        if item == "other":
            if payload.focus_other:
                labels.append(payload.focus_other)
        else:
            labels.append(FOCUS_LABELS[item])
    return f"{payload.sun_sign} · {'/'.join(labels)}"


async def prepare_constellation(
    db: AsyncSession, *, user_id: int, data: ConstellationIn
) -> PreparedGeneration:
    payload = validate_constellation(data)
    now = now_utc8()

    hit = filters.find_input_hit(
        payload.birth_place,
        payload.occupation,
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


async def stream_constellation(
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
