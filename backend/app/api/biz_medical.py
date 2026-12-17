"""体检业务 · 问诊 / 既往病史 / 家族史 / 职业史记录（P2-4 体检登记增强）。

表：T_BIZ_MEDICAL_RECORD（sql/09_p2_enhance.sql ②）。
- GET    /api/biz/medical-records?reg_id=&person_id=&record_type=
- POST   /api/biz/medical-records
- PUT    /api/biz/medical-records/{id}
- DELETE /api/biz/medical-records/{id}
"""
import oracledb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import current_username
from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-问诊病史"])

RECORD_TYPES = {"HISTORY", "FAMILY", "OCCUPATIONAL", "INQUIRY"}


class MedicalIn(BaseModel):
    reg_id: int
    person_id: int | None = None
    record_type: str = "HISTORY"
    content: str | None = None
    doctor_id: int | None = None


class MedicalUpdate(BaseModel):
    record_type: str | None = None
    content: str | None = None
    doctor_id: int | None = None


@router.get("/medical-records")
def list_medical_records(
    reg_id: int | None = None,
    person_id: int | None = None,
    record_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    user: dict = Depends(get_current_user),
):
    where = "m.is_deleted = 0"
    params: dict = {}
    if reg_id:
        where += " AND m.reg_id = :rid"
        params["rid"] = reg_id
    if person_id:
        where += " AND m.person_id = :pid"
        params["pid"] = person_id
    if record_type:
        where += " AND m.record_type = :rt"
        params["rt"] = record_type
    with db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM t_biz_medical_record m WHERE {where}", params)
        total = cur.fetchone()[0]
        cur.execute(
            f"""SELECT m.id, m.reg_id, m.person_id, m.record_type, m.content, m.doctor_id,
                       m.created_by, m.created_at, m.updated_by, m.updated_at,
                       u.real_name AS doctor_name, r.reg_no, p.name AS person_name
                  FROM t_biz_medical_record m
                  LEFT JOIN t_sys_user u ON u.id = m.doctor_id
                  LEFT JOIN t_biz_registration r ON r.id = m.reg_id
                  LEFT JOIN t_biz_person p ON p.id = m.person_id
                 WHERE {where}
                 ORDER BY m.record_type, m.id DESC
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            {**params, "off": (page - 1) * page_size, "lim": page_size},
        )
        rows = rows_to_dicts(cur, cur.fetchall())
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.post("/medical-records")
def create_medical_record(body: MedicalIn, user: dict = Depends(get_current_user)):
    if body.record_type not in RECORD_TYPES:
        raise BizError("非法记录类型，应为 HISTORY/FAMILY/OCCUPATIONAL/INQUIRY", status=400)
    content = (body.content or "").strip()
    if not content:
        raise BizError("请填写记录内容", status=400)
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            "SELECT person_id FROM t_biz_registration WHERE id = :id AND is_deleted = 0",
            {"id": body.reg_id},
        )
        reg = cur.fetchone()
        if not reg:
            raise BizError("登记单不存在或已删除", status=404)
        person_id = body.person_id or reg[0]
        new_id_var = cur.var(oracledb.NUMBER)
        cur.execute(
            """INSERT INTO t_biz_medical_record
               (reg_id, person_id, record_type, content, doctor_id, created_by, created_at)
               VALUES (:rid, :pid, :rt, :content, :doc, :op, SYSDATE)
               RETURNING id INTO :new_id""",
            {
                "rid": body.reg_id,
                "pid": person_id,
                "rt": body.record_type,
                "content": content,
                "doc": body.doctor_id or user.get("id"),
                "op": username,
                "new_id": new_id_var,
            },
        )
        new_id = scalar_var(new_id_var)
    return ok({"id": new_id}, "问诊记录已保存")


@router.put("/medical-records/{record_id}")
def update_medical_record(record_id: int, body: MedicalUpdate, user: dict = Depends(get_current_user)):
    if body.record_type is not None and body.record_type not in RECORD_TYPES:
        raise BizError("非法记录类型", status=400)
    data = {
        k: v
        for k, v in {
            "record_type": body.record_type,
            "content": body.content,
            "doctor_id": body.doctor_id,
        }.items()
        if v is not None
    }
    if not data:
        raise BizError("无更新字段", status=400)
    if "content" in data:
        data["content"] = data["content"].strip()
        if not data["content"]:
            raise BizError("记录内容不能为空", status=400)
    set_sql = ", ".join(f"{c} = :{c}" for c in data)
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            f"UPDATE t_biz_medical_record SET {set_sql}, updated_by = :op, updated_at = SYSDATE "
            f"WHERE id = :id AND is_deleted = 0",
            {**data, "op": username, "id": record_id},
        )
        if cur.rowcount == 0:
            raise BizError("记录不存在或已删除", status=404)
    return ok(None, "更新成功")


@router.delete("/medical-records/{record_id}")
def delete_medical_record(record_id: int, user: dict = Depends(get_current_user)):
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            "UPDATE t_biz_medical_record SET is_deleted = 1, updated_by = :op, updated_at = SYSDATE "
            "WHERE id = :id AND is_deleted = 0",
            {"op": username, "id": record_id},
        )
        if cur.rowcount == 0:
            raise BizError("记录不存在或已删除", status=404)
    return ok(None, "删除成功")
