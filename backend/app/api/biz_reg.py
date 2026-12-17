"""体检业务 · 体检登记主单与状态机动作。

状态机：REGISTERED -> CHARGED -> ASSIGNED -> EXAMINING -> PENDING_AUDIT
        -> AUDITED -> REPORTED -> CERTIFIED/RECHECK/TRANSFER/CLOSED
动作端点：POST /registrations/{id}/charge|assign|audit|report

约定：
- 业务操作人列（register_by/charge_by/assign_by/audit_by/report_by）为 NUMBER，存用户 ID，绑定 :op_id；
- 审计列（created_by/updated_by）为 VARCHAR2，存登录账号，绑定 :op_name；
- 绑定名禁用 Oracle 保留字（如 :uid），UNIT_ID 用 :unit_id、主检医师用 :doctor_id。
"""
import oracledb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import (
    EXAM_TYPE_TEXT, OVERALL_RESULT_TEXT, REG_STATUS_TEXT,
    current_username, ensure_transition, get_reg_or_404, mask_id_card,
    next_biz_no, paginate,
)
from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-登记主单"])


def _insert_id(cur, sql: str, params: dict) -> int:
    var = cur.var(oracledb.NUMBER)
    cur.execute(sql, {**params, "new_id": var})
    return scalar_var(var)


# ============================ 入参模型 ============================
class PersonInline(BaseModel):
    name: str
    gender: str | None = None
    birth_date: str | None = None
    id_card_no: str | None = None
    nation: str | None = None
    education: str | None = None
    phone: str | None = None
    address: str | None = None
    region_code: str | None = None


class RegCreate(BaseModel):
    person_id: int | None = None
    person: PersonInline | None = None
    exam_type: str = "GENERAL"
    package_id: int | None = None
    unit_id: int | None = None
    unit_name: str | None = None
    industry_code: str | None = None
    job_code: str | None = None
    region_code: str | None = None
    cert_type: str | None = None
    batch_no: str | None = None
    source: str = "MANUAL"
    remark: str | None = None


class RegUpdate(BaseModel):
    package_id: int | None = None
    unit_name: str | None = None
    industry_code: str | None = None
    job_code: str | None = None
    region_code: str | None = None
    cert_type: str | None = None
    remark: str | None = None


class ChargeItemIn(BaseModel):
    exam_item_id: int | None = None
    item_name: str
    qty: float = 1
    price: float = 0
    dept_id: int | None = None


class ChargeIn(BaseModel):
    pay_type: str | None = "现金"
    discount: float = 0
    paid_amount: float | None = None
    invoice_no: str | None = None
    items: list[ChargeItemIn] = []


class AuditIn(BaseModel):
    chief_opinion: str | None = None
    overall_result: str = "PASS"


