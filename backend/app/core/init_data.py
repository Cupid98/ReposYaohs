"""首次启动初始化：确保内置管理员 admin 存在并绑定 ADMIN 角色。

管理员密码取自 settings.admin_default_password（默认 Admin@123），
仅在 admin 不存在时创建；数据库未就绪时跳过并打印警告，不阻塞服务启动。
"""
import oracledb

from app.core.config import settings
from app.core.database import db_cursor
from app.core.db_utils import scalar_var
from app.core.security import hash_password


def ensure_admin() -> None:
    try:
        with db_cursor() as cur:
            cur.execute("SELECT id FROM t_sys_user WHERE username = 'admin' AND is_deleted = 0")
            if cur.fetchone():
                return

            cur.execute("SELECT id FROM t_sys_role WHERE role_code = 'ADMIN' AND is_deleted = 0")
            role_row = cur.fetchone()
            role_id = role_row[0] if role_row else None

            new_id_var = cur.var(oracledb.NUMBER)
            cur.execute(
                """INSERT INTO t_sys_user
                     (username, password_hash, real_name, title, status, created_by, created_at)
                   VALUES ('admin', :pwd, '系统管理员', '系统管理员', 1, 'system', SYSDATE)
                   RETURNING id INTO :new_id""",
                {"pwd": hash_password(settings.admin_default_password), "new_id": new_id_var},
            )
            new_id = scalar_var(new_id_var)

            if role_id:
                cur.execute(
                    "INSERT INTO t_sys_user_role (user_id, role_id, created_at) VALUES (:u, :r, SYSDATE)",
                    {"u": new_id, "r": role_id},
                )
        print(f"[init] 已创建内置管理员 admin（默认密码 {settings.admin_default_password}），请尽快修改。")
    except Exception as exc:  # 数据库未就绪等情况不阻塞启动
        print(f"[init] 管理员初始化跳过：{type(exc).__name__}: {str(exc)[:160]}")
