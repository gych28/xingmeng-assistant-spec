"""pytest 公共配置：测试环境变量、异步客户端、测试数据清理。

测试直接复用 star_dream 库，只创建并清理 pytest_ 前缀账号，
不触碰真实数据（含手工走查数据）。
"""

import base64
import os

# 必须在导入 app 之前设置：测试环境使用 NullPool，并降低哈希成本加快用例
os.environ["APP_ENV"] = "test"
os.environ.setdefault("BCRYPT_ROUNDS", "4")
os.environ.setdefault("ENCRYPTION_KEY", base64.b64encode(b"0" * 32).decode())
# CI 禁止真实调用 AI：置空 Key，任何未 mock 的调用都会快速失败
os.environ.setdefault("DEEPSEEK_API_KEY", "")

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core.database import session_factory
from app.main import app
from app.models.analysis import AnalysisRecord, DailyUsage, FilterHit, GenerationState
from app.models.session import LoginSession
from app.models.user import User

TEST_PREFIX = "pytest_"
API = "/api/v1"


def unique_name() -> str:
    return f"{TEST_PREFIX}{uuid.uuid4().hex[:8]}"


async def cleanup_test_data() -> None:
    async with session_factory() as db:
        result = await db.execute(
            select(User.id).where(User.username.startswith(TEST_PREFIX, autoescape=True))
        )
        user_ids = result.scalars().all()
        if not user_ids:
            return
        # 先删子表，避免外键 RESTRICT 阻止删除测试用户
        await db.execute(delete(FilterHit).where(FilterHit.user_id.in_(user_ids)))
        await db.execute(delete(AnalysisRecord).where(AnalysisRecord.user_id.in_(user_ids)))
        await db.execute(delete(DailyUsage).where(DailyUsage.user_id.in_(user_ids)))
        await db.execute(delete(GenerationState).where(GenerationState.user_id.in_(user_ids)))
        await db.execute(delete(LoginSession).where(LoginSession.user_id.in_(user_ids)))
        await db.execute(delete(User).where(User.id.in_(user_ids)))
        await db.commit()


@pytest.fixture(autouse=True)
async def clean_db():
    await cleanup_test_data()
    yield
    await cleanup_test_data()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def register_user(client, **overrides):
    """注册一个 pytest_ 前缀账号，返回 (响应, 用户名, 邮箱, 密码)。"""
    username = overrides.get("username") or unique_name()
    password = overrides.get("password") or "abc123"
    email = overrides.get("email") or f"{username}@example.com"

    payload = {
        "username": username,
        "password": password,
        "confirmPassword": password,
        "email": email,
        "agreed": True,
    }
    payload.update(overrides)
    if "password" in overrides and "confirmPassword" not in overrides:
        payload["confirmPassword"] = overrides["password"]

    response = await client.post(f"{API}/auth/register", json=payload)
    return response, username, email, password