# ============================ 登记单查询 ============================
@router.get("/registrations")
def list_registrations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    status: str | None = None,
    exam_type: str | None = None,
    region_code: str | None = None,
    industry_code: str | None = None,
    job_code: str | None = None,
    batch_no: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    where = "r.is_deleted = 0"
    params: dict = {}
    if keyword:
        where += " AND (r.reg_no LIKE :kw OR p.name LIKE :kw OR p.id_card_no LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if status:
        where += " AND r.status = :st"
        params["st"] = status
    if exam_type:
        where += " AND r.exam_type = :et"
        params["et"] = exam_type
    if region_code:
        where += " AND r.region_code = :rc"
        params["rc"] = region_code
    if industry_code:
        where += " AND r.industry_code = :ic"
        params["ic"] = industry_code
    if job_code:
        where += " AND r.job_code = :jc"
        params["jc"] = job_code
    if batch_no:
        where += " AND r.batch_no = :bn"
        params["bn"] = batch_no
    if date_from:
        where += " AND r.register_at >= TO_DATE(:df,'YYYY-MM-DD')"
        params["df"] = date_from
    if date_to:
        where += " AND r.register_at < TO_DATE(:dt,'YYYY-MM-DD') + 1"
        params["dt"] = date_to
    with db_cursor() as cur:
        total, rows = paginate(
            cur,
            f"""SELECT COUNT(*) FROM t_biz_registration r
                LEFT JOIN t_biz_person p ON p.id = r.person_id WHERE {where}""",
            f"""SELECT r.id, r.reg_no, r.person_id, r.exam_type, r.package_id, r.unit_name,
                       r.industry_code, r.job_code, r.region_code, r.cert_type, r.batch_no,
                       r.status, r.register_at, r.charge_at, r.audit_at, r.report_at,
                       p.name AS person_name, p.gender, p.id_card_no, p.phone,
                       pk.package_name, pk.price AS package_price
                  FROM t_biz_registration r
                  LEFT JOIN t_biz_person p ON p.id = r.person_id
                  LEFT JOIN t_base_package pk ON pk.id = r.package_id
                 WHERE {where} ORDER BY r.id DESC
                 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
            params, page, page_size,
        )
    for r in rows:
        r["id_card_no"] = mask_id_card(r.get("id_card_no"))
        r["status_text"] = REG_STATUS_TEXT.get(r.get("status"), r.get("status"))
        r["exam_type_text"] = EXAM_TYPE_TEXT.get(r.get("exam_type"), r.get("exam_type"))
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.get("/registrations/{reg_id}")
def get_registration(reg_id: int):
    with db_cursor() as cur:
        reg = get_reg_or_404(cur, reg_id)
        cur.execute("SELECT * FROM t_biz_person WHERE id = :id", {"id": reg["person_id"]})
        person_row = cur.fetchone()
        person = None
        if person_row:
            person = dict(zip([d[0].lower() for d in cur.description], person_row))

        cur.execute(
            "SELECT * FROM t_biz_charge WHERE reg_id = :id AND is_deleted = 0 ORDER BY id DESC",
            {"id": reg_id},
        )
        charges = rows_to_dicts(cur, cur.fetchall())
        charge = charges[0] if charges else None
        charge_items = []
        if charge:
            cur.execute(
                "SELECT * FROM t_biz_charge_item WHERE charge_id = :cid AND is_deleted = 0 ORDER BY id",
                {"cid": charge["id"]},
            )
            charge_items = rows_to_dicts(cur, cur.fetchall())

        cur.execute(
            """SELECT o.*, d.dept_name FROM t_biz_exam_order o
               LEFT JOIN t_sys_dept d ON d.id = o.dept_id
              WHERE o.reg_id = :id AND o.is_deleted = 0 ORDER BY o.dept_id, o.sort_no, o.id""",
            {"id": reg_id},
        )
        orders = rows_to_dicts(cur, cur.fetchall())

        cur.execute(
            """SELECT res.*, d.dept_name FROM t_biz_exam_result res
               LEFT JOIN t_sys_dept d ON d.id = res.dept_id
              WHERE res.reg_id = :id AND res.is_deleted = 0 ORDER BY res.dept_id, res.id""",
            {"id": reg_id},
        )
        results = rows_to_dicts(cur, cur.fetchall())

        cur.execute(
            "SELECT * FROM t_biz_report WHERE reg_id = :id AND is_deleted = 0 ORDER BY id DESC",
            {"id": reg_id},
        )
        reports = rows_to_dicts(cur, cur.fetchall())
        report = reports[0] if reports else None

    reg["status_text"] = REG_STATUS_TEXT.get(reg.get("status"), reg.get("status"))
    reg["exam_type_text"] = EXAM_TYPE_TEXT.get(reg.get("exam_type"), reg.get("exam_type"))
    return ok({
        **reg,
        "person": person,
        "charge": charge,
        "charge_items": charge_items,
        "orders": orders,
        "results": results,
        "report": report,
    })


# ============================ 登记单写操作 ============================
def _resolve_person(cur, body: RegCreate, username: str) -> int:
    """返回人员 ID：优先 person_id；否则用内联人员（身份证命中则复用，否则建档）。"""
    if body.person_id:
        cur.execute("SELECT id FROM t_biz_person WHERE id = :id AND is_deleted = 0", {"id": body.person_id})
        if not cur.fetchone():
            raise BizError("所选体检人员不存在", status=404)
        return body.person_id
    if not body.person or not body.person.name:
        raise BizError("请选择已有人员或填写体检人员姓名", status=400)
    p = body.person
    if p.id_card_no:
        cur.execute(
            "SELECT id FROM t_biz_person WHERE id_card_no = :c AND is_deleted = 0",
            {"c": p.id_card_no},
        )
        row = cur.fetchone()
        if row:
            return row[0]
    return _insert_id(
        cur,
        """INSERT INTO t_biz_person
           (name, gender, birth_date, id_card_no, nation, education, phone, address,
            region_code, status, created_by, created_at)
           VALUES (:name, :gender, TO_DATE(:birth_date,'YYYY-MM-DD'), :id_card_no, :nation,
                   :education, :phone, :address, :region_code, 1, :op_name, SYSDATE)
           RETURNING id INTO :new_id""",
        {
            "name": p.name, "gender": p.gender, "birth_date": p.birth_date,
            "id_card_no": p.id_card_no, "nation": p.nation, "education": p.education,
            "phone": p.phone, "address": p.address, "region_code": p.region_code, "op_name": username,
        },
    )


@router.post("/registrations")
def create_registration(body: RegCreate, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    with db_cursor() as cur:
        person_id = _resolve_person(cur, body, username)
        if body.package_id:
            cur.execute("SELECT id FROM t_base_package WHERE id = :id AND is_deleted = 0", {"id": body.package_id})
            if not cur.fetchone():
                raise BizError("所选体检套餐不存在", status=404)
        reg_no = next_biz_no(cur, "TJ", "t_biz_registration", "reg_no")
        new_id = _insert_id(
            cur,
            """INSERT INTO t_biz_registration
               (reg_no, person_id, exam_type, package_id, unit_id, unit_name, industry_code,
                job_code, region_code, cert_type, batch_no, source, status, register_by, register_at,
                remark, created_by, created_at)
               VALUES (:reg_no, :pid, :et, :pkg, :unit_id, :uname, :ic, :jc, :rc, :ct, :bn, :src,
                       'REGISTERED', :op_id, SYSDATE, :rm, :op_name, SYSDATE)
               RETURNING id INTO :new_id""",
            {
                "reg_no": reg_no, "pid": person_id, "et": body.exam_type, "pkg": body.package_id,
                "unit_id": body.unit_id, "uname": body.unit_name, "ic": body.industry_code,
                "jc": body.job_code, "rc": body.region_code, "ct": body.cert_type,
                "bn": body.batch_no, "src": body.source, "op_id": user_id, "op_name": username,
                "rm": body.remark,
            },
        )
        cur.execute(
            "UPDATE t_biz_person SET first_reg_at = COALESCE(first_reg_at, SYSDATE), last_reg_at = SYSDATE WHERE id = :id",
            {"id": person_id},
        )
    return ok({"id": new_id, "reg_no": reg_no}, "登记成功")


@router.put("/registrations/{reg_id}")
def update_registration(reg_id: int, body: RegUpdate, user: dict = Depends(get_current_user)):
    username = current_username(user)
    with db_cursor() as cur:
        reg = get_reg_or_404(cur, reg_id)
        if reg["status"] not in ("REGISTERED",):
            # 已收费后仅允许修改备注与单位等非金额字段
            if body.package_id is not None:
                raise BizError("已收费登记单不能更换套餐", status=400)
        cur.execute(
            """UPDATE t_biz_registration SET
                   package_id = COALESCE(:pkg, package_id),
                   unit_name = :uname, industry_code = :ic, job_code = :jc,
                   region_code = :rc, cert_type = :ct, remark = :rm,
                   updated_by = :op_name, updated_at = SYSDATE
               WHERE id = :id AND is_deleted = 0""",
            {
                "pkg": body.package_id, "uname": body.unit_name, "ic": body.industry_code,
                "jc": body.job_code, "rc": body.region_code, "ct": body.cert_type,
                "rm": body.remark, "op_name": username, "id": reg_id,
            },
        )
    return ok(None, "更新成功")


@router.delete("/registrations/{reg_id}")
def delete_registration(reg_id: int):
    with db_cursor() as cur:
        reg = get_reg_or_404(cur, reg_id)
        if reg["status"] != "REGISTERED":
            raise BizError("仅未收费的登记单可删除", status=400)
        cur.execute("SELECT COUNT(*) FROM t_biz_charge WHERE reg_id = :id AND is_deleted = 0", {"id": reg_id})
        if cur.fetchone()[0] > 0:
            raise BizError("该登记单已产生收费，不能删除", status=400)
        cur.execute("UPDATE t_biz_registration SET is_deleted = 1, updated_at = SYSDATE WHERE id = :id", {"id": reg_id})
    return ok(None, "删除成功")


# ============================ 状态机动作 ============================
@router.post("/registrations/{reg_id}/charge")
def charge_registration(reg_id: int, body: ChargeIn, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    with db_cursor() as cur:
        ensure_transition(cur, reg_id, "CHARGED")
        reg = get_reg_or_404(cur, reg_id)

        total = 0.0
        if body.items:
            for it in body.items:
                total += float(it.qty or 0) * float(it.price or 0)
        elif reg.get("package_id"):
            cur.execute("SELECT price FROM t_base_package WHERE id = :id", {"id": reg["package_id"]})
            prow = cur.fetchone()
            total = float(prow[0]) if prow else 0.0
        discount = float(body.discount or 0)
        paid = float(body.paid_amount) if body.paid_amount is not None else round(total - discount, 2)

        charge_no = next_biz_no(cur, "SF", "t_biz_charge", "charge_no")
        charge_id = _insert_id(
            cur,
            """INSERT INTO t_biz_charge
               (charge_no, reg_id, person_id, total_amount, paid_amount, discount, pay_type,
                invoice_no, charge_by, charge_at, status, created_by, created_at)
               VALUES (:no, :rid, :pid, :total, :paid, :disc, :pt, :inv, :op_id, SYSDATE,
                       'PAID', :op_name, SYSDATE)
               RETURNING id INTO :new_id""",
            {
                "no": charge_no, "rid": reg_id, "pid": reg["person_id"], "total": total,
                "paid": paid, "disc": discount, "pt": body.pay_type, "inv": body.invoice_no,
                "op_id": user_id, "op_name": username,
            },
        )
        for it in body.items:
            amount = round(float(it.qty or 0) * float(it.price or 0), 2)
            cur.execute(
                """INSERT INTO t_biz_charge_item
                   (charge_id, reg_id, exam_item_id, item_name, qty, price, amount, dept_id, created_by, created_at)
                   VALUES (:cid, :rid, :iid, :name, :qty, :price, :amt, :dept, :op_name, SYSDATE)""",
                {
                    "cid": charge_id, "rid": reg_id, "iid": it.exam_item_id, "name": it.item_name,
                    "qty": it.qty, "price": it.price, "amt": amount, "dept": it.dept_id, "op_name": username,
                },
            )
        cur.execute(
            """UPDATE t_biz_registration SET status='CHARGED', charge_by=:op_id, charge_at=SYSDATE,
                   updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
            {"op_id": user_id, "op_name": username, "id": reg_id},
        )
    return ok({"charge_id": charge_id, "charge_no": charge_no, "total": total, "paid": paid}, "收费成功")


