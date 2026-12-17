"""健康检查：服务存活 + Oracle 连通性。"""
from fastapi import APIRouter

from app.core.config import settings
from app.core.database import ping
from app.core.response import ok

router = APIRouter(tags=["健康检查"])


@router.get("/health")
def health():
    return ok({"app": settings.app_name, "db": ping()})
