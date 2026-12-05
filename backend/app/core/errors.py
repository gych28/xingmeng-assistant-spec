"""业务异常、错误码与统一响应。

错误码与 开发文档/API设计.md 2.6 保持一致。
"""

import logging
from contextvars import ContextVar
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# ---- 业务错误码 ----
CODE_OK = 0
CODE_PARAM_INVALID = 40001
CODE_CONTENT_FORBIDDEN = 40002
CODE_NOT_LOGGED_IN = 40101
CODE_SESSION_EXPIRED = 40102
CODE_BAD_CREDENTIALS = 40103
CODE_NOT_FOUND = 40401
CODE_USERNAME_EXISTS = 40901
CODE_EMAIL_EXISTS = 40902
CODE_SELF_HARM = 42201
CODE_ACCOUNT_LOCKED = 42301
CODE_DUPLICATE_SUBMIT = 42901
CODE_DAILY_LIMIT = 42902
CODE_INTERNAL = 50001
CODE_OUTPUT_FILTERED = 50002

# 请求体字段类型异常时的兜底文案
FIELD_FALLBACK = {
    "account": "请输入用户名或邮箱",
    "username": "请输入用户名",
    "password": "请输入密码",
    "confirmPassword": "请再次输入密码",
    "email": "请输入邮箱",
    "agreed": "请阅读并同意用户协议与隐私政策",
}


class BizError(Exception):
    """业务异常：由全局处理器转换为 {code, message, data}。"""

    def __init__(
        self,
        code: int,
        message: str,
        status_code: int = 400,
        data: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.data = data or {}


def ok(data: dict[str, Any] | None = None) -> dict[str, Any]:
    """成功响应包裹。"""
    return {"code": CODE_OK, "message": "ok", "data": data or {}}


def _json(status_code: int, payload: dict[str, Any]) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=payload)


async def biz_error_handler(_: Request, exc: BizError) -> JSONResponse:
    return _json(
        exc.status_code,
        {"code": exc.code, "message": exc.message, "data": exc.data},
    )


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields: dict[str, str] = {}
    for error in exc.errors():
        # ("body", "username") 取 username；JSON 解析错误 ("body", 1) 归到 body
        field = next(
            (
                str(part)
                for part in reversed(error.get("loc", ()))
                if isinstance(part, str) and part not in ("body", "query", "path")
            ),
            "body",
        )
        fields.setdefault(field, FIELD_FALLBACK.get(field, "参数格式不正确"))
    return _json(
        400,
        {"code": CODE_PARAM_INVALID, "message": "参数校验失败", "data": {"fields": fields}},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # 只记录请求标识与路径，禁止打印请求体、SQL 与堆栈内容到响应
    logger.error(
        "未处理异常 request_id=%s path=%s",
        request_id_var.get(),
        request.url.path,
        exc_info=exc,
    )
    return _json(500, {"code": CODE_INTERNAL, "message": "服务器异常，请稍后重试", "data": {}})
