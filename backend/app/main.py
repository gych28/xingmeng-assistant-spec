"""FastAPI 入口：中间件、异常处理与路由注册。"""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis as analysis_api
from app.api import auth as auth_api
from app.api import health as health_api
from app.api import history as history_api
from app.core.config import settings
from app.core.database import engine
from app.core.errors import (
    BizError,
    biz_error_handler,
    request_id_var,
    unhandled_error_handler,
    validation_error_handler,
)

access_logger = logging.getLogger("app.access")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logging.basicConfig(level=settings.log_level.upper())
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="星梦智能助手 API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_prod else "/docs",
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.add_exception_handler(BizError, biz_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)

        cost_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        access_logger.info(
            "%s %s -> %s %.1fms", request.method, request.url.path, response.status_code, cost_ms
        )
        return response

    app.include_router(auth_api.router, prefix="/api/v1")
    app.include_router(analysis_api.router, prefix="/api/v1")
    app.include_router(history_api.router, prefix="/api/v1")
    app.include_router(health_api.router)
    return app


app = create_app()
