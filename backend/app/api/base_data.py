"""基础数据 CRUD：区域/行业/工种/单位性质/证类/培训/证号规则/套餐/项目/结论/模板/套餐项目。

采用通用工厂生成标准 列表/新增/修改/删除 端点，统一分页、逻辑删除、审计字段与唯一编码校验。
"""
import oracledb
from fastapi import APIRouter, Query

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["基础数据"])


def make_crud_router(
    table: str,
    *,
    columns: list[str],
    required: tuple[str, ...] = (),
    search_columns: tuple[str, ...] = (),
    unique_column: str | None = None,
    label: str = "记录",
):
    r = APIRouter()

    @r.get("")
    def list_items(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=1000),
        keyword: str | None = None,
    ):
        where = "is_deleted = 0"
        params: dict = {}
        if keyword and search_columns:
            where += " AND (" + " OR ".join(f"{c} LIKE :kw" for c in search_columns) + ")"
            params["kw"] = f"%{keyword}%"
        with db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", params)
            total = cur.fetchone()[0]
            cur.execute(
                f"""SELECT * FROM {table} WHERE {where}
                    ORDER BY id
                    OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
                {**params, "off": (page - 1) * page_size, "lim": page_size},
            )
            rows = rows_to_dicts(cur, cur.fetchall())
        return ok({"list": rows, "total": total, "page": page, "page_size": page_size})

    @r.post("")
    def create_item(body: dict):
        data = {c: body.get(c) for c in columns if c in body and body.get(c) is not None}
        for c in required:
            if data.get(c) in (None, ""):
                raise BizError(f"{label}缺少必填字段：{c}", status=400)
        if unique_column and data.get(unique_column):
            with db_cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE {unique_column} = :v AND is_deleted = 0",
                    {"v": data[unique_column]},
                )
                if cur.fetchone()[0] > 0:
                    raise BizError(f"{label}编码已存在：{data[unique_column]}", status=409)
        if not data:
            raise BizError("无有效字段", status=400)
        col_sql = ", ".join(data.keys())
        bind_sql = ", ".join(f":{c}" for c in data.keys())
        sql = (
            f"INSERT INTO {table} ({col_sql}, created_by, created_at) "
            f"VALUES ({bind_sql}, 'admin', SYSDATE) RETURNING id INTO :new_id"
        )
        with db_cursor() as cur:
            new_id_var = cur.var(oracledb.NUMBER)
            cur.execute(sql, {**data, "new_id": new_id_var})
            new_id = scalar_var(new_id_var)
        return ok({"id": new_id}, "新增成功")

    @r.put("/{item_id}")
    def update_item(item_id: int, body: dict):
        data = {c: body.get(c) for c in columns if c in body and body.get(c) is not None}
        if not data:
            raise BizError("无更新字段", status=400)
        set_sql = ", ".join(f"{c} = :{c}" for c in data.keys())
        sql = (
            f"UPDATE {table} SET {set_sql}, updated_by = 'admin', updated_at = SYSDATE "
            f"WHERE id = :id AND is_deleted = 0"
        )
        with db_cursor() as cur:
            cur.execute(sql, {**data, "id": item_id})
            if cur.rowcount == 0:
                raise BizError(f"{label}不存在或已删除", status=404)
        return ok(None, "更新成功")

    @r.delete("/{item_id}")
    def delete_item(item_id: int):
        with db_cursor() as cur:
            cur.execute(
                f"UPDATE {table} SET is_deleted = 1, updated_at = SYSDATE WHERE id = :id AND is_deleted = 0",
                {"id": item_id},
            )
            if cur.rowcount == 0:
                raise BizError(f"{label}不存在或已删除", status=404)
        return ok(None, "删除成功")

    return r


# (路由前缀, 表名, 可写列, 必填列, 搜索列, 唯一编码列, 中文名)
RESOURCES = [
    ("regions", "t_base_region",
     ["region_code", "region_name", "parent_code", "level_no", "dept_id", "sort_no", "status"],
     ("region_code", "region_name"), ("region_code", "region_name"), "region_code", "行政区域"),
    ("industries", "t_base_industry",
     ["industry_code", "industry_name", "parent_code", "sort_no", "status"],
     ("industry_code", "industry_name"), ("industry_code", "industry_name"), "industry_code", "行业类别"),
    ("jobs", "t_base_job",
     ["job_code", "job_name", "industry_code", "parent_code", "sort_no", "status"],
     ("job_code", "job_name"), ("job_code", "job_name"), "job_code", "工种"),
    ("unit-natures", "t_base_unit_nature",
     ["code", "name", "sort_no", "status"],
     ("code", "name"), ("code", "name"), "code", "单位性质"),
    ("cert-types", "t_base_cert_type",
     ["cert_type_code", "cert_type_name", "valid_months", "no_rule_id", "template_id", "sort_no", "status"],
     ("cert_type_code", "cert_type_name"), ("cert_type_code", "cert_type_name"), "cert_type_code", "证类"),
    ("trainings", "t_base_training",
     ["train_code", "train_name", "cert_type", "hours", "sort_no", "status"],
     ("train_code", "train_name"), ("train_code", "train_name"), "train_code", "培训内容"),
    ("cert-no-rules", "t_base_cert_no_rule",
     ["rule_code", "rule_name", "prefix", "date_pattern", "seq_length", "seq_reset", "sample", "status"],
     ("rule_code", "rule_name"), ("rule_code", "rule_name"), "rule_code", "证号规则"),
    ("packages", "t_base_package",
     ["package_code", "package_name", "exam_type", "price", "template_id", "sort_no", "status", "remark"],
     ("package_code", "package_name"), ("package_code", "package_name"), "package_code", "体检套餐"),
    ("exam-items", "t_base_exam_item",
     ["item_code", "item_name", "dept_id", "result_type", "unit", "ref_min", "ref_max", "option_json", "sort_no", "status"],
     ("item_code", "item_name"), ("item_code", "item_name"), "item_code", "体检项目"),
    ("conclusions", "t_base_conclusion",
     ["conclusion_code", "conclusion_name", "category", "sort_no", "status"],
     ("conclusion_code", "conclusion_name"), ("conclusion_code", "conclusion_name"), "conclusion_code", "体检结论"),
    ("opinion-templates", "t_base_opinion_template",
     ["template_code", "template_name", "content", "category", "sort_no", "status"],
     ("template_code", "template_name", "content"), ("template_code", "template_name"), "template_code", "主检意见范文"),
    ("templates", "t_base_report_template",
     ["template_code", "template_name", "template_type", "bind_package_id", "layout_html", "version", "status"],
     ("template_code", "template_name", "template_type"), ("template_code", "template_name"), "template_code", "报表模板"),
    ("package-items", "t_base_package_item",
     ["package_id", "exam_item_id", "dept_id", "sort_no", "is_required"],
     ("package_id", "exam_item_id"), (), None, "套餐项目"),
]

for _prefix, _table, _cols, _req, _search, _uniq, _label in RESOURCES:
    router.include_router(
        make_crud_router(
            _table, columns=_cols, required=_req, search_columns=_search,
            unique_column=_uniq, label=_label,
        ),
        prefix=f"/{_prefix}",
    )
