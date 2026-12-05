"""登录接口测试。"""

from datetime import timedelta

from conftest import API, register_user, unique_name
from sqlalchemy import select

from app.core.database import session_factory
from app.core.security import hash_token
from app.core.timeutil import now_utc8
from app.models.session import LoginSession
from app.models.user import User


async def login(client, account: str, password: str):
    return await client.post(f"{API}/auth/login", json={"account": account, "password": password})


async def test_login_success_sets_session_cookie(client):
    _, username, _, password = await register_user(client)

    response = await login(client, username, password)
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 0
    assert isinstance(body["data"]["userId"], int)
    assert body["data"]["expiresIn"] == 604800
    assert "token" not in body["data"]

    set_cookie = response.headers["set-cookie"]
    assert "sid=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "Path=/" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Max-Age=604800" in set_cookie

    token = response.cookies["sid"]
    async with session_factory() as db:
        row = (
            await db.execute(
                select(LoginSession).where(LoginSession.user_id == body["data"]["userId"])
            )
        ).scalar_one()
        assert row.token_hash == hash_token(token)
        assert len(row.token_hash) == 64
        assert row.token_hash != token


async def test_login_by_email_and_case_insensitive(client):
    _, username, email, password = await register_user(client)

    for account in (email, email.upper(), username.upper()):
        response = await login(client, account, password)
        assert response.status_code == 200, account
        assert response.json()["code"] == 0


async def test_login_wrong_password_and_unknown_account_same_response(client):
    _, username, _, _ = await register_user(client)

    wrong = await login(client, username, "wrong123")
    unknown = await login(client, unique_name(), "wrong123")

    for response in (wrong, unknown):
        assert response.status_code == 401
        assert response.json() == {"code": 40103, "message": "用户名或密码错误", "data": {}}


async def test_login_empty_fields(client):
    response = await client.post(f"{API}/auth/login", json={"account": "", "password": ""})

    assert response.status_code == 400
    assert response.json()["data"]["fields"] == {
        "account": "请输入用户名或邮箱",
        "password": "请输入密码",
    }


async def test_login_locks_after_five_failures(client):
    _, username, _, password = await register_user(client)

    for _ in range(5):
        response = await login(client, username, "wrong123")
        assert response.status_code == 401
        assert response.json()["code"] == 40103

    blocked = await login(client, username, password)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == 42301
    assert blocked.json()["message"] == "账号已锁定，请 5 分钟后重试"

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        assert user.failed_login_count == 5
        assert user.locked_until is not None


async def test_login_success_resets_failure_count(client):
    _, username, _, password = await register_user(client)
    for _ in range(4):
        await login(client, username, "wrong123")

    ok_response = await login(client, username, password)
    assert ok_response.status_code == 200

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        assert user.failed_login_count == 0
        assert user.locked_until is None

    # 重新计数：再错 4 次仍不锁定
    for _ in range(4):
        response = await login(client, username, "wrong123")
        assert response.status_code == 401
    assert (await login(client, username, password)).status_code == 200


async def test_login_password_is_case_sensitive(client):
    _, username, _, password = await register_user(client)

    response = await login(client, username, password.upper())

    assert response.status_code == 401
    assert response.json()["code"] == 40103


async def test_login_lock_counter_shared_between_username_and_email(client):
    """用户名与邮箱两种输入形式共用同一失败计数（按账号 ID 统计）。"""
    _, username, email, password = await register_user(client)

    for _ in range(3):
        assert (await login(client, username, "wrong123")).status_code == 401
    for _ in range(2):
        assert (await login(client, email, "wrong123")).status_code == 401

    blocked = await login(client, username, password)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == 42301


async def test_login_after_lock_expires(client):
    _, username, _, password = await register_user(client)

    async with session_factory() as db:
        await db.execute(
            User.__table__.update()
            .where(User.username == username)
            .values(failed_login_count=5, locked_until=now_utc8() - timedelta(seconds=1))
        )
        await db.commit()

    response = await login(client, username, password)
    assert response.status_code == 200

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        assert user.failed_login_count == 0
        assert user.locked_until is None


async def test_login_rejects_unknown_origin(client):
    _, username, _, password = await register_user(client)

    response = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40001


async def test_login_accepts_configured_origin(client):
    _, username, _, password = await register_user(client)

    response = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
        headers={"Origin": "http://127.0.0.1:5173"},
    )

    assert response.status_code == 200
