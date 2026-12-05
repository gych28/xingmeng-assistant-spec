"""用户表 ORM 模型。"""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    agreed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(20), nullable=False)
    failed_login_count: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
