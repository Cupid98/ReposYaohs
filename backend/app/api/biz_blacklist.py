"""体检业务 · 职业禁忌五病黑名单（P3-4 任务 #30）。

登记从业人员在体检中发现的职业禁忌（消化道传染病、病毒性肝炎、活动性肺结核、
化脓性或渗出性皮肤病、其他），支持分页检索、分类统计、新增、编辑、解除、软删。
台账与发证状态机解耦：解除/撤销保留历史，不物理删除。
"""
from datetime import date, datetime

import oracledb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.biz_utils import current_username, mask_id_card, paginate
from app.core.database import db_cursor
from app.core.db_utils import scalar_var
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok

router = APIRouter(tags=["体检业务-职业禁忌黑名单"])

CATEGORY_NAMES = {
    "INTESTINAL": "消化道传染病（痢疾、伤寒副伤寒等）",
    "HEPATITIS": "病毒性肝炎（甲肝、戊肝等）",
    "TUBERCULOSIS": "活动性肺结核",
    "SKIN": "化脓性或渗出性皮肤病",
    "OTHER": "其他职业禁忌",
}
SOURCE_NAMES = {"REG": "登记标识", "EXAM": "体检发现", "REPORT": "总检报告", "MANUAL": "手工登记"}
STATUS_NAMES = {"ACTIVE": "禁忌中", "RELEASED": "已解除", "REVOKED": "已撤销"}
VALID_CATEGORIES = set(CATEGORY_NAMES)
VALID_SOURCES = set(SOURCE_NAMES)


def _fmt_date(v):
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v)
    return s[:10] if len(s) >= 10 else s


class BlacklistIn(BaseModel):
    person_id: int | None = None
    name: str | None = None
    gender: str | None = None
    id_card_no: str | None = None
    category: str
    disease_name: str
    source_type: str = "MANUAL"
    reg_id: int | None = None
    report_id: int | None = None
    found_date: str | None = None
    remark: str | None = None


class ReleaseIn(BaseModel):
    release_reason: str | None = None


def _validate_category(category: str) -> str:
    cat = (category or "").strip().upper()
    if cat not in VALID_CATEGORIES:
        raise BizError("禁忌类别非法，可选：消化道传染病 / 病毒性肝炎 / 活动性肺结核 / 皮肤病 / 其他", status=400)
    return cat


def _validate_source(source_type: str) -> str:
    src = (source_type or "MANUAL").strip().upper()
    if src not in VALID_SOURCES:
        raise BizError("来源类型非法（REG / EXAM / REPORT / MANUAL）", status=400)
    return src


