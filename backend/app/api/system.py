"""系统管理：科室、用户、角色、操作日志。"""
import oracledb
from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.exceptions import BizError
from app.core.response import ok
from app.core.security import hash_password

router = APIRouter(tags=["系统管理"])


def _insert_id(cur, sql: str, params: dict) -> int:
    new_id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, {**params, "new_id": new_id_var})
    return scalar_var(new_id_var)


# ============================ 科室 ============================
class DeptIn(BaseModel):
    dept_code: str
    dept_name: str
    dept_type: str | None = "CHECK"
    region_code: str | None = None
    leader_id: int | None = None
    sort_no: int = 0
    status: int = 1
    remark: str | None = None


@router.get("/depts")
def list_depts(keyword: str | None = None, status: int | None = None):
    where = "d.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (d.dept_code LIKE :kw OR d.dept_name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if status is not None:
        where += " AND d.status = :st"
        params["st"] = status
    with db_cursor() as cur:
        cur.execute(
            f"""SELECT d.*, u.real_name AS leader_name
                FROM t_sys_dept d LEFT JOIN t_sys_user u ON u.id = d.leader_id
                WHERE {where} ORDER BY d.sort_no, d.id""",
            params,
        )
        return ok(rows_to_dicts(cur, cur.fetchall()))


@router.post("/depts")
def create_dept(body: DeptIn):
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM t_sys_dept WHERE dept_code = :c AND is_deleted = 0", {"c": body.dept_code})
        if cur.fetchone()[0] > 0:
            raise BizError("科室编码已存在", status=409)
        new_id = _insert_id(
            cur,
            """INSERT INTO t_sys_dept (dept_code, dept_name, dept_type, region_code, leader_id,
                                       sort_no, status, remark, created_by, created_at)
               VALUES (:c, :n, :t, :r, :l, :s, :st, :rm, 'admin', SYSDATE) RETURNING id INTO :new_id""",
            {"c": body.dept_code, "n": body.dept_name, "t": body.dept_type, "r": body.region_code,
             "l": body.leader_id, "s": body.sort_no, "st": body.status, "rm": body.remark},
        )
    return ok({"id": new_id}, "新增成功")


@router.put("/depts/{dept_id}")
def update_dept(dept_id: int, body: DeptIn):
    with db_cursor() as cur:
        cur.execute(
            """UPDATE t_sys_dept SET dept_code=:c, dept_name=:n, dept_type=:t, region_code=:r,
                   leader_id=:l, sort_no=:s, status=:st, remark=:rm, updated_by='admin', updated_at=SYSDATE
               WHERE id=:id AND is_deleted=0""",
            {"c": body.dept_code, "n": body.dept_name, "t": body.dept_type, "r": body.region_code,
             "l": body.leader_id, "s": body.sort_no, "st": body.status, "rm": body.remark, "id": dept_id},
        )
        if cur.rowcount == 0:
            raise BizError("科室不存在或已删除", status=404)
    return ok(None, "更新成功")


@router.delete("/depts/{dept_id}")
def delete_dept(dept_id: int):
    with db_cursor() as cur:
        cur.execute("UPDATE t_sys_dept SET is_deleted=1, updated_at=SYSDATE WHERE id=:id AND is_deleted=0", {"id": dept_id})
        if cur.rowcount == 0:
            raise BizError("科室不存在或已删除", status=404)
    return ok(None, "删除成功")


# ============================ 用户 ============================
class UserIn(BaseModel):
    username: str
    password: str | None = None
    real_name: str
    gender: str | None = None
    phone: str | None = None
    dept_id: int | None = None
    title: str | None = None
    status: int = 1
    role_ids: list[int] = []