@router.post("/registrations/{reg_id}/assign")
def assign_registration(reg_id: int, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    with db_cursor() as cur:
        ensure_transition(cur, reg_id, "ASSIGNED")
        reg = get_reg_or_404(cur, reg_id)
        if not reg.get("package_id"):
            raise BizError("登记单未选择体检套餐，无法分检", status=400)

        cur.execute(
            """SELECT pi.exam_item_id, ei.item_name, ei.dept_id, pi.sort_no
                 FROM t_base_package_item pi
                 JOIN t_base_exam_item ei ON ei.id = pi.exam_item_id AND ei.is_deleted = 0
                WHERE pi.package_id = :pid AND pi.is_deleted = 0
                ORDER BY pi.sort_no, ei.id""",
            {"pid": reg["package_id"]},
        )
        items = cur.fetchall()
        if not items:
            raise BizError("该套餐未配置检查项目，无法分检", status=400)

        cur.execute(
            "SELECT COUNT(*) FROM t_biz_exam_order WHERE reg_id = :id AND is_deleted = 0 AND status = 'DONE'",
            {"id": reg_id},
        )
        if cur.fetchone()[0] > 0:
            raise BizError("已有科室完成检查，不能重新分检", status=400)
        # 幂等：重建未完成的指引单
        cur.execute(
            "UPDATE t_biz_exam_order SET is_deleted = 1, updated_at = SYSDATE WHERE reg_id = :id AND is_deleted = 0",
            {"id": reg_id},
        )
        for idx, (item_id, item_name, dept_id, sort_no) in enumerate(items, start=1):
            cur.execute(
                """INSERT INTO t_biz_exam_order
                   (reg_id, dept_id, exam_item_id, item_name, status, sort_no, assign_by, assign_at,
                    created_by, created_at)
                   VALUES (:rid, :dept, :iid, :name, 'PENDING', :sort, :op_id, SYSDATE, :op_name, SYSDATE)""",
                {
                    "rid": reg_id, "dept": dept_id, "iid": item_id, "name": item_name,
                    "sort": sort_no or idx, "op_id": user_id, "op_name": username,
                },
            )
        cur.execute(
            """UPDATE t_biz_registration SET status='ASSIGNED', assign_by=:op_id, assign_at=SYSDATE,
                   updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
            {"op_id": user_id, "op_name": username, "id": reg_id},
        )
    return ok({"order_count": len(items)}, "分检成功，已生成科室指引单")


@router.post("/registrations/{reg_id}/audit")
def audit_registration(reg_id: int, body: AuditIn, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    if body.overall_result not in OVERALL_RESULT_TEXT:
        raise BizError("总体结论取值无效", status=400)
    with db_cursor() as cur:
        ensure_transition(cur, reg_id, "AUDITED")
        cur.execute(
            "SELECT COUNT(*) FROM t_biz_exam_order WHERE reg_id = :id AND is_deleted = 0 AND status <> 'DONE'",
            {"id": reg_id},
        )
        if cur.fetchone()[0] > 0:
            raise BizError("尚有科室项目未完成检查，不能总检审核", status=400)

        cur.execute("SELECT id FROM t_biz_report WHERE reg_id = :id AND is_deleted = 0", {"id": reg_id})
        report_row = cur.fetchone()
        if report_row:
            report_id = report_row[0]
            cur.execute(
                """UPDATE t_biz_report SET chief_doctor_id=:doctor_id, chief_opinion=:op, overall_result=:ov,
                       report_status='AUDITED', audit_by=:op_id, audit_at=SYSDATE,
                       updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
                {"doctor_id": user_id, "op": body.chief_opinion, "ov": body.overall_result,
                 "op_id": user_id, "op_name": username, "id": report_id},
            )
        else:
            report_no = next_biz_no(cur, "BG", "t_biz_report", "report_no")
            report_id = _insert_id(
                cur,
                """INSERT INTO t_biz_report
                   (report_no, reg_id, chief_doctor_id, chief_opinion, overall_result, report_status,
                    audit_by, audit_at, created_by, created_at)
                   VALUES (:no, :rid, :doctor_id, :op, :ov, 'AUDITED', :op_id, SYSDATE, :op_name, SYSDATE)
                   RETURNING id INTO :new_id""",
                {"no": report_no, "rid": reg_id, "doctor_id": user_id, "op": body.chief_opinion,
                 "ov": body.overall_result, "op_id": user_id, "op_name": username},
            )

        # 汇总科室结果到报告明细
        cur.execute("UPDATE t_biz_report_item SET is_deleted = 1 WHERE report_id = :rid", {"rid": report_id})
        cur.execute(
            """SELECT exam_item_id, item_name, result_value, result_num, unit, conclusion_code,
                      is_abnormal, dept_id
                 FROM t_biz_exam_result
                WHERE reg_id = :rid AND is_deleted = 0 ORDER BY dept_id, id""",
            {"rid": reg_id},
        )
        sort_no = 1
        for item_id, item_name, rval, rnum, unit, conclusion, abnormal, _dept in cur.fetchall():
            result_text = rval
            if (result_text is None or result_text == "") and rnum is not None:
                result_text = f"{rnum}{(' ' + unit) if unit else ''}"
            cur.execute(
                """INSERT INTO t_biz_report_item
                   (report_id, exam_item_id, item_name, result, conclusion, abnormal_flag, sort_no,
                    created_by, created_at)
                   VALUES (:rid, :iid, :name, :res, :concl, :abn, :sort, :op_name, SYSDATE)""",
                {
                    "rid": report_id, "iid": item_id, "name": item_name, "res": result_text,
                    "concl": conclusion, "abn": abnormal or 0, "sort": sort_no, "op_name": username,
                },
            )
            sort_no += 1

        cur.execute(
            """UPDATE t_biz_registration SET status='AUDITED', audit_by=:op_id, audit_at=SYSDATE,
                   updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
            {"op_id": user_id, "op_name": username, "id": reg_id},
        )
    return ok({"report_id": report_id}, "总检审核完成")


@router.post("/registrations/{reg_id}/report")
def issue_report(reg_id: int, user: dict = Depends(get_current_user)):
    username = current_username(user)
    user_id = user["id"]
    with db_cursor() as cur:
        ensure_transition(cur, reg_id, "REPORTED")
        cur.execute(
            """UPDATE t_biz_registration SET status='REPORTED', report_by=:op_id, report_at=SYSDATE,
                   updated_by=:op_name, updated_at=SYSDATE WHERE id=:id""",
            {"op_id": user_id, "op_name": username, "id": reg_id},
        )
    return ok(None, "报告已出具，可打印")
