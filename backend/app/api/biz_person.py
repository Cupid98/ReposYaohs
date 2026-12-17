"""体检业务 · 人员档案：建档 / 查询 / 详情 / 更新 / 删除。"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import current_username, mask_id_card, paginate
from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-人员档案"])


class PersonIn(BaseModel):
    name: str
    gender: str | None = None
    birth_date: str | None = None
    id_card_no: str | None = None
    nation: str | None = None
    education: str | None = None
    phone: str | None = None
    address: str | None = None
    region_code: str | None = None
    status: int = 1


def _insert_id(cur, sql: str, params: dict) -> int:
    import oracledb
    var = cur.var(oracledb.NUMBER)
    cur.execute(sql, {**params, "new_id": var})
    return scalar_var(var)


@router.get("/persons")
def list_persons(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    region_code: str | None = None,
    status: int | None = None,
):
    where = "p.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (p.name LIKE :kw OR p.id_card_no LIKE :kw OR p.phone LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if region_code:
        where += " AND p.region_code = :rc"
        params["rc"] = region_code
    if status is not None:
        where += " AND p.status = :st"
        params["st"] = status
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"SELECT COUNT(*) FROM t_biz_person p WHERE {where}",
            f"""SELECT p.id, p.name, p.gender, p.birth_date, p.id_card_no, p.nation, p.education,
                       p.phone, p.address, p.region_code, p.photo_path, p.status,
                       p.first_reg_at, p.last_reg_at, p.created_at
                  FROM t_biz_person p WHERE {where} ORDER BY p.id DESC
                  OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    for r in rows:
        r["id_card_no"] = mask_id_card(r.get("id_card_no"))
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.get("/persons/{person_id}")
def get_person(person_id: int):
    with db_cursor() as cur:
        cur.execute(
            """SELECT * FROM t_biz_person WHERE id = :id AND is_deleted = 0""",
            {"id": person_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("人员不存在或已删除", status=404)
        cols = [d[0].lower() for d in cur.description]
        data = dict(zip(cols, row))
    return ok(data)


@router.post("/persons")
def create_person(body: PersonIn, user: dict = Depends(get_current_user)):
    if body.id_card_no:
        with db_cursor() as cur:
            cur.execute(
                "SELECT id FROM t_biz_person WHERE id_card_no = :c AND is_deleted = 0",
                {"c": body.id_card_no},
            )
            if cur.fetchone():
                raise BizError("该身份证号已建档，请勿重复新增（可直接在登记中检索复用）", status=409)
    with db_cursor() as cur:
        new_id = _insert_id(
            cur,
            """INSERT INTO t_biz_person
               (name, gender, birth_date, id_card_no, nation, education, phone, address,
                region_code, status, created_by, created_at)
               VALUES (:name, :gender, TO_DATE(:birth_date,'YYYY-MM-DD'), :id_card_no, :nation,
                       :education, :phone, :address, :region_code, :status, :op_name, SYSDATE)
               RETURNING id INTO :new_id""",
            {
                "name": body.name, "gender": body.gender, "birth_date": body.birth_date,
                "id_card_no": body.id_card_no, "nation": body.nation, "education": body.education,
                "phone": body.phone, "address": body.address, "region_code": body.region_code,
                "status": body.status, "op_name": current_username(user),
            },
        )
    return ok({"id": new_id}, "建档成功")


@router.put("/persons/{person_id}")
def update_person(person_id: int, body: PersonIn, user: dict = Depends(get_current_user)):
    with db_cursor() as cur:
        cur.execute("SELECT id FROM t_biz_person WHERE id = :id AND is_deleted = 0", {"id": person_id})
        if not cur.fetchone():
            raise BizError("人员不存在或已删除", status=404)
        cur.execute(
            """UPDATE t_biz_person SET name=:name, gender=:gender,
                   birth_date=TO_DATE(:birth_date,'YYYY-MM-DD'), id_card_no=:id_card_no,
                   nation=:nation, education=:education, phone=:phone, address=:address,
                   region_code=:region_code, status=:status,
                   updated_by=:op_name, updated_at=SYSDATE
               WHERE id=:id AND is_deleted=0""",
            {
                "name": body.name, "gender": body.gender, "birth_date": body.birth_date,
                "id_card_no": body.id_card_no, "nation": body.nation, "education": body.education,
                "phone": body.phone, "address": body.address, "region_code": body.region_code,
                "status": body.status, "op_name": current_username(user), "id": person_id,
            },
        )
    return ok(None, "更新成功")


@router.delete("/persons/{person_id}")
def delete_person(person_id: int):
    with db_cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM t_biz_registration WHERE person_id = :p AND is_deleted = 0",
            {"p": person_id},
        )
        if cur.fetchone()[0] > 0:
            raise BizError("该人员已有体检登记记录，不能删除（可停用）", status=400)
        cur.execute(
            "UPDATE t_biz_person SET is_deleted=1, updated_at=SYSDATE WHERE id=:id AND is_deleted=0",
            {"id": person_id},
        )
        if cur.rowcount == 0:
            raise BizError("人员不存在或已删除", status=404)
    return ok(None, "删除成功")
