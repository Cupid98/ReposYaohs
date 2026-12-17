"""体检业务 · 查询统计（P2-1，只读聚合）。

数据全部来自 P1 已落地的 T_BIZ_* 表，不写库：
- GET /stats/overview  综合概览：卡片 + 状态/体检类型/行业/区域/工种/科室分布
- GET /stats/workload  工作量：按人员汇总登记/收费/检查/审核/出具报告，另附科室工作量
- GET /stats/arrival    到检统计：按行业/区域/工种/状态维度统计登记、收费、到检、报告、合格

统一以登记单 r 为基准集合，日期按 r.register_at 过滤；各环节通过相关子查询关联。
"""
from fastapi import APIRouter, Query

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts
from app.core.response import ok

router = APIRouter(tags=["体检业务-查询统计"])


def _build_filter(date_from, date_to, industry_code, region_code, job_code, exam_type, status):
    """构造登记单别名 r 的 WHERE 片段与绑定参数。"""
    where = ["r.is_deleted = 0"]
    params: dict = {}
    if date_from:
        where.append("r.register_at >= TO_DATE(:df,'YYYY-MM-DD')")
        params["df"] = date_from
    if date_to:
        where.append("r.register_at < TO_DATE(:dt,'YYYY-MM-DD') + 1")
        params["dt"] = date_to
    if industry_code:
        where.append("r.industry_code = :ind")
        params["ind"] = industry_code
    if region_code:
        where.append("r.region_code = :rc")
        params["rc"] = region_code
    if job_code:
        where.append("r.job_code = :jc")
        params["jc"] = job_code
    if exam_type:
        where.append("r.exam_type = :et")
        params["et"] = exam_type
    if status:
        where.append("r.status = :st")
        params["st"] = status
    return " AND ".join(where), params


def _new_bucket(uid: int) -> dict:
    return {
        "user_id": uid,
        "register_count": 0,
        "charge_count": 0,
        "exam_count": 0,
        "exam_reg_count": 0,
        "audit_count": 0,
        "report_count": 0,
    }


