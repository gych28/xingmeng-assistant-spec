"""认证业务逻辑：注册、登录、退出。"""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import (
    CODE_ACCOUNT_LOCKED,
    CODE_BAD_CREDENTIALS,
    CODE_EMAIL_EXISTS,
    CODE_INTERNAL,
    CODE_USERNAME_EXISTS,
    BizError,
)
from app.core.security import (
    hash_password,
    hash_token,
    new_token,
    verify_dummy,
    verify_password,
)
from app.core.timeutil import now_utc8
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.schemas.auth import LoginIn, RegisterIn, validate_login, validate_register

MAX_LOGIN_FAILURES = 5
LOCK_MINUTES = 5


@dataclass(frozen=True)
class LoginResult:
    user_id: int
    token: str
    expires_in: int


def _duplicate_error(exc: IntegrityError) -> BizError:
    detail = str(exc.orig) if exc.orig is not None else str(exc)
    if "uk_email" in detail:
        return BizError(CODE_EMAIL_EXISTS, "邮箱已被注册", 409)
    if "uk_username" in detail:
        return BizError(CODE_USERNAME_EXISTS, "用户名已存在", 409)
    return BizError(CODE_INTERNAL, "服务器异常，请稍后重试", 500)


async def register(db: AsyncSession, data: RegisterIn) -> int:
    payload = validate_register(data)

    if await users_repo.get_by_username(db, payload.username) is not None:
        raise BizError(CODE_USERNAME_EXISTS, "用户名已存在", 409)
    if await users_repo.get_by_email(db, payload.email) is not None:
        raise BizError(CODE_EMAIL_EXISTS, "邮箱已被注册", 409)

    now = now_utc8()
    try:
        user = await users_repo.insert(
            db,
            username=payload.username,
            email=payload.email,
            password_hash=hash_password(payload.password),
            agreed_at=now,
            policy_version=settings.policy_version,
            created_at=now,
            updated_at=now,
        )
        await db.commit()
    except IntegrityError as exc:
        # 并发重复注册兜底：唯一索引冲突
        await db.rollback()
        raise _duplicate_error(exc) from exc

    return user.id


async def login(db: AsyncSession, data: LoginIn) -> LoginResult:
    payload = validate_login(data)
    user = await users_repo.get_by_account(db, payload.account)
    now = now_utc8()

    if user is None:
        verify_dummy(payload.password)  # 账号不存在也要付出等量耗时
        raise BizError(CODE_BAD_CREDENTIALS, "用户名或密码错误", 401)

    if user.locked_until is not None and user.locked_until > now:
        raise BizError(CODE_ACCOUNT_LOCKED, "账号已锁定，请 5 分钟后重试", 423)

    if user.locked_until is not None:
        # 锁定已到期：清零后重新计数
        await users_repo.reset_login_failures(db, user.id, now)
        await db.commit()
        user.failed_login_count = 0
        user.locked_until = None

    if not verify_password(payload.password, user.password_hash):
        failed_count = user.failed_login_count + 1
        locked_until = (
            now + timedelta(minutes=LOCK_MINUTES) if failed_count >= MAX_LOGIN_FAILURES else None
        )
        await users_repo.record_login_failure(
            db,
            user_id=user.id,
            failed_count=failed_count,
            locked_until=locked_until,
            now=now,
        )
        await db.commit()
        raise BizError(CODE_BAD_CREDENTIALS, "用户名或密码错误", 401)

    token = new_token()
    expires_in = settings.session_ttl_days * 86400
    await users_repo.reset_login_failures(db, user.id, now)
    await sessions_repo.insert(
        db,
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=now + timedelta(days=settings.session_ttl_days),
        created_at=now,
    )
    await db.commit()

    return LoginResult(user_id=user.id, token=token, expires_in=expires_in)


async def logout(db: AsyncSession, token: str | None) -> None:
    """物理删除会话行；无 Cookie 或令牌无效时同样视为成功（幂等）。"""
    if not token:
        return
    await sessions_repo.delete_by_token_hash(db, hash_token(token))
    await db.commit()
