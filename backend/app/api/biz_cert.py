"""体检业务 · 证件打印中心与正式发证（P3-1 只读预览 / P3-3 正式发证）。

P3-1：候选来源为已审核（AUDITED）且总体结论合格（PASS）的总检报告；
      证号为按证类规则生成的【预览号】，不写库、不占用正式流水。
P3-3：正式发证写 T_BIZ_CERT（正式证号、有效期、打印次数、操作人），
      登记单状态 REPORTED -> CERTIFIED；支持单张 / 批量发证与发证台账。
"""
import calendar
from datetime import date, datetime

import oracledb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import (
    current_username, ensure_transition, get_reg_or_404, paginate,
)
from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts, scalar_var
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-证件打印"])


def _fmt_date(v):
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v)
    return s[:10] if len(s) >= 10 else s


def _add_months(d: date, months: int) -> date:
    m = d.month - 1 + int(months or 0)
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def _age(birth):
    if not birth:
        return None
    if isinstance(birth, str):
        try:
            birth = datetime.strptime(birth[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    if isinstance(birth, datetime):
        birth = birth.date()
    today = date.today()
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


@router.get("/cert-candidates")
def cert_candidates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    cert_type: str | None = None,
    keyword: str | None = None,
):
    """可打印证件的合格人员候选（健康证 / 培训证）。"""
    where = (
        "rep.is_deleted = 0 AND rep.overall_result = 'PASS' "
        "AND rep.report_status = 'AUDITED'"
    )
    params: dict = {}
    if cert_type:
        where += " AND reg.cert_type = :ct"
        params["ct"] = cert_type
    if keyword:
        where += (
            " AND (p.name LIKE :kw OR reg.reg_no LIKE :kw "
            "OR p.id_card_no LIKE :kw OR rep.report_no LIKE :kw)"
        )
        params["kw"] = f"%{keyword}%"

    count_sql = f"""
        SELECT COUNT(*)
          FROM t_biz_report rep
          JOIN t_biz_registration reg ON reg.id = rep.reg_id AND reg.is_deleted = 0
          JOIN t_biz_person p ON p.id = reg.person_id
         WHERE {where}
    """
    list_sql = f"""
        SELECT rep.id AS report_id, rep.report_no, rep.reg_id, rep.overall_result,
               rep.report_status, rep.audit_at, rep.chief_doctor_id,
               reg.reg_no, reg.person_id, reg.cert_type, reg.exam_type,
               reg.unit_name, reg.register_at,
               p.name AS person_name, p.gender, p.id_card_no, p.birth_date, p.phone,
               ct.cert_type_name, ct.valid_months, ct.no_rule_id,
               nr.prefix AS cert_prefix, nr.seq_length, nr.date_pattern,
               u.real_name AS chief_doctor_name
          FROM t_biz_report rep
          JOIN t_biz_registration reg ON reg.id = rep.reg_id AND reg.is_deleted = 0
          JOIN t_biz_person p ON p.id = reg.person_id
          LEFT JOIN t_base_cert_type ct ON ct.cert_type_code = reg.cert_type AND ct.is_deleted = 0
          LEFT JOIN t_base_cert_no_rule nr ON nr.id = ct.no_rule_id
          LEFT JOIN t_sys_user u ON u.id = rep.chief_doctor_id
         WHERE {where}
         ORDER BY rep.audit_at DESC, rep.id DESC
         OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """
    with db_cursor() as cur:
        total, rows = paginate(cur, count_sql, list_sql, params, page, page_size)

        # 已正式发证信息（T_BIZ_CERT 尚未建表时静默跳过，不影响 P3-1 预览）
        issued_map: dict = {}
        try:
            cur.execute(
                """SELECT reg_id, cert_type, cert_no, issue_date, cert_id
                     FROM t_biz_cert
                    WHERE status = 'ISSUED' AND is_deleted = 0"""
            )
            for r in rows_to_dicts(cur, cur.fetchall()):
                issued_map[(r["reg_id"], r["cert_type"])] = r
        except Exception:
            issued_map = {}

    items = []
    for r in rows:
        issue = r.get("audit_at")
        issue_d = None
        if isinstance(issue, datetime):
            issue_d = issue.date()
        elif isinstance(issue, date):
            issue_d = issue
        elif issue:
            try:
                issue_d = datetime.strptime(str(issue)[:10], "%Y-%m-%d").date()
            except ValueError:
                issue_d = None

        birth = r.get("birth_date")
        r["birth_date"] = _fmt_date(birth)
        r["age"] = _age(birth)
        r["issue_date"] = _fmt_date(issue)
        r["register_date"] = _fmt_date(r.get("register_at"))

        # 预览证号：规则前缀 + 签发日 + 稳定流水（reg_id 后 seq_len 位），仅展示不写库
        prefix = r.get("cert_prefix") or "JK"
        seq_len = int(r.get("seq_length") or 4)
        date_part = (issue_d or date.today()).strftime("%Y%m%d")
        seq = (r.get("reg_id") or 0) % (10 ** seq_len)
        r["cert_no_preview"] = f"{prefix}{date_part}{seq:0{seq_len}d}"
        r["cert_no_is_preview"] = True

        if issue_d and r.get("valid_months"):
            r["valid_until"] = _add_months(issue_d, int(r["valid_months"])).strftime("%Y-%m-%d")
        else:
            r["valid_until"] = None

        issued = issued_map.get((r.get("reg_id"), r.get("cert_type")))
        if issued:
            r["issued_cert_id"] = issued.get("cert_id")
            r["issued_cert_no"] = issued.get("cert_no")
            r["issued_at"] = _fmt_date(issued.get("issue_date"))
        else:
            r["issued_cert_id"] = None
            r["issued_cert_no"] = None
            r["issued_at"] = None

        r.pop("audit_at", None)
        r.pop("register_at", None)
        items.append(r)

    return ok({"list": items, "total": total, "page": page, "page_size": page_size})


# ============================ 正式发证（P3-3） ============================
class CertIssueIn(BaseModel):
    reg_id: int
    remark: str | None = None


class CertBatchIn(BaseModel):
    reg_ids: list[int]
    remark: str | None = None


def _date_part(issue_d: date, pattern: str | None) -> str:
    p = (pattern or "yyyyMMdd").lower()
    if p == "yyyymm":
        return issue_d.strftime("%Y%m")
    if p == "yyyy":
        return issue_d.strftime("%Y")
    return issue_d.strftime("%Y%m%d")


def next_cert_no(cur, rule: dict, issue_d: date) -> str:
    """按证号规则生成正式证号：前缀 + 日期段 + 当日/期内流水（唯一约束兜底）。"""
    prefix = rule.get("prefix") or "JK"
    seq_len = int(rule.get("seq_length") or 4)
    dp = _date_part(issue_d, rule.get("date_pattern"))
    cur.execute(
        "SELECT MAX(cert_no) FROM t_biz_cert WHERE cert_no LIKE :p AND is_deleted = 0",
        {"p": f"{prefix}{dp}%"},
    )
    max_no = cur.fetchone()[0]
    seq = 1
    if max_no:
        try:
            seq = int(str(max_no)[-seq_len:]) + 1
        except (ValueError, TypeError):
            seq = 1
    return f"{prefix}{dp}{seq:0{seq_len}d}"


def _issue_one(cur, reg_id: int, user_id: int, username: str, remark: str | None) -> dict:
    """在当前事务内对单张登记单发证；失败抛 BizError，由外层事务回滚。"""
    # 状态机校验：REPORTED -> CERTIFIED（AUDITED 等前置状态不允许直接发证）
    ensure_transition(cur, reg_id, "CERTIFIED")
    reg = get_reg_or_404(cur, reg_id)

    cur.execute(
        """SELECT id, report_no FROM t_biz_report
            WHERE reg_id = :id AND is_deleted = 0
              AND overall_result = 'PASS' AND report_status = 'AUDITED'
            ORDER BY id DESC FETCH FIRST 1 ROW ONLY""",
        {"id": reg_id},
    )
    rep = cur.fetchone()
    if not rep:
        raise BizError("仅总检审核合格（PASS/AUDITED）的报告可发证", status=400)
    report_id, report_no = rep[0], rep[1]

    cert_type = reg.get("cert_type")
    if not cert_type:
        raise BizError("该登记单未指定证类，无法发证", status=400)

    cur.execute(
        """SELECT id, cert_type_name, valid_months, no_rule_id
             FROM t_base_cert_type
            WHERE cert_type_code = :ct AND is_deleted = 0 AND status = 1""",
        {"ct": cert_type},
    )
    ct = cur.fetchone()
    if not ct:
        raise BizError(f"证类 {cert_type} 未在基础数据中配置或已停用", status=400)
    _ct_id, cert_type_name, valid_months, rule_id = ct
    if not rule_id:
        raise BizError(f"证类「{cert_type_name}」未配置证号规则", status=400)

    cur.execute(
        """SELECT id, prefix, date_pattern, seq_length, seq_reset
             FROM t_base_cert_no_rule WHERE id = :rid AND is_deleted = 0 AND status = 1""",
        {"rid": rule_id},
    )
    rule_row = cur.fetchone()
    if not rule_row:
        raise BizError("证号规则不存在或已停用", status=400)
    rule = dict(zip(["id", "prefix", "date_pattern", "seq_length", "seq_reset"], rule_row))

    # 防重复：同一登记单 + 证类已有有效发证记录
    cur.execute(
        """SELECT cert_no FROM t_biz_cert
            WHERE reg_id = :rid AND cert_type = :ct AND status = 'ISSUED' AND is_deleted = 0""",
        {"rid": reg_id, "ct": cert_type},
    )
    existed = cur.fetchone()
    if existed:
        raise BizError(f"该登记单已发证（证号 {existed[0]}），请勿重复发证", status=409)

    issue_d = date.today()
    cert_no = next_cert_no(cur, rule, issue_d)
    valid_months = int(valid_months or 12)
    expire_d = _add_months(issue_d, valid_months)

    # 注意：绑定名禁用 Oracle 保留字（如 :uid），操作人统一用 :op_id
    cur.execute("SELECT real_name FROM t_sys_user WHERE id = :op_id", {"op_id": user_id})
    urow = cur.fetchone()
    op_name = (urow[0] if urow and urow[0] else username)

    var = cur.var(oracledb.NUMBER)
    cur.execute(
        """INSERT INTO t_biz_cert
             (cert_no, reg_id, report_id, person_id, cert_type, no_rule_id, issue_date,
              valid_months, expire_date, status, print_count, issued_by, issued_by_name,
              remark, created_at, updated_at)
           VALUES (:no, :rid, :rep, :pid, :ct, :rule_id, :issue_d, :vm, :expire_d, 'ISSUED', 0,
                   :op_id, :uname, :rm, SYSDATE, SYSDATE)
           RETURNING cert_id INTO :new_id""",
        {
            "no": cert_no, "rid": reg_id, "rep": report_id, "pid": reg["person_id"],
            "ct": cert_type, "rule_id": rule_id, "issue_d": issue_d, "vm": valid_months,
            "expire_d": expire_d, "op_id": user_id, "uname": op_name, "rm": remark, "new_id": var,
        },
    )
    cert_id = scalar_var(var)

    cur.execute(
        """UPDATE t_biz_registration SET status = 'CERTIFIED', updated_by = :op, updated_at = SYSDATE
            WHERE id = :rid""",
        {"op": username, "rid": reg_id},
    )

    return {
        "cert_id": cert_id, "cert_no": cert_no, "reg_id": reg_id, "report_id": report_id,
        "report_no": report_no, "person_id": reg["person_id"], "cert_type": cert_type,
        "cert_type_name": cert_type_name, "issue_date": issue_d.strftime("%Y-%m-%d"),
        "valid_months": valid_months, "expire_date": expire_d.strftime("%Y-%m-%d"),
        "issued_by_name": op_name, "status": "ISSUED",
    }


@router.post("/cert-issue")
def issue_cert(body: CertIssueIn, user: dict = Depends(get_current_user)):
    """单张正式发证：生成正式证号、写台账、登记状态 REPORTED→CERTIFIED。"""
    username = current_username(user)
    with db_cursor() as cur:
        result = _issue_one(cur, body.reg_id, user["id"], username, body.remark)
    return ok(result, "发证成功")


@router.post("/cert-issue/batch")
def issue_cert_batch(body: CertBatchIn, user: dict = Depends(get_current_user)):
    """批量发证：逐张独立事务，单张失败不影响其他单，返回成功/失败明细。"""
    username = current_username(user)
    success, failed = [], []
    for rid in body.reg_ids:
        try:
            with db_cursor() as cur:
                success.append(_issue_one(cur, rid, user["id"], username, body.remark))
        except BizError as e:
            failed.append({"reg_id": rid, "reason": e.message})
        except Exception as e:  # 兜底：单张异常不中断整批
            failed.append({"reg_id": rid, "reason": str(e)})
    return ok(
        {"success": success, "failed": failed,
         "success_count": len(success), "failed_count": len(failed)},
        f"批量发证完成：成功 {len(success)} 张，失败 {len(failed)} 张",
    )


@router.get("/cert-records")
def cert_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    cert_type: str | None = None,
    keyword: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    """正式发证台账分页。"""
    where = "c.is_deleted = 0"
    params: dict = {}
    if cert_type:
        where += " AND c.cert_type = :ct"
        params["ct"] = cert_type
    if status:
        where += " AND c.status = :st"
        params["st"] = status
    if keyword:
        where += " AND (p.name LIKE :kw OR c.cert_no LIKE :kw OR reg.reg_no LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if date_from:
        where += " AND c.issue_date >= TO_DATE(:df,'YYYY-MM-DD')"
        params["df"] = date_from
    if date_to:
        where += " AND c.issue_date < TO_DATE(:dt,'YYYY-MM-DD') + 1"
        params["dt"] = date_to

    count_sql = f"""
        SELECT COUNT(*) FROM t_biz_cert c
          JOIN t_biz_registration reg ON reg.id = c.reg_id
          JOIN t_biz_person p ON p.id = c.person_id
         WHERE {where}
    """
    list_sql = f"""
        SELECT c.cert_id, c.cert_no, c.reg_id, c.report_id, c.person_id, c.cert_type,
               c.issue_date, c.valid_months, c.expire_date, c.status, c.print_count,
               c.last_print_at, c.issued_by, c.issued_by_name, c.remark,
               p.name AS person_name, p.gender, p.id_card_no,
               reg.reg_no, reg.unit_name, ct.cert_type_name
          FROM t_biz_cert c
          JOIN t_biz_registration reg ON reg.id = c.reg_id
          JOIN t_biz_person p ON p.id = c.person_id
          LEFT JOIN t_base_cert_type ct ON ct.cert_type_code = c.cert_type AND ct.is_deleted = 0
         WHERE {where}
         ORDER BY c.issue_date DESC, c.cert_id DESC
         OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """
    with db_cursor() as cur:
        total, rows = paginate(cur, count_sql, list_sql, params, page, page_size)

    for r in rows:
        r["issue_date"] = _fmt_date(r.get("issue_date"))
        r["expire_date"] = _fmt_date(r.get("expire_date"))
        r["last_print_at"] = _fmt_date(r.get("last_print_at"))
        idc = r.get("id_card_no")
        if idc and len(str(idc)) >= 10:
            r["id_card_no"] = f"{str(idc)[:6]}********{str(idc)[-4:]}"
    return ok({"list": rows, "total": total, "page": page, "page_size": page_size})


@router.post("/cert-records/{cert_id}/print")
def mark_cert_print(cert_id: int, user: dict = Depends(get_current_user)):
    """台账证件打印计数 +1（仅记录打印次数与时间，不写证件内容）。"""
    with db_cursor() as cur:
        cur.execute(
            "SELECT print_count FROM t_biz_cert WHERE cert_id = :id AND is_deleted = 0",
            {"id": cert_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("发证记录不存在或已删除", status=404)
        cur.execute(
            """UPDATE t_biz_cert
                  SET print_count = print_count + 1, last_print_at = SYSDATE, updated_at = SYSDATE
                WHERE cert_id = :id""",
            {"id": cert_id},
        )
        new_count = int(row[0]) + 1
    return ok({"cert_id": cert_id, "print_count": new_count}, "打印次数已记录")
