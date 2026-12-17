"""认证：登录、当前用户、菜单权限、登出。"""
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.core.database import db_cursor
from app.core.deps import _fetch_user, get_current_user
from app.core.exceptions import BizError
from app.core.response import ok
from app.core.security import create_token, verify_password

router = APIRouter(prefix="/auth", tags=["认证"])


class LoginIn(BaseModel):
    username: str
    password: str


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else ""


def _write_login_log(cur, user_id, username, ip, status, reason):
    cur.execute(
        """INSERT INTO t_sys_login_log (user_id, username, login_at, ip, status, fail_reason)
           VALUES (:u, :n, SYSDATE, :ip, :s, :r)""",
        {"u": user_id, "n": username, "ip": ip, "s": status, "r": reason},
    )


def _public_user(u: dict) -> dict:
    return {
        "id": u["id"],
        "username": u["username"],
        "real_name": u["real_name"],
        "dept_id": u.get("dept_id"),
        "title": u.get("title"),
        "roles": u.get("roles", []),
        "permissions": u.get("permissions", []),
        "is_admin": u.get("is_admin", False),
    }


@router.post("/login")
def login(body: LoginIn, request: Request):
    username = body.username.strip()
    ip = _client_ip(request)
    with db_cursor() as cur:
        cur.execute(
            """SELECT id, username, password_hash, real_name, dept_id, title, status,
                      fail_count, lock_until
               FROM t_sys_user WHERE username = :u AND is_deleted = 0""",
            {"u": username},
        )
        row = cur.fetchone()
        if not row:
            _write_login_log(cur, None, username, ip, 0, "用户不存在")
            raise BizError("用户名或密码错误", status=401)

        cols = [d[0].lower() for d in cur.description]
        u = dict(zip(cols, row))

        if u["status"] != 1:
            raise BizError("账号已停用，请联系管理员", status=403)
        if u["lock_until"] and u["lock_until"] > datetime.now():
            raise BizError("账号已锁定，请 30 分钟后再试", status=403)

        if not verify_password(body.password, u["password_hash"]):
            fails = (u["fail_count"] or 0) + 1
            if fails >= 5:
                cur.execute(
                    "UPDATE t_sys_user SET fail_count = :f, lock_until = SYSDATE + 30/1440 WHERE id = :id",
                    {"f": fails, "id": u["id"]},
                )
                reason = "连续失败过多，锁定 30 分钟"
            else:
                cur.execute(
                    "UPDATE t_sys_user SET fail_count = :f WHERE id = :id",
                    {"f": fails, "id": u["id"]},
                )
                reason = f"密码错误（第 {fails} 次）"
            _write_login_log(cur, u["id"], username, ip, 0, reason)
            raise BizError("用户名或密码错误", status=401)

        cur.execute(
            "UPDATE t_sys_user SET fail_count = 0, last_login_at = SYSDATE, last_login_ip = :ip WHERE id = :id",
            {"ip": ip, "id": u["id"]},
        )
        _write_login_log(cur, u["id"], username, ip, 1, None)
        user = _fetch_user(cur, u["id"])

    token = create_token({"uid": user["id"], "username": user["username"]})
    return ok({"token": token, "user": _public_user(user)}, "登录成功")


@router.get("/profile")
def profile(user: dict = Depends(get_current_user)):
    return ok(_public_user(user))


@router.get("/menus")
def menus(user: dict = Depends(get_current_user)):
    return ok(
        {
            "permissions": user.get("permissions", []),
            "roles": [r["role_code"] for r in user.get("roles", [])],
            "is_admin": user.get("is_admin", False),
        }
    )


@router.post("/logout")
def logout(user: dict = Depends(get_current_user)):
    return ok(None, "已退出登录")