@router.get("/stats/overview")
def stats_overview(
    date_from: str | None = None,
    date_to: str | None = None,
    industry_code: str | None = None,
    region_code: str | None = None,
    job_code: str | None = None,
    exam_type: str | None = None,
    status: str | None = None,
):
    where, params = _build_filter(date_from, date_to, industry_code, region_code, job_code, exam_type, status)
    with db_cursor() as cur:
        # 顶部卡片（单行聚合）
        cur.execute(
            f"""
            SELECT COUNT(*) AS reg_count,
                   SUM(CASE WHEN EXISTS (SELECT 1 FROM t_biz_charge c WHERE c.reg_id = r.id AND c.is_deleted = 0)
                            THEN 1 ELSE 0 END) AS charged_count,
                   SUM(CASE WHEN EXISTS (SELECT 1 FROM t_biz_exam_order o WHERE o.reg_id = r.id AND o.status = 'DONE' AND o.is_deleted = 0)
                            THEN 1 ELSE 0 END) AS examined_count,
                   SUM(CASE WHEN EXISTS (SELECT 1 FROM t_biz_report rp WHERE rp.reg_id = r.id AND rp.is_deleted = 0)
                            THEN 1 ELSE 0 END) AS reported_count,
                   SUM(CASE WHEN EXISTS (SELECT 1 FROM t_biz_report rp WHERE rp.reg_id = r.id AND rp.overall_result = 'PASS' AND rp.is_deleted = 0)
                            THEN 1 ELSE 0 END) AS pass_count,
                   SUM(CASE WHEN EXISTS (SELECT 1 FROM t_biz_report rp WHERE rp.reg_id = r.id AND rp.overall_result = 'FAIL' AND rp.is_deleted = 0)
                            THEN 1 ELSE 0 END) AS fail_count,
                   SUM((SELECT COALESCE(SUM(c.paid_amount), 0) FROM t_biz_charge c
                         WHERE c.reg_id = r.id AND c.is_deleted = 0)) AS charge_total,
                   SUM((SELECT COUNT(*) FROM t_biz_exam_result x
                         WHERE x.reg_id = r.id AND x.is_deleted = 0 AND x.is_abnormal = 1)) AS abnormal_count
              FROM t_biz_registration r
             WHERE {where}
            """,
            params,
        )
        cards = rows_to_dicts(cur, cur.fetchall())[0]

        def _dist(sql: str):
            cur.execute(sql, params)
            return rows_to_dicts(cur, cur.fetchall())

        status_dist = _dist(
            f"SELECT r.status AS code, COUNT(*) AS count FROM t_biz_registration r "
            f"WHERE {where} GROUP BY r.status ORDER BY count DESC"
        )
        exam_type_dist = _dist(
            f"SELECT r.exam_type AS code, COUNT(*) AS count FROM t_biz_registration r "
            f"WHERE {where} GROUP BY r.exam_type ORDER BY count DESC"
        )
        industry_dist = _dist(
            f"""SELECT r.industry_code AS code, i.industry_name AS name, COUNT(*) AS count
                  FROM t_biz_registration r
                  LEFT JOIN t_base_industry i ON i.industry_code = r.industry_code AND i.is_deleted = 0
                 WHERE {where}
                 GROUP BY r.industry_code, i.industry_name ORDER BY count DESC"""
        )
        region_dist = _dist(
            f"""SELECT r.region_code AS code, g.region_name AS name, COUNT(*) AS count
                  FROM t_biz_registration r
                  LEFT JOIN t_base_region g ON g.region_code = r.region_code AND g.is_deleted = 0
                 WHERE {where}
                 GROUP BY r.region_code, g.region_name ORDER BY count DESC"""
        )
        job_dist = _dist(
            f"""SELECT r.job_code AS code, j.job_name AS name, COUNT(*) AS count
                  FROM t_biz_registration r
                  LEFT JOIN t_base_job j ON j.job_code = r.job_code AND j.is_deleted = 0
                 WHERE {where}
                 GROUP BY r.job_code, j.job_name ORDER BY count DESC"""
        )
        dept_dist = _dist(
            f"""SELECT d.id AS dept_id, d.dept_name AS name,
                       COUNT(o.id) AS done_count, COUNT(DISTINCT o.reg_id) AS reg_count
                  FROM t_biz_exam_order o
                  JOIN t_sys_dept d ON d.id = o.dept_id
                 WHERE o.is_deleted = 0 AND o.status = 'DONE'
                   AND o.reg_id IN (SELECT r.id FROM t_biz_registration r WHERE {where})
                 GROUP BY d.id, d.dept_name ORDER BY done_count DESC"""
        )

    return ok({
        "cards": cards,
        "status_dist": status_dist,
        "exam_type_dist": exam_type_dist,
        "industry_dist": industry_dist,
        "region_dist": region_dist,
        "job_dist": job_dist,
        "dept_dist": dept_dist,
    })


@router.get("/stats/workload")
def stats_workload(
    date_from: str | None = None,
    date_to: str | None = None,
    industry_code: str | None = None,
    region_code: str | None = None,
    job_code: str | None = None,
    exam_type: str | None = None,
    status: str | None = None,
):
    where, params = _build_filter(date_from, date_to, industry_code, region_code, job_code, exam_type, status)
    buckets: dict[int, dict] = {}

    def bump(uid, key, n=1):
        if uid is None:
            return
        b = buckets.setdefault(uid, _new_bucket(uid))
        b[key] += n

    with db_cursor() as cur:
        cur.execute(
            """SELECT u.id, u.username, u.real_name, u.dept_id, d.dept_name
                 FROM t_sys_user u LEFT JOIN t_sys_dept d ON d.id = u.dept_id
                WHERE u.is_deleted = 0""",
        )
        users = {r[0]: {"username": r[1], "real_name": r[2], "dept_id": r[3], "dept_name": r[4]}
                 for r in cur.fetchall()}

        # 登记 / 收费 / 审核 / 出具报告：登记单上的操作人列
        for col, key in [
            ("register_by", "register_count"),
            ("charge_by", "charge_count"),
            ("audit_by", "audit_count"),
            ("report_by", "report_count"),
        ]:
            cur.execute(
                f"SELECT r.{col} AS op_id, COUNT(*) AS cnt FROM t_biz_registration r "
                f"WHERE {where} AND r.{col} IS NOT NULL GROUP BY r.{col}",
                params,
            )
            for uid, cnt in cur.fetchall():
                bump(uid, key, cnt)

        # 科室检查录入：结果表 doctor_id
        cur.execute(
            f"""SELECT x.doctor_id AS op_id, COUNT(*) AS cnt, COUNT(DISTINCT x.reg_id) AS reg_cnt
                  FROM t_biz_exam_result x
                  JOIN t_biz_registration r ON r.id = x.reg_id
                 WHERE x.is_deleted = 0 AND x.doctor_id IS NOT NULL AND {where}
                 GROUP BY x.doctor_id""",
            params,
        )
        for uid, cnt, reg_cnt in cur.fetchall():
            b = buckets.setdefault(uid, _new_bucket(uid))
            b["exam_count"] += cnt
            b["exam_reg_count"] += reg_cnt

        # 科室工作量（按检查结果归属科室）
        cur.execute(
            f"""SELECT d.id, d.dept_name, COUNT(x.id), COUNT(DISTINCT x.reg_id),
                       SUM(CASE WHEN x.is_abnormal = 1 THEN 1 ELSE 0 END)
                  FROM t_biz_exam_result x
                  JOIN t_sys_dept d ON d.id = x.dept_id
                 WHERE x.is_deleted = 0
                   AND x.reg_id IN (SELECT r.id FROM t_biz_registration r WHERE {where})
                 GROUP BY d.id, d.dept_name ORDER BY 3 DESC""",
            params,
        )
        dept_workload = [
            {"dept_id": r[0], "dept_name": r[1], "result_count": r[2],
             "reg_count": r[3], "abnormal_count": r[4] or 0}
            for r in cur.fetchall()
        ]

    rows = []
    for uid, b in buckets.items():
        u = users.get(uid, {})
        total = (b["register_count"] + b["charge_count"] + b["exam_count"]
                 + b["audit_count"] + b["report_count"])
        rows.append({
            **b,
            "username": u.get("username"),
            "real_name": u.get("real_name"),
            "dept_name": u.get("dept_name"),
            "total": total,
        })
    rows.sort(key=lambda x: x["total"], reverse=True)
    return ok({"list": rows, "dept_workload": dept_workload})


