"""密码哈希、会话令牌与 Cookie 下发。"""

import hashlib
import secrets

import bcrypt
from fastapi import Response

from app.core.config import settings

_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    """bcrypt 哈希，cost 取配置值（默认 12）。"""
    raw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=settings.bcrypt_rounds))
    return raw.decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def verify_dummy(password: str) -> None:
    """账号不存在时也执行一次哈希校验，抹平响应时间差。"""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("dummy-password")
    verify_password(password, _dummy_hash)


def new_token() -> str:
    """生成不可猜测的会话令牌（明文只出现在 Cookie 中）。"""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """会话令牌的 SHA-256 十六进制，数据库只存该值。"""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.session_ttl_days * 86400,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


def clear_session_cookie(response: Response) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value="",
        max_age=0,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
