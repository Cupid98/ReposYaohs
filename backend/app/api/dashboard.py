"""工作台统计：首期返回基础字典/ICD 真实计数；体检业务环节统计待业务表（二期）接入。"""
from fastapi import APIRouter

from app.core.database import db_cursor
from app.core.response import ok

router = APIRouter(tags=["工作台"])

_COUNT_SQL = {
    "dict_type_count": "SELECT COUNT(*) FROM t_dict_type WHERE is_deleted = 0",
    "dict_item_count": "SELECT COUNT(*) FROM t_dict_item WHERE is_deleted = 0",
    "icd_category_count": "SELECT COUNT(*) FROM t_icd_category WHERE is_deleted = 0",
    "icd_disease_count": "SELECT COUNT(*) FROM t_icd_disease WHERE is_deleted = 0",
}


@router.get("/summary")
def summary():
    data = {
        "db_ok": True,
        "dict_type_count": 0,
        "dict_item_count": 0,
        "icd_category_count": 0,
        "icd_disease_count": 0,
        # 业务环节（预约/个检/团检/总检/审核）依赖二期体检业务表，先返回 0 占位
        "business": {
            "appointment": 0,
            "individual": 0,
            "group": 0,
            "total_check": 0,
            "audit": 0,
        },
        "note": "基础字典与 ICD 为真实计数；体检业务环节统计待业务表（二期）接入。",
    }
    try:
        with db_cursor() as cur:
            for key, sql in _COUNT_SQL.items():
                cur.execute(sql)
                data[key] = cur.fetchone()[0]
    except Exception as exc:
        data["db_ok"] = False
        data["db_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return ok(data)