_DIMENSIONS = {
    "industry": ("r.industry_code",
                 "LEFT JOIN t_base_industry d ON d.industry_code = r.industry_code AND d.is_deleted = 0",
                 "d.industry_name"),
    "region": ("r.region_code",
               "LEFT JOIN t_base_region d ON d.region_code = r.region_code AND d.is_deleted = 0",
               "d.region_name"),
    "job": ("r.job_code",
            "LEFT JOIN t_base_job d ON d.job_code = r.job_code AND d.is_deleted = 0",
            "d.job_name"),
    "status": ("r.status", "", "r.status"),
}


@router.get("/stats/arrival")
def stats_arrival(
    group_by: str = Query("industry"),
    date_from: str | None = None,
    date_to: str | None = None,
    industry_code: str | None = None,
    region_code: str | None = None,
    job_code: str | None = None,
    exam_type: str | None = None,
    status: str | None = None,
):
    dim_expr, join_sql, name_expr = _DIMENSIONS.get(group_by, _DIMENSIONS["industry"])
    group_cols = dim_expr if name_expr == dim_expr else f"{dim_expr}, {name_expr}"
    where, params = _build_filter(date_from, date_to, industry_code, region_code, job_code, exam_type, status)
    with db_cursor() as cur:
        cur.execute(
            f"""
            SELECT {dim_expr} AS dim_code, {name_expr} AS dim_name,
                   COUNT(DISTINCT r.id) AS reg_count,
                   COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM t_biz_charge c WHERE c.reg_id = r.id AND c.is_deleted = 0)
                            THEN r.id END) AS charged_count,
                   COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM t_biz_exam_order o WHERE o.reg_id = r.id AND o.status = 'DONE' AND o.is_deleted = 0)
                            THEN r.id END) AS examined_count,
                   COUNT(DISTINCT CASE WHEN r.status = 'REPORTED' THEN r.id END) AS reported_count,
                   COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM t_biz_report rp WHERE rp.reg_id = r.id AND rp.overall_result = 'PASS' AND rp.is_deleted = 0)
                            THEN r.id END) AS pass_count,
                   COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM t_biz_report rp WHERE rp.reg_id = r.id AND rp.overall_result = 'FAIL' AND rp.is_deleted = 0)
                            THEN r.id END) AS fail_count
              FROM t_biz_registration r {join_sql}
             WHERE {where}
             GROUP BY {group_cols}
             ORDER BY reg_count DESC
            """,
            params,
        )
        rows = rows_to_dicts(cur, cur.fetchall())
    return ok({"group_by": group_by, "list": rows})
