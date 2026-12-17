"""Oracle 连接池（python-oracledb thin 模式，无需本机 Oracle 客户端）。

连接池采用懒加载：服务启动时不强制建连，数据库未 OPEN 也能启动，
首次访问或健康检查时才创建池并返回清晰错误。
"""
import threading
from contextlib import contextmanager

import oracledb

from app.core.config import settings

_pool: oracledb.ConnectionPool | None = None
_lock = threading.Lock()


def get_pool() -> oracledb.ConnectionPool:
    global _pool
    if _pool is None:
        with _lock:
            if _pool is None:
                _pool = oracledb.create_pool(
                    user=settings.oracle_user,
                    password=settings.oracle_password,
                    dsn=settings.oracle_dsn,
                    min=settings.oracle_pool_min,
                    max=settings.oracle_pool_max,
                    increment=1,
                    getmode=oracledb.POOL_GETMODE_WAIT,
                )
    return _pool


@contextmanager
def db_cursor():
    """获取池连接与游标；正常退出提交，异常回滚，最终归还连接。"""
    conn = get_pool().acquire()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()  # 池连接 close 即归还


def ping() -> dict:
    """只读连通性检查，供 /api/health 使用。"""
    try:
        with db_cursor() as cur:
            cur.execute("SELECT 1 FROM DUAL")
            cur.fetchone()
        return {"ok": True, "dsn": settings.oracle_dsn, "user": settings.oracle_user}
    except Exception as exc:  # 不抛出，返回结构化状态
        return {
            "ok": False,
            "dsn": settings.oracle_dsn,
            "user": settings.oracle_user,
            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
        }
