"""数据库连接：异步引擎与会话工厂。"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings


class Base(DeclarativeBase):
    """ORM 基类。"""


def _create_engine():
    if settings.app_env.lower() == "test":
        # 测试用例可能在不同事件循环中执行，NullPool 避免连接跨循环复用
        return create_async_engine(settings.database_url, poolclass=NullPool, echo=False)
    return create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=False,
    )


engine = _create_engine()
session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