@router.get("/users")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    dept_id: int | None = None,
    status: int | None = None,
):
    where = "u.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (u.username LIKE :kw OR u.real_name LIKE :kw OR u.phone LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if dept_id is not None:
        where += " AND u.dept_id = :d"
        params["d"] = dept_id
    if status is not None:
        where += " AND u.status = :st"
        params["st"] = status
    with db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM t_sys_user u WHERE {where}", params)
        total = cur.fetchone()[0]
        cur.execute(
            f"""SELECT u.id, u.username, u.real_name, u.gender, u.phone, u.dept_id, d.dept_name,
                       u.title, u.status, u.last_login_at, u.created_at,
                       (SELECT LISTAGG(r.role_name, ',') WITHIN GROUP (ORDER BY r.id)
                          FROM t_sys_user_role ur JOIN t_sys_role r ON r.id = ur.role_id
                         WHERE ur.user_id = u.id) AS role_names,
                       (SELECT LISTAGG(r.role_code, ',') WITHIN GROUP (ORDER BY r.id)
                          FROM t_sys_user_role ur JOIN t_sys_role r ON r.id = ur.role_id
                         WHERE ur.user_id = u.id) AS role_codes
                FROM t_sys_user u LEFT JOIN t_sys_dept d ON d.id = u.dept_id
                WHERE {where} ORDER BY u.id
                OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            {**params, "off": (page - 1) * page_size, "lim": page_size},
        )
        rows = rows_to_dicts(cur, cur.fetchall())
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


def _replace_user_roles(cur, user_id: int, role_ids: list[int]):
    cur.execute("DELETE FROM t_sys_user_role WHERE user_id = :u", {"u": user_id})
    for rid in role_ids:
        cur.execute(
            "INSERT INTO t_sys_user_role (user_id, role_id, created_at) VALUES (:u, :r, SYSDATE)",
            {"u": user_id, "r": rid},
        )


@router.post("/users")
def create_user(body: UserIn):
    if not body.password:
        raise BizError("新增用户必须设置初始密码", status=400)
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM t_sys_user WHERE username = :u AND is_deleted = 0", {"u": body.username})
        if cur.fetchone()[0] > 0:
            raise BizError("登录账号已存在", status=409)
        new_id = _insert_id(
            cur,
            """INSERT INTO t_sys_user (username, password_hash, real_name, gender, phone, dept_id,
                                       title, status, created_by, created_at)
               VALUES (:u, :p, :n, :g, :ph, :d, :t, :st, 'admin', SYSDATE) RETURNING id INTO :new_id""",
            {"u": body.username, "p": hash_password(body.password), "n": body.real_name, "g": body.gender,
             "ph": body.phone, "d": body.dept_id, "t": body.title, "st": body.status},
        )
        _replace_user_roles(cur, new_id, body.role_ids)
    return ok({"id": new_id}, "新增成功")


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserIn):
    with db_cursor() as cur:
        cur.execute("SELECT username FROM t_sys_user WHERE id = :id AND is_deleted = 0", {"id": user_id})
        row = cur.fetchone()
        if not row:
            raise BizError("用户不存在或已删除", status=404)
        if body.password:
            cur.execute(
                """UPDATE t_sys_user SET real_name=:n, gender=:g, phone=:ph, dept_id=:d, title=:t,
                       status=:st, password_hash=:p, updated_by='admin', updated_at=SYSDATE
                   WHERE id=:id""",
                {"n": body.real_name, "g": body.gender, "ph": body.phone, "d": body.dept_id,
                 "t": body.title, "st": body.status, "p": hash_password(body.password), "id": user_id},
            )
        else:
            cur.execute(
                """UPDATE t_sys_user SET real_name=:n, gender=:g, phone=:ph, dept_id=:d, title=:t,
                       status=:st, updated_by='admin', updated_at=SYSDATE
                   WHERE id=:id""",
                {"n": body.real_name, "g": body.gender, "ph": body.phone, "d": body.dept_id,
                 "t": body.title, "st": body.status, "id": user_id},
            )
        _replace_user_roles(cur, user_id, body.role_ids)
    return ok(None, "更新成功")


@router.delete("/users/{user_id}")
def delete_user(user_id: int):
    with db_cursor() as cur:
        cur.execute("SELECT username FROM t_sys_user WHERE id = :id AND is_deleted = 0", {"id": user_id})
        row = cur.fetchone()
        if not row:
            raise BizError("用户不存在或已删除", status=404)
        if row[0] == "admin":
            raise BizError("内置管理员不可删除", status=400)
        cur.execute("UPDATE t_sys_user SET is_deleted=1, updated_at=SYSDATE WHERE id=:id", {"id": user_id})
        cur.execute("DELETE FROM t_sys_user_role WHERE user_id = :u", {"u": user_id})
    return ok(None, "删除成功")


@router.patch("/users/{user_id}/status")
def toggle_user_status(user_id: int, status: int = Query(..., ge=0, le=1)):
    with db_cursor() as cur:
        cur.execute("UPDATE t_sys_user SET status=:s, updated_at=SYSDATE WHERE id=:id AND is_deleted=0",
                    {"s": status, "id": user_id})
        if cur.rowcount == 0:
            raise BizError("用户不存在或已删除", status=404)
    return ok(None, "状态已更新")


# ============================ 角色 ============================
class RoleIn(BaseModel):
    role_code: str
    role_name: str
    data_scope: str = "ALL"
    status: int = 1
    remark: str | None = None


@router.get("/roles")
def list_roles():
    with db_cursor() as cur:
        cur.execute(
            """SELECT r.id, r.role_code, r.role_name, r.data_scope, r.status, r.remark, r.created_at,
                      (SELECT COUNT(*) FROM t_sys_user_role ur WHERE ur.role_id = r.id) AS user_count,
                      (SELECT COUNT(*) FROM t_sys_role_permission rp WHERE rp.role_id = r.id) AS perm_count
               FROM t_sys_role r WHERE r.is_deleted = 0 ORDER BY r.id"""
        )
        return ok(rows_to_dicts(cur, cur.fetchall()))


@router.post("/roles")
def create_role(body: RoleIn):
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM t_sys_role WHERE role_code=:c AND is_deleted=0", {"c": body.role_code})
        if cur.fetchone()[0] > 0:
            raise BizError("角色编码已存在", status=409)
        new_id = _insert_id(
            cur,
            """INSERT INTO t_sys_role (role_code, role_name, data_scope, status, remark, created_by, created_at)
               VALUES (:c, :n, :ds, :st, :rm, 'admin', SYSDATE) RETURNING id INTO :new_id""",
            {"c": body.role_code, "n": body.role_name, "ds": body.data_scope, "st": body.status, "rm": body.remark},
        )
    return ok({"id": new_id}, "新增成功")


@router.put("/roles/{role_id}")
def update_role(role_id: int, body: RoleIn):
    with db_cursor() as cur:
        cur.execute(
            """UPDATE t_sys_role SET role_code=:c, role_name=:n, data_scope=:ds, status=:st, remark=:rm,
                   updated_by='admin', updated_at=SYSDATE WHERE id=:id AND is_deleted=0""",
            {"c": body.role_code, "n": body.role_name, "ds": body.data_scope, "st": body.status,
             "rm": body.remark, "id": role_id},
        )
        if cur.rowcount == 0:
            raise BizError("角色不存在或已删除", status=404)
    return ok(None, "更新成功")


@router.delete("/roles/{role_id}")
def delete_role(role_id: int):
    with db_cursor() as cur:
        cur.execute("SELECT role_code FROM t_sys_role WHERE id=:id AND is_deleted=0", {"id": role_id})
        row = cur.fetchone()
        if not row:
            raise BizError("角色不存在或已删除", status=404)
        if row[0] == "ADMIN":
            raise BizError("内置管理员角色不可删除", status=400)
        cur.execute("UPDATE t_sys_role SET is_deleted=1, updated_at=SYSDATE WHERE id=:id", {"id": role_id})
    return ok(None, "删除成功")


# ============================ 操作日志 ============================
@router.get("/op-logs")
def list_op_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    module: str | None = None,
    username: str | None = None,
):
    where = "1=1"
    params: dict = {}
    if module:
        where += " AND module = :m"
        params["m"] = module
    if username:
        where += " AND username LIKE :u"
        params["u"] = f"%{username}%"
    with db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM t_sys_op_log WHERE {where}", params)
        total = cur.fetchone()[0]
        cur.execute(
            f"""SELECT id, user_id, username, module, action, target_id, ip, created_at
                FROM t_sys_op_log WHERE {where} ORDER BY id DESC
                OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            {**params, "off": (page - 1) * page_size, "lim": page_size},
        )
        rows = rows_to_dicts(cur, cur.fetchall())
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})
