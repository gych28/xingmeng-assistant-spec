"""DeepSeek 调用封装。

约束：
- 60 秒超时，不自动重试，由用户手动重试；
- 不打印 Prompt、用户输入与模型原始输出；
- 只记录模型名、状态码、耗时与 token 用量。
"""

import logging
import time

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class AIError(Exception):
    """AI 调用失败（配置缺失、超时、上游错误或返回结构异常）。"""


async def generate(system_prompt: str, user_prompt: str) -> str:
    if not settings.deepseek_api_key:
        raise AIError("DEEPSEEK_API_KEY 未配置")

    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": settings.ai_max_tokens,
        "temperature": settings.ai_temperature,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            base_url=settings.deepseek_base_url.rstrip("/"),
            timeout=httpx.Timeout(settings.ai_timeout_seconds, connect=10.0),
        ) as client:
            response = await client.post("/chat/completions", json=payload, headers=headers)
            response.raise_for_status()
            body = response.json()
            content = body["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning(
            "DeepSeek 调用失败 model=%s elapsed=%.1fs",
            settings.deepseek_model,
            time.perf_counter() - started,
        )
        raise AIError("AI 生成失败") from exc

    if not isinstance(content, str) or not content.strip():
        raise AIError("AI 返回内容为空")

    usage = body.get("usage") or {}
    logger.info(
        "DeepSeek 调用成功 model=%s elapsed=%.1fs prompt_tokens=%s completion_tokens=%s",
        settings.deepseek_model,
        time.perf_counter() - started,
        usage.get("prompt_tokens"),
        usage.get("completion_tokens"),
    )
    return content.strip()
