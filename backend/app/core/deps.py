"""依赖注入：数据库会话、当前登录用户、Origin 校验。"""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import session_factory
from app.core.errors import (
    CODE_NOT_LOGGED_IN,
    CODE_PARAM_INVALID,
    CODE_SESSION_EXPIRED,
    BizError,
)
from app.core.security import hash_token
from app.core.timeutil import now_utc8
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as db:
        yield db


DbSession = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class CurrentUser:
    id: int
    username: str
    created_at: datetime


async def get_current_user(request: Request, db: DbSession) -> CurrentUser:
    """身份只来自 HttpOnly Cookie，不接受请求参数中的 user_id。"""
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise BizError(CODE_NOT_LOGGED_IN, "未登录或凭证无效", 401)

    row = await sessions_repo.get_by_token_hash(db, hash_token(token))
    if row is None:
        raise BizError(CODE_NOT_LOGGED_IN, "未登录或凭证无效", 401)
    if row.expires_at <= now_utc8():
        raise BizError(CODE_SESSION_EXPIRED, "登录已过期，请重新登录", 401)

    user = await users_repo.get_by_id(db, row.user_id)
    if user is None:
        raise BizError(CODE_NOT_LOGGED_IN, "未登录或凭证无效", 401)

    return CurrentUser(id=user.id, username=user.username, created_at=user.created_at)


async def verify_origin(request: Request) -> None:
    """写接口的跨站来源校验；无 Origin 的脚本请求放行。"""
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origin_list:
        raise BizError(CODE_PARAM_INVALID, "请求来源不合法", 403)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
OriginChecked = Annotated[None, Depends(verify_origin)]
