"""会话、退出与当前用户测试。"""

from datetime import timedelta

from conftest import API, register_user
from sqlalchemy import select

from app.core.database import session_factory
from app.core.security import hash_token
from app.core.timeutil import now_utc8
from app.models.session import LoginSession
from app.models.user import User


async def login(client, account: str, password: str):
    return await client.post(f"{API}/auth/login", json={"account": account, "password": password})


async def test_me_requires_login(client):
    response = await client.get(f"{API}/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == 40101


async def test_me_returns_current_user_without_email(client):
    _, username, _, password = await register_user(client)
    await login(client, username, password)

    response = await client.get(f"{API}/auth/me")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["username"] == username
    assert isinstance(data["userId"], int)
    assert len(data["createdAt"]) == 16  # YYYY-MM-DD HH:mm
    assert "email" not in data


async def test_logout_invalidates_session_immediately(client):
    _, username, _, password = await register_user(client)
    login_response = await login(client, username, password)
    token = login_response.cookies["sid"]

    response = await client.post(f"{API}/auth/logout")
    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert "Max-Age=0" in response.headers["set-cookie"]

    client.cookies.set("sid", token)
    again = await client.get(f"{API}/auth/me")
    assert again.status_code == 401
    assert again.json()["code"] == 40101

    async with session_factory() as db:
        row = (
            await db.execute(
                select(LoginSession).where(LoginSession.token_hash == hash_token(token))
            )
        ).scalar_one_or_none()
        assert row is None


async def test_logout_is_idempotent(client):
    response = await client.post(f"{API}/auth/logout")
    assert response.status_code == 200
    assert response.json()["code"] == 0

    client.cookies.set("sid", "not-a-real-token")
    response = await client.post(f"{API}/auth/logout")
    assert response.status_code == 200


async def test_expired_session_returns_40102(client):
    _, username, _, _ = await register_user(client)

    token = "expired-token"
    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        db.add(
            LoginSession(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=now_utc8() - timedelta(minutes=1),
                created_at=now_utc8() - timedelta(days=7),
            )
        )
        await db.commit()

    client.cookies.set("sid", token)
    response = await client.get(f"{API}/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == 40102
