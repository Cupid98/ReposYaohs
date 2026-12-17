"""FastAPI 依赖：当前登录用户解析与权限校验。"""
from fastapi import Depends, Header

from app.core.database import db_cursor
from app.core.exceptions import BizError
from app.core.security import decode_token


def _fetch_user(cur, user_id: int) -> dict | None:
    # 注意：绑定变量名不能用 :uid（UID 是 Oracle 保留字/伪列，会报 ORA-01745）
    cur.execute(
        """SELECT id, username, real_name, dept_id, title, status, avatar
           FROM t_sys_user WHERE id = :user_id AND is_deleted = 0""",
        {"user_id": user_id},
    )
    row = cur.fetchone()
    if not row:
        return None
    cols = [d[0].lower() for d in cur.description]
    user = dict(zip(cols, row))

    cur.execute(
        """SELECT r.id AS role_id, r.role_code, r.role_name, r.data_scope
           FROM t_sys_role r
           JOIN t_sys_user_role ur ON ur.role_id = r.id
           WHERE ur.user_id = :user_id AND r.is_deleted = 0 AND r.status = 1""",
        {"user_id": user_id},
    )
    user["roles"] = [
        dict(zip([d[0].lower() for d in cur.description], r)) for r in cur.fetchall()
    ]

    cur.execute(
        """SELECT DISTINCT p.perm_code
           FROM t_sys_permission p
           JOIN t_sys_role_permission rp ON rp.perm_id = p.id
           JOIN t_sys_user_role ur ON ur.role_id = rp.role_id
           WHERE ur.user_id = :user_id AND p.is_deleted = 0 AND p.status = 1""",
        {"user_id": user_id},
    )
    user["permissions"] = [r[0] for r in cur.fetchall()]
    user["is_admin"] = any(r["role_code"] == "ADMIN" for r in user["roles"])
    return user


def get_current_user(authorization: str | None = Header(None)) -> dict:
    """从 Authorization: Bearer <token> 解析当前用户；失败抛 401。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise BizError("未登录或登录已过期", status=401)
    token = authorization[7:].strip()
    payload = decode_token(token)
    if not payload or not payload.get("uid"):
        raise BizError("登录令牌无效或已过期", status=401)
    with db_cursor() as cur:
        user = _fetch_user(cur, payload["uid"])
    if not user:
        raise BizError("用户不存在或已停用", status=401)
    return user


def require_perm(code: str):
    """接口级权限依赖：管理员放行，否则需拥有指定权限码。"""

    def _dep(user: dict = Depends(get_current_user)) -> dict:
        if user.get("is_admin") or code in user.get("permissions", []):
            return user
        raise BizError(f"无操作权限：{code}", status=403)

    return _dep
