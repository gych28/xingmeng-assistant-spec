"""认证路由：注册 / 登录 / 退出 / 当前用户。"""

from typing import Any

from fastapi import APIRouter, Request, Response

from app.core.config import settings
from app.core.deps import CurrentUserDep, DbSession, OriginChecked
from app.core.errors import ok
from app.core.security import clear_session_cookie, set_session_cookie
from app.core.timeutil import fmt_minute
from app.schemas.auth import LoginIn, RegisterIn
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/register")
async def register(payload: RegisterIn, db: DbSession, _: OriginChecked) -> dict[str, Any]:
    user_id = await auth_service.register(db, payload)
    return ok({"userId": user_id})


@router.post("/login")
async def login(
    payload: LoginIn,
    response: Response,
    db: DbSession,
    _: OriginChecked,
) -> dict[str, Any]:
    result = await auth_service.login(db, payload)
    set_session_cookie(response, result.token)
    return ok({"userId": result.user_id, "expiresIn": result.expires_in})


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: DbSession,
    _: OriginChecked,
) -> dict[str, Any]:
    await auth_service.logout(db, request.cookies.get(settings.cookie_name))
    clear_session_cookie(response)
    return ok()


@router.get("/me")
async def me(user: CurrentUserDep) -> dict[str, Any]:
    return ok(
        {
            "userId": user.id,
            "username": user.username,
            "createdAt": fmt_minute(user.created_at),
        }
    )
