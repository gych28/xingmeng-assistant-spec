"""注册接口测试。"""

import pytest
from conftest import API, register_user, unique_name
from sqlalchemy import select

from app.core.database import session_factory
from app.models.user import User


async def test_register_success(client):
    response, username, email, password = await register_user(client)

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["message"] == "ok"
    assert isinstance(body["data"]["userId"], int)

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        assert user.email == email.lower()
        assert user.password_hash != password
        assert user.password_hash.startswith("$2")
        assert user.policy_version == "v1.0"
        assert user.agreed_at is not None
        assert user.failed_login_count == 0
        assert user.locked_until is None


async def test_register_trims_input_and_lowercases_email(client):
    username = unique_name()
    response = await client.post(
        f"{API}/auth/register",
        json={
            "username": f"  {username}  ",
            "password": "abc123",
            "confirmPassword": "abc123",
            "email": f"  {username}@Example.COM  ",
            "agreed": True,
        },
    )
    assert response.status_code == 200

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one()
        assert user.email == f"{username}@example.com"


async def test_register_duplicate_username_ignores_case(client):
    _, username, _, _ = await register_user(client)

    response, *_ = await register_user(client, username=username.upper())

    assert response.status_code == 409
    assert response.json()["code"] == 40901
    assert response.json()["message"] == "用户名已存在"


async def test_register_duplicate_email_ignores_case(client):
    _, _, email, _ = await register_user(client)

    response, *_ = await register_user(client, email=email.upper())

    assert response.status_code == 409
    assert response.json()["code"] == 40902
    assert response.json()["message"] == "邮箱已被注册"


async def test_register_empty_fields(client):
    response = await client.post(
        f"{API}/auth/register",
        json={
            "username": "",
            "password": "",
            "confirmPassword": "",
            "email": "",
            "agreed": False,
        },
    )

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == 40001
    assert body["message"] == "参数校验失败"
    assert body["data"]["fields"] == {
        "username": "请输入用户名",
        "password": "请输入密码",
        "confirmPassword": "请再次输入密码",
        "email": "请输入邮箱",
        "agreed": "请阅读并同意用户协议与隐私政策",
    }


async def test_register_missing_fields(client):
    response = await client.post(f"{API}/auth/register", json={})

    assert response.status_code == 400
    fields = response.json()["data"]["fields"]
    assert fields["username"] == "请输入用户名"
    assert fields["password"] == "请输入密码"
    assert fields["agreed"] == "请阅读并同意用户协议与隐私政策"


@pytest.mark.parametrize(
    ("overrides", "field", "message"),
    [
        ({"username": "ab"}, "username", "用户名需为 3-20 个字符，仅可包含字母、数字、下划线"),
        ({"username": "ab-c"}, "username", "用户名需为 3-20 个字符，仅可包含字母、数字、下划线"),
        ({"username": "用户_01"}, "username", "用户名需为 3-20 个字符，仅可包含字母、数字、下划线"),
        ({"password": "abcdef"}, "password", "密码需同时包含字母和数字"),
        ({"password": "123456"}, "password", "密码需同时包含字母和数字"),
        ({"password": "abc 123"}, "password", "密码需为 6-20 个字符，仅可包含字母和数字"),
        ({"password": "abc12"}, "password", "密码需为 6-20 个字符，仅可包含字母和数字"),
        ({"confirmPassword": "abc124"}, "confirmPassword", "密码不一致，请重新输入"),
        ({"email": "abc"}, "email", "邮箱格式不正确"),
        ({"email": f"{'a' * 250}@b.com"}, "email", "邮箱长度不能超过 254 个字符"),
        ({"agreed": False}, "agreed", "请阅读并同意用户协议与隐私政策"),
    ],
)
async def test_register_field_rules(client, overrides, field, message):
    response, *_ = await register_user(client, **overrides)

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == 40001
    assert body["data"]["fields"][field] == message
