"""数字字典：分类（22 类）与字典项 CRUD。"""
import oracledb
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["数字字典"])


class DictItemIn(BaseModel):
    type_code: str = Field(..., max_length=50)
    item_code: str = Field(..., max_length=50)
    item_name: str = Field(..., max_length=200)
    pinyin_code: str | None = None
    sort_no: int = 0
    is_default: int = 0
    is_disabled: int = 0
    remark: str | None = None


@router.get("/types")
def list_types():
    sql = """
      SELECT t.type_code, t.type_name, t.sort_no, t.remark,
             (SELECT COUNT(*) FROM t_dict_item i
               WHERE i.type_code = t.type_code AND i.is_deleted = 0) AS item_count
      FROM t_dict_type t
      WHERE t.is_deleted = 0
      ORDER BY t.sort_no, t.type_code
    """
    try:
        with db_cursor() as cur:
            cur.execute(sql)
            return ok(rows_to_dicts(cur, cur.fetchall()))
    except Exception as exc:
        raise BizError(f"字典分类查询失败：{exc}", status=503)


@router.get("/items")
def list_items(
    type_code: str = Query(..., description="字典分类编码"),
    keyword: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
):
    offset = (page - 1) * page_size
    where = "i.is_deleted = 0 AND i.type_code = :tc"
    params: dict = {"tc": type_code}
    if keyword:
        where += " AND (i.item_code LIKE :kw OR i.item_name LIKE :kw OR i.pinyin_code LIKE :kw)"
        params["kw"] = f"%{keyword}%"

    count_sql = f"SELECT COUNT(*) FROM t_dict_item i WHERE {where}"
    data_sql = f"""
      SELECT i.id, i.type_code, i.item_code, i.pinyin_code, i.item_name,
             i.sort_no, i.is_default, i.is_disabled, i.remark, i.created_at
      FROM t_dict_item i
      WHERE {where}
      ORDER BY i.sort_no, i.id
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
        raise BizError(f"字典项查询失败：{exc}", status=503)


@router.post("/items")
def create_item(body: DictItemIn):
    sql = """
      INSERT INTO t_dict_item
        (type_code, item_code, item_name, pinyin_code, sort_no,
         is_default, is_disabled, remark, created_by, created_at)
      VALUES
        (:tc, :ic, :nm, :py, :sn, :df, :ds, :rm, 'admin', SYSDATE)
      RETURNING id INTO :new_id
    """
    params = {
        "tc": body.type_code, "ic": body.item_code, "nm": body.item_name,
        "py": body.pinyin_code, "sn": body.sort_no, "df": body.is_default,
        "ds": body.is_disabled, "rm": body.remark,
    }
    try:
        with db_cursor() as cur:
            new_id_var = cur.var(oracledb.NUMBER)
            params["new_id"] = new_id_var
            cur.execute(sql, params)
            new_id = scalar_var(new_id_var)
        return ok({"id": new_id}, "新增成功")
    except oracledb.IntegrityError:
        raise BizError("该分类下已存在相同代码的字典项", status=409)
    except Exception as exc:
        raise BizError(f"新增失败：{exc}", status=503)


@router.put("/items/{item_id}")
def update_item(item_id: int, body: DictItemIn):
    sql = """
      UPDATE t_dict_item SET
        type_code = :tc, item_code = :ic, item_name = :nm, pinyin_code = :py,
        sort_no = :sn, is_default = :df, is_disabled = :ds, remark = :rm,
        updated_by = 'admin', updated_at = SYSDATE
      WHERE id = :id AND is_deleted = 0
    """
    params = {
        "tc": body.type_code, "ic": body.item_code, "nm": body.item_name,
        "py": body.pinyin_code, "sn": body.sort_no, "df": body.is_default,
        "ds": body.is_disabled, "rm": body.remark, "id": item_id,
    }
    try:
        with db_cursor() as cur:
            cur.execute(sql, params)
            if cur.rowcount == 0:
                raise BizError("字典项不存在或已删除", status=404)
        return ok(None, "更新成功")
    except BizError:
        raise
    except Exception as exc:
        raise BizError(f"更新失败：{exc}", status=503)


@router.delete("/items/{item_id}")
def delete_item(item_id: int):
    try:
        with db_cursor() as cur:
            cur.execute(
                "UPDATE t_dict_item SET is_deleted = 1, updated_at = SYSDATE "
                "WHERE id = :id AND is_deleted = 0",
                {"id": item_id},
            )
            if cur.rowcount == 0:
                raise BizError("字典项不存在或已删除", status=404)
        return ok(None, "删除成功")
    except BizError:
        raise
    except Exception as exc:
        raise BizError(f"删除失败：{exc}", status=503)


@router.patch("/items/{item_id}/disabled")
def toggle_disabled(item_id: int, disabled: int = Query(..., ge=0, le=1)):
    try:
        with db_cursor() as cur:
            cur.execute(
                "UPDATE t_dict_item SET is_disabled = :v, updated_at = SYSDATE "
                "WHERE id = :id AND is_deleted = 0",
                {"v": disabled, "id": item_id},
            )
            if cur.rowcount == 0:
                raise BizError("字典项不存在或已删除", status=404)
        return ok(None, "状态已更新")
    except BizError:
        raise
    except Exception as exc:
        raise BizError(f"状态更新失败：{exc}", status=503)