def _resolve_person(cur, body: BlacklistIn) -> dict:
    """解析人员：显式 person_id 优先；否则按 reg_id 从登记单回填；都没有则用手工录入值。"""
    pid = body.person_id
    if not pid and body.reg_id:
        cur.execute(
            "SELECT person_id FROM t_biz_registration WHERE id = :rid AND is_deleted = 0",
            {"rid": body.reg_id},
        )
        reg_row = cur.fetchone()
        if reg_row:
            pid = reg_row[0]
    if pid:
        cur.execute(
            "SELECT id, name, gender, id_card_no FROM t_biz_person WHERE id = :pid AND is_deleted = 0",
            {"pid": pid},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("关联人员不存在或已删除", status=404)
        return {"person_id": row[0], "name": row[1], "gender": row[2], "id_card_no": row[3]}
    return {
        "person_id": None,
        "name": (body.name or "").strip(),
        "gender": body.gender,
        "id_card_no": (body.id_card_no or "").strip() or None,
    }


def _decorate(rows: list[dict], mask: bool = True) -> list[dict]:
    for r in rows:
        r["category_name"] = CATEGORY_NAMES.get(r.get("category"), r.get("category"))
        r["source_type_name"] = SOURCE_NAMES.get(r.get("source_type"), r.get("source_type"))
        r["status_name"] = STATUS_NAMES.get(r.get("status"), r.get("status"))
        r["found_date"] = _fmt_date(r.get("found_date"))
        r["release_date"] = _fmt_date(r.get("release_date"))
        r["created_at"] = _fmt_date(r.get("created_at"))
        r["updated_at"] = _fmt_date(r.get("updated_at"))
        if mask and r.get("id_card_no"):
            r["id_card_no"] = mask_id_card(r["id_card_no"])
    return rows


@router.get("/blacklist")
def list_blacklist(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    keyword: str | None = None,
    category: str | None = None,
    status: str | None = None,
    source_type: str | None = None,
    reg_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    """黑名单分页检索（姓名/身份证/病种关键字，类别/状态/来源/登记单/发现日期筛选）。"""
    where = "b.is_deleted = 0"
    params: dict = {}
    if reg_id:
        where += " AND b.reg_id = :rid"
        params["rid"] = reg_id
    if keyword:
        where += " AND (b.name LIKE :kw OR b.id_card_no LIKE :kw OR b.disease_name LIKE :kw)"
        params["kw"] = f"%{keyword}%"
    if category:
        where += " AND b.category = :cat"
        params["cat"] = category.strip().upper()
    if status:
        where += " AND b.status = :st"
        params["st"] = status.strip().upper()
    if source_type:
        where += " AND b.source_type = :src"
        params["src"] = source_type.strip().upper()
    if date_from:
        where += " AND b.found_date >= TO_DATE(:df,'YYYY-MM-DD')"
        params["df"] = date_from
    if date_to:
        where += " AND b.found_date < TO_DATE(:dt,'YYYY-MM-DD') + 1"
        params["dt"] = date_to

    count_sql = f"SELECT COUNT(*) FROM t_biz_blacklist b WHERE {where}"
    list_sql = f"""
        SELECT b.blacklist_id, b.person_id, b.name, b.gender, b.id_card_no, b.category,
               b.disease_name, b.source_type, b.reg_id, b.report_id, b.status,
               b.found_date, b.release_date, b.release_reason, b.remark,
               b.created_by, b.created_at, b.updated_by, b.updated_at
          FROM t_biz_blacklist b
         WHERE {where}
         ORDER BY CASE b.status WHEN 'ACTIVE' THEN 0 ELSE 1 END,
                  b.found_date DESC NULLS LAST, b.blacklist_id DESC
         OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """
    with db_cursor() as cur:
        total, rows = paginate(cur, count_sql, list_sql, params, page, page_size)
    return ok({"list": _decorate(rows), "total": total, "page": page, "page_size": page_size})


@router.get("/blacklist/summary")
def blacklist_summary():
    """分类/状态统计（用于顶部卡片）。"""
    with db_cursor() as cur:
        cur.execute(
            """SELECT status, category, COUNT(*)
                 FROM t_biz_blacklist
                WHERE is_deleted = 0
                GROUP BY status, category"""
        )
        agg = cur.fetchall()
    active_total = released_total = revoked_total = 0
    by_category = {c: 0 for c in VALID_CATEGORIES}
    for st, cat, cnt in agg:
        cnt = int(cnt)
        if st == "ACTIVE":
            active_total += cnt
            if cat in by_category:
                by_category[cat] += cnt
        elif st == "RELEASED":
            released_total += cnt
        elif st == "REVOKED":
            revoked_total += cnt
    return ok({
        "active_total": active_total,
        "released_total": released_total,
        "revoked_total": revoked_total,
        "by_category": by_category,
        "category_names": CATEGORY_NAMES,
        "status_names": STATUS_NAMES,
    })


@router.get("/blacklist/{blacklist_id}")
def get_blacklist(blacklist_id: int):
    """详情（编辑回显，身份证不脱敏）。"""
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM t_biz_blacklist WHERE blacklist_id = :id AND is_deleted = 0",
            {"id": blacklist_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("黑名单记录不存在或已删除", status=404)
        cols = [d[0].lower() for d in cur.description]
        data = dict(zip(cols, row))
    return ok(_decorate([data], mask=False)[0])


@router.post("/blacklist")
def create_blacklist(body: BlacklistIn, user: dict = Depends(get_current_user)):
    """新增禁忌登记；同一人员 + 类别存在 ACTIVE 记录时防重。"""
    category = _validate_category(body.category)
    source_type = _validate_source(body.source_type)
    if not (body.disease_name or "").strip():
        raise BizError("请填写具体病种", status=400)

    username = current_username(user)
    with db_cursor() as cur:
        person = _resolve_person(cur, body)
        # 人员姓名：显式录入，或按登记单/人员档案回填后必须可确定
        if not (person.get("name") or "").strip():
            raise BizError("无法确定人员姓名：请填写姓名，或提供有效的登记单/人员档案", status=400)
        # 防重：同人员（档案 ID 或身份证）+ 类别且仍在禁忌中
        if person["person_id"]:
            cur.execute(
                """SELECT blacklist_id FROM t_biz_blacklist
                    WHERE is_deleted = 0 AND status = 'ACTIVE' AND category = :cat
                      AND person_id = :pid""",
                {"cat": category, "pid": person["person_id"]},
            )
        elif person["id_card_no"]:
            cur.execute(
                """SELECT blacklist_id FROM t_biz_blacklist
                    WHERE is_deleted = 0 AND status = 'ACTIVE' AND category = :cat
                      AND id_card_no = :idc""",
                {"cat": category, "idc": person["id_card_no"]},
            )
        else:
            cur.execute("SELECT 1 FROM dual WHERE 1 = 0")
        if cur.fetchone():
            raise BizError("该人员已存在同类别「禁忌中」记录，请勿重复登记；如已解除请重新登记", status=409)

        found_d = (body.found_date or date.today().isoformat())[:10]
        var = cur.var(oracledb.NUMBER)
        cur.execute(
            """INSERT INTO t_biz_blacklist
                 (person_id, name, gender, id_card_no, category, disease_name, source_type,
                  reg_id, report_id, status, found_date, remark, created_by, created_at, updated_at)
               VALUES (:pid, :name, :gender, :idc, :cat, :disease, :src,
                       :reg, :rep, 'ACTIVE', TO_DATE(:found,'YYYY-MM-DD'), :remark,
                       :op, SYSDATE, SYSDATE)
               RETURNING blacklist_id INTO :new_id""",
            {
                "pid": person["person_id"], "name": person["name"], "gender": person["gender"],
                "idc": person["id_card_no"], "cat": category, "disease": body.disease_name.strip(),
                "src": source_type, "reg": body.reg_id, "rep": body.report_id,
                "found": found_d, "remark": body.remark, "op": username, "new_id": var,
            },
        )
        new_id = scalar_var(var)
    return ok({"blacklist_id": new_id}, "禁忌登记成功")


@router.put("/blacklist/{blacklist_id}")
def update_blacklist(blacklist_id: int, body: BlacklistIn, user: dict = Depends(get_current_user)):
    """编辑禁忌记录（仅 ACTIVE 可改；状态流转走解除接口）。"""
    category = _validate_category(body.category)
    source_type = _validate_source(body.source_type)
    if not (body.disease_name or "").strip():
        raise BizError("请填写具体病种", status=400)

    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            "SELECT status FROM t_biz_blacklist WHERE blacklist_id = :id AND is_deleted = 0",
            {"id": blacklist_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("黑名单记录不存在或已删除", status=404)
        if row[0] != "ACTIVE":
            raise BizError("已解除/撤销的记录为历史档案，不可编辑", status=400)

        person = _resolve_person(cur, body)
        if not (person.get("name") or "").strip():
            raise BizError("无法确定人员姓名：请填写姓名，或提供有效的登记单/人员档案", status=400)
        found_d = (body.found_date or date.today().isoformat())[:10]
        cur.execute(
            """UPDATE t_biz_blacklist
                  SET person_id = :pid, name = :name, gender = :gender, id_card_no = :idc,
                      category = :cat, disease_name = :disease, source_type = :src,
                      reg_id = :reg, report_id = :rep, found_date = TO_DATE(:found,'YYYY-MM-DD'),
                      remark = :remark, updated_by = :op, updated_at = SYSDATE
                WHERE blacklist_id = :id AND is_deleted = 0""",
            {
                "pid": person["person_id"], "name": person["name"], "gender": person["gender"],
                "idc": person["id_card_no"], "cat": category, "disease": body.disease_name.strip(),
                "src": source_type, "reg": body.reg_id, "rep": body.report_id,
                "found": found_d, "remark": body.remark, "op": username, "id": blacklist_id,
            },
        )
    return ok(None, "更新成功")


@router.post("/blacklist/{blacklist_id}/release")
def release_blacklist(blacklist_id: int, body: ReleaseIn, user: dict = Depends(get_current_user)):
    """解除禁忌：ACTIVE -> RELEASED，记录解除日期与原因。"""
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            "SELECT status FROM t_biz_blacklist WHERE blacklist_id = :id AND is_deleted = 0",
            {"id": blacklist_id},
        )
        row = cur.fetchone()
        if not row:
            raise BizError("黑名单记录不存在或已删除", status=404)
        if row[0] != "ACTIVE":
            raise BizError("仅「禁忌中」记录可解除", status=400)
        cur.execute(
            """UPDATE t_biz_blacklist
                  SET status = 'RELEASED', release_date = SYSDATE, release_reason = :reason,
                      updated_by = :op, updated_at = SYSDATE
                WHERE blacklist_id = :id""",
            {"reason": body.release_reason, "op": username, "id": blacklist_id},
        )
    return ok({"blacklist_id": blacklist_id, "status": "RELEASED", "release_date": date.today().isoformat()},
              "已解除禁忌登记")


@router.delete("/blacklist/{blacklist_id}")
def delete_blacklist(blacklist_id: int, user: dict = Depends(get_current_user)):
    """软删黑名单记录（保留物理行，is_deleted=1）。"""
    username = current_username(user)
    with db_cursor() as cur:
        cur.execute(
            "UPDATE t_biz_blacklist SET is_deleted = 1, updated_by = :op, updated_at = SYSDATE "
            "WHERE blacklist_id = :id AND is_deleted = 0",
            {"op": username, "id": blacklist_id},
        )
        if cur.rowcount == 0:
            raise BizError("黑名单记录不存在或已删除", status=404)
    return ok(None, "删除成功")
