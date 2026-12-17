"""体检业务 · 收费查询/退费、分诊指引、科室检查批量录入、总检报告查询/打印。"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import current_username, mask_id_card, paginate
from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-收费检查报告"])


# ============================ 收费 ============================
@router.get("/charges")
def list_charges(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    where = "c.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (c.charge_no LIKE :kw OR r.reg_no LIKE :kw OR p.name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if status:
        where += " AND c.status = :st"
        params["st"] = status
    if date_from:
        where += " AND c.charge_at >= TO_DATE(:df,'YYYY-MM-DD')"
        params["df"] = date_from
    if date_to:
        where += " AND c.charge_at < TO_DATE(:dt,'YYYY-MM-DD') + 1"
        params["dt"] = date_to
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"""SELECT COUNT(*) FROM t_biz_charge c
                LEFT JOIN t_biz_registration r ON r.id = c.reg_id
                LEFT JOIN t_biz_person p ON p.id = c.person_id WHERE {where}""",
            f"""SELECT c.id, c.charge_no, c.reg_id, c.person_id, c.total_amount, c.paid_amount,
                       c.discount, c.pay_type, c.invoice_no, c.charge_by, c.charge_at, c.status,
                       c.refund_reason, c.refund_at, r.reg_no, p.name AS person_name, p.id_card_no
                  FROM t_biz_charge c
                  LEFT JOIN t_biz_registration r ON r.id = c.reg_id
                  LEFT JOIN t_biz_person p ON p.id = c.person_id
                 WHERE {where} ORDER BY c.id DESC
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    for r in rows:
        r["id_card_no"] = mask_id_card(r.get("id_card_no"))
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.get("/charges/{charge_id}")
def get_charge(charge_id: int):
    with db_cursor() as cur:
        cur.execute(
            """SELECT c.*, r.reg_no, p.name AS person_name, p.id_card_no
                 FROM t_biz_charge c
                 LEFT JOIN t_biz_registration r ON r.id = c.reg_id
                 LEFT JOIN t_biz_person p ON p.id = c.person_id
                WHERE c.id = :id AND c.is_deleted = 0""",
            {"id": charge_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("收费单不存在", status=404)
        charge = dict(zip([d[0].lower() for d in cur.description], row))
        cur.execute(
            "SELECT * FROM t_biz_charge_item WHERE charge_id = :cid AND is_deleted = 0 ORDER BY id",
            {"cid": charge_id},
        )
        items = rows_to_dicts(cur, cur.fetchall())
    charge["id_card_no"] = mask_id_card(charge.get("id_card_no"))
    return ok({**charge, "items": items})


class RefundIn(BaseModel):
    reason: str | None = None


@router.post("/charges/{charge_id}/refund")
def refund_charge(charge_id: int, body: RefundIn, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    with db_cursor() as cur:
        cur.execute("SELECT status FROM t_biz_charge WHERE id = :id AND is_deleted = 0", {"id": charge_id})
        row = cur.fetchone()
        if not row:
            raise BizError("收费单不存在", status=404)
        if row[0] != "PAID":
            raise BizError("仅已收费单据可退费", status=400)
        cur.execute(
            """UPDATE t_biz_charge SET status='REFUNDED', refund_reason=:reason, refund_by=:op_id,
                   refund_at=SYSDATE, updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
            {"reason": body.reason, "op_id": user_id, "op_name": username, "id": charge_id},
        )
    return ok(None, "退费成功")


# ============================ 分诊指引队列 ============================
@router.get("/exam-orders")
def list_exam_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    reg_id: int | None = None,
    dept_id: int | None = None,
    status: str | None = None,
    keyword: str | None = None,
):
    where = "o.is_deleted = 0"
    params: dict = {}
    if reg_id:
        where += " AND o.reg_id = :rid"
        params["rid"] = reg_id
    if dept_id:
        where += " AND o.dept_id = :did"
        params["did"] = dept_id
    if status:
        where += " AND o.status = :st"
        params["st"] = status
    if keyword:
        where += " AND (r.reg_no LIKE :kw OR p.name LIKE :kw OR o.item_name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"""SELECT COUNT(*) FROM t_biz_exam_order o
                JOIN t_biz_registration r ON r.id = o.reg_id
                LEFT JOIN t_biz_person p ON p.id = r.person_id WHERE {where}""",
            f"""SELECT o.id, o.reg_id, o.dept_id, o.exam_item_id, o.item_name, o.status, o.sort_no,
                       o.assign_at, d.dept_name, r.reg_no, r.status AS reg_status, r.exam_type,
                       p.id AS person_id, p.name AS person_name, p.gender, p.id_card_no,
                       res.id AS result_id, res.result_value, res.result_num, res.unit AS result_unit,
                       res.reference_range AS result_ref, res.is_abnormal, res.conclusion_code,
                       res.result_status, res.doctor_id, res.exam_at, res.batch_no,
                       res.conclusion_text
                  FROM t_biz_exam_order o
                  JOIN t_biz_registration r ON r.id = o.reg_id
                  LEFT JOIN t_biz_person p ON p.id = r.person_id
                  LEFT JOIN t_sys_dept d ON d.id = o.dept_id
                  LEFT JOIN t_biz_exam_result res
                         ON res.is_deleted = 0 AND res.reg_id = o.reg_id
                        AND res.exam_item_id = o.exam_item_id
                 WHERE {where} ORDER BY o.dept_id, o.sort_no, o.id
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    for r in rows:
        r["id_card_no"] = mask_id_card(r.get("id_card_no"))
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


# ============================ 科室检查结果批量录入 ============================
class ResultItemIn(BaseModel):
    reg_id: int
    order_id: int | None = None
    exam_item_id: int | None = None
    item_name: str
    result_value: str | None = None
    result_num: float | None = None
    unit: str | None = None
    reference_range: str | None = None
    is_abnormal: int = 0
    conclusion_code: str | None = None
    conclusion_text: str | None = None
    result_status: str | None = "NORMAL"


class BatchResultIn(BaseModel):
    dept_id: int
    doctor_id: int | None = None
    batch_no: str | None = None
    items: list[ResultItemIn]


def _advance_reg_after_exam(cur, reg_id: int):
    """录入后按指引单完成情况推进登记单状态：部分完成 ASSIGNED->EXAMINING；全部完成 ->PENDING_AUDIT。"""
    cur.execute("SELECT status FROM t_biz_registration WHERE id = :id AND is_deleted = 0", {"id": reg_id})
    row = cur.fetchone()
    if not row:
        return
    cur_status = row[0]
    cur.execute(
        """SELECT COUNT(*), SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END)
             FROM t_biz_exam_order WHERE reg_id = :id AND is_deleted = 0""",
        {"id": reg_id},
    )
    total, done = cur.fetchone()
    done = done or 0
    if total and done >= total:
        if cur_status in ("ASSIGNED", "EXAMINING"):
            cur.execute(
                "UPDATE t_biz_registration SET status='PENDING_AUDIT', updated_at=SYSDATE WHERE id=:id",
                {"id": reg_id},
            )
    elif cur_status == "ASSIGNED":
        cur.execute(
            "UPDATE t_biz_registration SET status='EXAMINING', updated_at=SYSDATE WHERE id=:id",
            {"id": reg_id},
        )


@router.post("/exam-results/batch")
def batch_save_results(body: BatchResultIn, user: dict = Depends(get_current_user)):
    username = current_username(user)
    doctor_id = body.doctor_id or user.get("id")
    touched_regs: set[int] = set()
    with db_cursor() as cur:
        for it in body.items:
            # 结果科室优先取指引单所属科室，避免跨科室批量提交时归属错误
            result_dept = body.dept_id
            if it.order_id:
                cur.execute(
                    "SELECT dept_id FROM t_biz_exam_order WHERE id = :oid AND is_deleted = 0",
                    {"oid": it.order_id},
                )
                orow = cur.fetchone()
                if orow:
                    result_dept = orow[0]
            # upsert 检查结果（同一登记单+项目唯一）
            cur.execute(
                """SELECT id FROM t_biz_exam_result
                    WHERE reg_id = :rid AND exam_item_id = :iid AND is_deleted = 0""",
                {"rid": it.reg_id, "iid": it.exam_item_id},
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    """UPDATE t_biz_exam_result SET order_id=:oid, dept_id=:dept, item_name=:name,
                           result_value=:rv, result_num=:rn, unit=:unit, reference_range=:ref,
                           is_abnormal=:abn, conclusion_code=:cc, conclusion_text=:ct, result_status=:rst, doctor_id=:doc,
                           exam_at=SYSDATE, batch_no=:bn, updated_by=:op_name, updated_at=SYSDATE
                         WHERE id=:id""",
                    {
                        "oid": it.order_id, "dept": result_dept, "name": it.item_name,
                        "rv": it.result_value, "rn": it.result_num, "unit": it.unit,
                        "ref": it.reference_range, "abn": it.is_abnormal, "cc": it.conclusion_code,
                        "ct": it.conclusion_text,
                        "rst": it.result_status or "NORMAL",
                        "doc": doctor_id, "bn": body.batch_no, "op_name": username, "id": existing[0],
                    },
                )
            else:
                cur.execute(
                    """INSERT INTO t_biz_exam_result
                       (reg_id, order_id, dept_id, exam_item_id, item_name, result_value, result_num,
                        unit, reference_range, is_abnormal, conclusion_code, conclusion_text, result_status,
                        doctor_id, exam_at, batch_no, created_by, created_at)
                       VALUES (:rid, :oid, :dept, :iid, :name, :rv, :rn, :unit, :ref, :abn, :cc, :ct, :rst,
                               :doc, SYSDATE, :bn, :op_name, SYSDATE)""",
                    {
                        "rid": it.reg_id, "oid": it.order_id, "dept": result_dept,
                        "iid": it.exam_item_id, "name": it.item_name, "rv": it.result_value,
                        "rn": it.result_num, "unit": it.unit, "ref": it.reference_range,
                        "abn": it.is_abnormal, "cc": it.conclusion_code, "ct": it.conclusion_text,
                        "rst": it.result_status or "NORMAL", "doc": doctor_id,
                        "bn": body.batch_no, "op_name": username,
                    },
                )
            # 同步指引单为已检
            if it.order_id:
                cur.execute(
                    "UPDATE t_biz_exam_order SET status='DONE', updated_at=SYSDATE WHERE id=:oid",
                    {"oid": it.order_id},
                )
            elif it.exam_item_id:
                cur.execute(
                    """UPDATE t_biz_exam_order SET status='DONE', updated_at=SYSDATE
                        WHERE reg_id=:rid AND exam_item_id=:iid AND is_deleted=0""",
                    {"rid": it.reg_id, "iid": it.exam_item_id},
                )
            touched_regs.add(it.reg_id)

        for reg_id in touched_regs:
            _advance_reg_after_exam(cur, reg_id)
    return ok({"saved": len(body.items), "reg_count": len(touched_regs)}, "批量录入成功")


@router.get("/exam-results")
def list_exam_results(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    reg_id: int | None = None,
    person_id: int | None = None,
    dept_id: int | None = None,
    doctor_id: int | None = None,
    keyword: str | None = None,
):
    where = "res.is_deleted = 0"
    params: dict = {}
    if reg_id:
        where += " AND res.reg_id = :rid"
        params["rid"] = reg_id
    if person_id:
        where += " AND r.person_id = :pid"
        params["pid"] = person_id
    if dept_id:
        where += " AND res.dept_id = :did"
        params["did"] = dept_id
    if doctor_id:
        where += " AND res.doctor_id = :doc"
        params["doc"] = doctor_id
    if keyword:
        where += " AND (r.reg_no LIKE :kw OR p.name LIKE :kw OR res.item_name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"""SELECT COUNT(*) FROM t_biz_exam_result res
                LEFT JOIN t_biz_registration r ON r.id = res.reg_id
                LEFT JOIN t_biz_person p ON p.id = r.person_id WHERE {where}""",
            f"""SELECT res.id, res.reg_id, res.order_id, res.dept_id, res.exam_item_id, res.item_name,
                       res.result_value, res.result_num, res.unit, res.reference_range, res.is_abnormal,
                       res.conclusion_code, res.result_status, res.doctor_id, res.exam_at, res.batch_no,
                       res.conclusion_text,
                       d.dept_name, r.reg_no, p.name AS person_name, r.person_id
                  FROM t_biz_exam_result res
                  LEFT JOIN t_sys_dept d ON d.id = res.dept_id
                  LEFT JOIN t_biz_registration r ON r.id = res.reg_id
                  LEFT JOIN t_biz_person p ON p.id = r.person_id
                 WHERE {where} ORDER BY res.id DESC
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


# ============================ 科室小结（按登记单+科室唯一） ============================
class ExamSummaryIn(BaseModel):
    reg_id: int
    dept_id: int
    summary: str | None = None
    doctor_id: int | None = None
    batch_no: str | None = None


@router.get("/exam-summaries")
def list_exam_summaries(reg_id: int = Query(...), dept_id: int | None = None):
    """按登记单查询科室小结；传 dept_id 返回单条（无则 data=null），否则返回该单全部科室小结。"""
    with db_cursor() as cur:
        if dept_id:
            cur.execute(
                """SELECT s.*, d.dept_name, u.real_name AS doctor_name
                     FROM t_biz_exam_summary s
                     LEFT JOIN t_sys_dept d ON d.id = s.dept_id
                     LEFT JOIN t_sys_user u ON u.id = s.doctor_id
                    WHERE s.reg_id = :rid AND s.dept_id = :did AND s.is_deleted = 0""",
                {"rid": reg_id, "did": dept_id},
            )
            row = cur.fetchone()
            data = rows_to_dicts(cur, [row])[0] if row else None
            return ok(data)
        cur.execute(
            """SELECT s.id, s.reg_id, s.dept_id, s.summary, s.doctor_id, s.batch_no,
                      s.created_by, s.created_at, s.updated_by, s.updated_at,
                      d.dept_name, u.real_name AS doctor_name
                 FROM t_biz_exam_summary s
                 LEFT JOIN t_sys_dept d ON d.id = s.dept_id
                 LEFT JOIN t_sys_user u ON u.id = s.doctor_id
                WHERE s.reg_id = :rid AND s.is_deleted = 0
                ORDER BY s.dept_id""",
            {"rid": reg_id},
        )
        rows = rows_to_dicts(cur, cur.fetchall())
    return ok({"list": rows})


@router.post("/exam-summaries")
def save_exam_summary(body: ExamSummaryIn, user: dict = Depends(get_current_user)):
    """新增/更新科室小结（reg_id+dept_id 唯一；存在则更新并复活软删行）。"""
    username = current_username(user)
    doctor_id = body.doctor_id or user.get("id")
    with db_cursor() as cur:
        cur.execute("SELECT id FROM t_biz_registration WHERE id = :id AND is_deleted = 0", {"id": body.reg_id})
        if not cur.fetchone():
            raise BizError("登记单不存在", status=404)
        cur.execute("SELECT id FROM t_sys_dept WHERE id = :id", {"id": body.dept_id})
        if not cur.fetchone():
            raise BizError("科室不存在", status=404)
        cur.execute(
            "SELECT id, is_deleted FROM t_biz_exam_summary WHERE reg_id = :rid AND dept_id = :did",
            {"rid": body.reg_id, "did": body.dept_id},
        )
        existing = cur.fetchone()
        if existing:
            sid = existing[0]
            cur.execute(
                """UPDATE t_biz_exam_summary
                      SET summary=:sum, doctor_id=:doc, batch_no=:bn, is_deleted=0,
                          updated_by=:op, updated_at=SYSDATE
                    WHERE id=:id""",
                {"sum": body.summary, "doc": doctor_id, "bn": body.batch_no, "op": username, "id": sid},
            )
        else:
            cur.execute(
                """INSERT INTO t_biz_exam_summary
                       (reg_id, dept_id, summary, doctor_id, batch_no, created_by, created_at,
                        updated_by, updated_at, is_deleted)
                   VALUES (:rid, :did, :sum, :doc, :bn, :op, SYSDATE, :op, SYSDATE, 0)""",
                {"rid": body.reg_id, "did": body.dept_id, "sum": body.summary, "doc": doctor_id,
                 "bn": body.batch_no, "op": username},
            )
            cur.execute(
                "SELECT id FROM t_biz_exam_summary WHERE reg_id = :rid AND dept_id = :did",
                {"rid": body.reg_id, "did": body.dept_id},
            )
            sid = cur.fetchone()[0]
    return ok({"id": sid}, "科室小结已保存")


# ============================ 总检报告 ============================
@router.get("/reports")
def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    status: str | None = None,
    overall_result: str | None = None,
):
    where = "rep.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (rep.report_no LIKE :kw OR r.reg_no LIKE :kw OR p.name LIKE :kw OR u.real_name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if status:
        where += " AND rep.report_status = :st"
        params["st"] = status
    if overall_result:
        where += " AND rep.overall_result = :ov"
        params["ov"] = overall_result
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"""SELECT COUNT(*) FROM t_biz_report rep
                JOIN t_biz_registration r ON r.id = rep.reg_id
                LEFT JOIN t_biz_person p ON p.id = r.person_id WHERE {where}""",
            f"""SELECT rep.id, rep.report_no, rep.reg_id, rep.chief_doctor_id, rep.overall_result,
                       rep.report_status, rep.audit_at, rep.print_at, rep.pickup_at, rep.created_at,
                       r.reg_no, r.status AS reg_status, p.name AS person_name, p.id_card_no,
                       u.real_name AS chief_doctor_name
                  FROM t_biz_report rep
                  JOIN t_biz_registration r ON r.id = rep.reg_id
                  LEFT JOIN t_biz_person p ON p.id = r.person_id
                  LEFT JOIN t_sys_user u ON u.id = rep.chief_doctor_id
                 WHERE {where} ORDER BY rep.id DESC
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    for r in rows:
        r["id_card_no"] = mask_id_card(r.get("id_card_no"))
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.get("/reports/{report_id}")
def get_report(report_id: int):
    with db_cursor() as cur:
        cur.execute(
            """SELECT rep.*, r.reg_no, r.status AS reg_status, r.exam_type, r.register_at,
                      r.unit_name, r.industry_code, r.job_code, r.region_code, r.cert_type, r.package_id,
                      p.name AS person_name, p.gender, p.birth_date, p.id_card_no, p.phone, p.address,
                      u.real_name AS chief_doctor_name
                 FROM t_biz_report rep
                 JOIN t_biz_registration r ON r.id = rep.reg_id
                 LEFT JOIN t_biz_person p ON p.id = r.person_id
                 LEFT JOIN t_sys_user u ON u.id = rep.chief_doctor_id
                WHERE rep.id = :id AND rep.is_deleted = 0""",
            {"id": report_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("报告不存在", status=404)
        # 走 rows_to_dicts：将 CHIEF_OPINION 等 CLOB（thin 模式 ThinLobImpl）读取为 str，避免 JSON 序列化 500
        report = rows_to_dicts(cur, [row])[0]
        cur.execute(
            "SELECT * FROM t_biz_report_item WHERE report_id = :rid AND is_deleted = 0 ORDER BY sort_no, id",
            {"rid": report_id},
        )
        items = rows_to_dicts(cur, cur.fetchall())
        # 科室原始检查结果（A4 正式报告明细，按科室、项目排序）
        cur.execute(
            """SELECT x.id, x.dept_id, x.item_name, x.result_value, x.result_num, x.unit,
                      x.reference_range, x.is_abnormal, x.conclusion_code, x.exam_at,
                      d.dept_name, u.real_name AS doctor_name
                 FROM t_biz_exam_result x
                 LEFT JOIN t_sys_dept d ON d.id = x.dept_id
                 LEFT JOIN t_sys_user u ON u.id = x.doctor_id
                WHERE x.reg_id = :rid AND x.is_deleted = 0
                ORDER BY x.dept_id, x.id""",
            {"rid": report["reg_id"]},
        )
        exam_results = rows_to_dicts(cur, cur.fetchall())
        # 各科室小结（总检审核参考）
        cur.execute(
            """SELECT s.id, s.dept_id, s.summary, s.doctor_id, s.batch_no, s.updated_at,
                      d.dept_name, u.real_name AS doctor_name
                 FROM t_biz_exam_summary s
                 LEFT JOIN t_sys_dept d ON d.id = s.dept_id
                 LEFT JOIN t_sys_user u ON u.id = s.doctor_id
                WHERE s.reg_id = :rid AND s.is_deleted = 0
                ORDER BY s.dept_id""",
            {"rid": report["reg_id"]},
        )
        exam_summaries = rows_to_dicts(cur, cur.fetchall())
    return ok({**report, "items": items, "exam_results": exam_results, "exam_summaries": exam_summaries})


@router.post("/reports/{report_id}/print")
def mark_report_printed(report_id: int, user: dict = Depends(get_current_user)):
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            """UPDATE t_biz_report SET report_status='PRINTED', print_at=SYSDATE,
                   updated_by=:op_name, updated_at=SYSDATE WHERE id=:id AND is_deleted=0""",
            {"op_name": username, "id": report_id},
        )
        if cur.rowcount == 0:
            raise BizError("报告不存在", status=404)
    return ok(None, "打印已记录")
