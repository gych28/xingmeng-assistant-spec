"""认证请求模型与字段规则校验。

提示文案严格取自：
  需求文档/用户注册需求说明.md
  需求文档/用户登录需求说明.md
"""

import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from app.core.errors import CODE_PARAM_INVALID, BizError

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
PASSWORD_RE = re.compile(r"^[A-Za-z0-9]{6,20}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
EMAIL_MAX = 254


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    username: str | None = None
    password: str | None = None
    confirmPassword: str | None = None
    email: str | None = None
    agreed: bool | None = None


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    account: str | None = None
    password: str | None = None


@dataclass(frozen=True)
class RegisterPayload:
    username: str
    password: str
    email: str


@dataclass(frozen=True)
class LoginPayload:
    account: str
    password: str


def _raise_fields(fields: dict[str, str]) -> None:
    if fields:
        raise BizError(CODE_PARAM_INVALID, "参数校验失败", 400, {"fields": fields})


def validate_register(data: RegisterIn) -> RegisterPayload:
    """按「为空 → 格式」顺序收集全部字段错误，一次返回。"""
    username = (data.username or "").strip()
    password = data.password or ""
    confirm = data.confirmPassword or ""
    email = (data.email or "").strip()
    fields: dict[str, str] = {}

    if not username:
        fields["username"] = "请输入用户名"
    elif not USERNAME_RE.match(username):
        fields["username"] = "用户名需为 3-20 个字符，仅可包含字母、数字、下划线"

    if not password:
        fields["password"] = "请输入密码"
    elif not PASSWORD_RE.match(password):
        fields["password"] = "密码需为 6-20 个字符，仅可包含字母和数字"
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        fields["password"] = "密码需同时包含字母和数字"

    if not confirm:
        fields["confirmPassword"] = "请再次输入密码"
    elif confirm != password:
        fields["confirmPassword"] = "密码不一致，请重新输入"

    if not email:
        fields["email"] = "请输入邮箱"
    elif len(email) > EMAIL_MAX:
        fields["email"] = "邮箱长度不能超过 254 个字符"
    elif not EMAIL_RE.match(email):
        fields["email"] = "邮箱格式不正确"

    if data.agreed is not True:
        fields["agreed"] = "请阅读并同意用户协议与隐私政策"

    _raise_fields(fields)
    return RegisterPayload(username=username, password=password, email=email.lower())


def validate_login(data: LoginIn) -> LoginPayload:
    account = (data.account or "").strip()
    password = data.password or ""
    fields: dict[str, str] = {}

    if not account:
        fields["account"] = "请输入用户名或邮箱"
    if not password:
        fields["password"] = "请输入密码"

    _raise_fields(fields)
    return LoginPayload(account=account, password=password)
