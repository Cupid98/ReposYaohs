"""ICD-10 疾病编码：章分类树 + 疾病编码分页查询与 CRUD。"""
import oracledb
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["疾病编码"])


class DiseaseIn(BaseModel):
    icd_code: str = Field(..., max_length=50)
    icd_name: str = Field(..., max_length=500)
    pinyin_code: str | None = None
    query_code: str | None = None
    category_code: str | None = None
    parent_code: str | None = None
    sort_no: int = 0
    is_enabled: int = 1


@router.get("/categories")
def list_categories():
    sql = """
      SELECT c.category_code, c.category_name, c.sort_no,
             (SELECT COUNT(*) FROM t_icd_disease d
               WHERE d.category_code = c.category_code AND d.is_deleted = 0) AS disease_count
      FROM t_icd_category c
      WHERE c.is_deleted = 0
      ORDER BY c.sort_no, c.category_code
    """
    try:
        with db_cursor() as cur:
            cur.execute(sql)
            return ok(rows_to_dicts(cur, cur.fetchall()))
    except Exception as exc:
        raise BizError(f"疾病分类查询失败：{exc}", status=503)


@router.get("/diseases")
def list_diseases(
    category_code: str | None = None,
    keyword: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
):
    offset = (page - 1) * page_size
    where = "d.is_deleted = 0"
    params: dict = {}
    if category_code:
        where += " AND d.category_code = :cat"
        params["cat"] = category_code
    if keyword:
        where += (
            " AND (d.icd_code LIKE :kw OR d.icd_name LIKE :kw "
            "OR d.pinyin_code LIKE :kw OR d.query_code LIKE :kw)"
        )
        params["kw"] = f"%{keyword}%"

    count_sql = f"SELECT COUNT(*) FROM t_icd_disease d WHERE {where}"
    data_sql = f"""
      SELECT d.id, d.icd_code, d.icd_name, d.pinyin_code, d.query_code,
             d.category_code, d.parent_code, d.sort_no, d.is_enabled, d.created_at
      FROM t_icd_disease d
      WHERE {where}
      ORDER BY d.category_code, d.sort_no, d.icd_code
      OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """
    try:
        with db_cursor() as cur:
            cur.execute(count_sql, params)
            total = cur.fetchone()[0]
            cur.execute(data_sql, {**params, "off": offset, "lim": page_size})
            rows = rows_to_dicts(cur, cur.fetchall())
        return ok({"list": rows, "total": total, "page": page, "page_size": page_size})
    except Exception as exc:
        raise BizError(f"疾病编码查询失败：{exc}", status=503)


@router.post("/diseases")
def create_disease(body: DiseaseIn):
    sql = """
      INSERT INTO t_icd_disease
        (icd_code, icd_name, pinyin_code, query_code, category_code,
         parent_code, sort_no, is_enabled, created_by, created_at)
      VALUES
        (:code, :name, :py, :qc, :cat, :parent, :sn, :en, 'admin', SYSDATE)
      RETURNING id INTO :new_id
    """
    params = {
        "code": body.icd_code, "name": body.icd_name, "py": body.pinyin_code,
        "qc": body.query_code, "cat": body.category_code, "parent": body.parent_code,
        "sn": body.sort_no, "en": body.is_enabled,
    }
    try:
        with db_cursor() as cur:
            new_id_var = cur.var(oracledb.NUMBER)
            params["new_id"] = new_id_var
            cur.execute(sql, params)
            return ok({"id": new_id_var.getvalue()}, "新增成功")
    except oracledb.IntegrityError:
        raise BizError("该疾病编码已存在", status=409)
    except Exception as exc:
        raise BizError(f"新增失败：{exc}", status=503)


@router.put("/diseases/{disease_id}")
def update_disease(disease_id: int, body: DiseaseIn):
    sql = """
      UPDATE t_icd_disease SET
        icd_code = :code, icd_name = :name, pinyin_code = :py, query_code = :qc,
        category_code = :cat, parent_code = :parent, sort_no = :sn, is_enabled = :en,
        updated_by = 'admin', updated_at = SYSDATE
      WHERE id = :id AND is_deleted = 0
    """
    params = {
        "code": body.icd_code, "name": body.icd_name, "py": body.pinyin_code,
        "qc": body.query_code, "cat": body.category_code, "parent": body.parent_code,
        "sn": body.sort_no, "en": body.is_enabled, "id": disease_id,
    }
    try:
        with db_cursor() as cur:
            cur.execute(sql, params)
            if cur.rowcount == 0:
                raise BizError("疾病编码不存在或已删除", status=404)
        return ok(None, "更新成功")
    except BizError:
        raise
    except Exception as exc:
        raise BizError(f"更新失败：{exc}", status=503)


@router.delete("/diseases/{disease_id}")
def delete_disease(disease_id: int):
    try:
        with db_cursor() as cur:
            cur.execute(
                "UPDATE t_icd_disease SET is_deleted = 1, updated_at = SYSDATE "
                "WHERE id = :id AND is_deleted = 0",
                {"id": disease_id},
            )
            if cur.rowcount == 0:
                raise BizError("疾病编码不存在或已删除", status=404)
        return ok(None, "删除成功")
    except BizError:
        raise
    except Exception as exc:
        raise BizError(f"删除失败：{exc}", status=503)
