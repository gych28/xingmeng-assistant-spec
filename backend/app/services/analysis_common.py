"""分析生成公共逻辑：SSE 事件、分块、过滤命中与生成流程。"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import session_factory
from app.core.errors import CODE_INTERNAL, CODE_OUTPUT_FILTERED
from app.core.timeutil import now_utc8
from app.repositories import analysis as analysis_repo
from app.repositories import filter_hits as filter_hits_repo
from app.services import ai_client, filters
from app.services import quota as quota_service
from app.utils.crypto import encrypt_text

logger = logging.getLogger(__name__)

HEARTBEAT_SECONDS = 15
AI_ERROR_MESSAGE = "生成失败，请重试"


@dataclass(frozen=True)
class PreparedGeneration:
    """进入生成阶段所需的数据，两类分析共用。"""

    system_prompt: str
    user_prompt: str
    usage_date: date
    summary: str
    input_raw: dict[str, Any]


def sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def error_event(code: int, message: str) -> str:
    return sse("error", {"code": code, "message": message})


def iter_chunks(text: str, max_chars: int) -> list[str]:
    """按行聚合分块，避免把 `## 板块名` 从中间切断。"""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    chunks: list[str] = []
    buffer = ""

    def flush() -> None:
        nonlocal buffer
        if buffer:
            chunks.append(buffer)
            buffer = ""

    for line in normalized.splitlines(keepends=True):
        if len(line) > max_chars:
            flush()
            for start in range(0, len(line), max_chars):
                chunks.append(line[start : start + max_chars])
        elif len(buffer) + len(line) > max_chars:
            flush()
            buffer = line
        else:
            buffer += line
    flush()
    return chunks


async def record_filter_hit(db: AsyncSession, *, user_id: int, hit_type: str, scene: str) -> None:
    """命中审计失败不影响主流程，且绝不记录内容。"""
    try:
        await filter_hits_repo.insert(
            db,
            user_id=user_id,
            hit_type=hit_type,
            scene=scene,
            created_at=now_utc8(),
        )
        await db.commit()
    except Exception:  # noqa: BLE001 - 审计写入失败不应阻断用户
        await db.rollback()
        logger.warning("filter_hits 写入失败 hit_type=%s", hit_type)


async def release_lock_safely(user_id: int, record_type: str) -> None:
    """释放已提交的生成锁；失败时由 90 秒过期兜底。"""
    try:
        async with session_factory() as db:
            await quota_service.release(
                db, user_id=user_id, record_type=record_type, now=now_utc8()
            )
    except Exception:  # noqa: BLE001 - 释放失败不能影响响应
        logger.warning("生成锁释放失败 user_id=%s", user_id)


async def stream_generation(
    *,
    user_id: int,
    record_type: str,
    prepared: PreparedGeneration,
    request: Request,
) -> AsyncIterator[str]:
    """先调用 AI 并过滤，再落库，最后按块推送；两类分析共用。"""
    lock_held = True
    task: asyncio.Task[str] | None = None

    try:
        task = asyncio.create_task(ai_client.generate(prepared.system_prompt, prepared.user_prompt))
        while True:
            done, _ = await asyncio.wait({task}, timeout=HEARTBEAT_SECONDS)
            if done:
                break
            yield ": \n\n"

        text = task.result()

        if await request.is_disconnected():
            logger.info("客户端已断开，丢弃本次生成 type=%s", record_type)
            return

        now = now_utc8()
        if filters.output_blocked(text):
            async with session_factory() as db:
                await record_filter_hit(db, user_id=user_id, hit_type="output", scene=record_type)
            yield error_event(CODE_OUTPUT_FILTERED, AI_ERROR_MESSAGE)
            return

        input_json = json.dumps(prepared.input_raw, ensure_ascii=False)

        async with session_factory() as db:
            try:
                record = await analysis_repo.insert(
                    db,
                    user_id=user_id,
                    record_type=record_type,
                    input_cipher=encrypt_text(input_json),
                    summary_cipher=encrypt_text(prepared.summary),
                    result_cipher=encrypt_text(text),
                    created_at=now,
                )
                await quota_service.finish_success(
                    db,
                    user_id=user_id,
                    record_type=record_type,
                    usage_date=prepared.usage_date,
                    now=now,
                )
                await db.commit()
            except Exception:
                await db.rollback()
                raise

        record_id = record.id
        lock_held = False

        for chunk in iter_chunks(text, settings.sse_chunk_chars):
            if await request.is_disconnected():
                logger.info("客户端已断开，停止推送 type=%s", record_type)
                return
            yield sse("chunk", {"text": chunk})

        yield sse("done", {"recordId": record_id})

    except asyncio.CancelledError:
        if task is not None and not task.done():
            task.cancel()
        raise
    except ai_client.AIError:
        logger.warning("%s AI 调用失败", record_type)
        yield error_event(CODE_INTERNAL, AI_ERROR_MESSAGE)
    except Exception:
        logger.exception("%s 生成异常", record_type)
        yield error_event(CODE_INTERNAL, AI_ERROR_MESSAGE)
    finally:
        if task is not None and not task.done():
            task.cancel()
        if lock_held:
            await release_lock_safely(user_id, record_type)
