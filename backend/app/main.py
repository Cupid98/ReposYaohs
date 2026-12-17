"""FastAPI 应用入口。

启动（在 backend 目录）：
    python run.py
或：
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth, base_data, biz_blacklist, biz_cert, biz_exam, biz_import, biz_medical, biz_person, biz_print, biz_reg, biz_stats,
    dashboard, dict, health, icd, system,
)
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import register_exception_handlers
from app.core.init_data import ensure_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时确保内置管理员存在（数据库未就绪则跳过，不阻塞启动）
    ensure_admin()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(dict.router, prefix="/api/dict")
    app.include_router(icd.router, prefix="/api/icd")
    app.include_router(dashboard.router, prefix="/api/dashboard")
    # 系统管理、基础数据、体检业务整组需要登录（auth 内部各端点已单独声明依赖）
    app.include_router(system.router, prefix="/api/system", dependencies=[Depends(get_current_user)])
    app.include_router(base_data.router, prefix="/api/base", dependencies=[Depends(get_current_user)])
    app.include_router(biz_person.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_reg.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_exam.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_import.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_medical.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_stats.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_cert.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_blacklist.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])
    app.include_router(biz_print.router, prefix="/api/biz", dependencies=[Depends(get_current_user)])

    @app.get("/", tags=["根路径"])
    def root():
        return {"name": settings.app_name, "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()
