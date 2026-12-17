"""P1 体检业务公共工具：单号生成、登记单状态机、身份证脱敏、分页、审计用户。"""
from datetime import datetime

from app.core.database import db_cursor
from app.core.db_utils import rows_to_dicts
from app.core.exceptions import BizError

# 登记单状态机：当前状态 -> 允许流转的目标状态
REG_STATUS_FLOW: dict[str, list[str]] = {
    "REGISTERED": ["CHARGED"],
    "CHARGED": ["ASSIGNED"],
    "ASSIGNED": ["EXAMINING"],
    "EXAMINING": ["PENDING_AUDIT"],
    "PENDING_AUDIT": ["AUDITED"],
    "AUDITED": ["REPORTED"],
    "REPORTED": ["CERTIFIED", "RECHECK", "TRANSFER", "CLOSED"],
    "CERTIFIED": [],
    "RECHECK": [],
    "TRANSFER": [],
    "CLOSED": [],
}

REG_STATUS_TEXT: dict[str, str] = {
    "REGISTERED": "已登记",
    "CHARGED": "已收费",
    "ASSIGNED": "已分检",
    "EXAMINING": "检查中",
    "PENDING_AUDIT": "待总检",
    "AUDITED": "已审核",
    "REPORTED": "已出报告",
    "CERTIFIED": "已发证",
    "RECHECK": "复查",
    "TRANSFER": "调离",
    "CLOSED": "已关闭",
}

EXAM_TYPE_TEXT: dict[str, str] = {
    "GENERAL": "普通体检",
    "PRACTITIONER": "从业人员健康检查",
    "OCCUPATIONAL": "职业健康检查",
    "INDUSTRY": "工矿体检",
}

# 总检总体结论
OVERALL_RESULT_TEXT: dict[str, str] = {
    "PASS": "合格",
    "FAIL": "不合格",
    "RECHECK": "复查",
    "TRANSFER": "调离",
}


def current_username(user: dict | None) -> str:
    """从鉴权依赖注入的用户对象取操作人账号。"""
    if user and user.get("username"):
        return user["username"]
    return "admin"


def next_biz_no(cur, prefix: str, table: str, col: str, seq_len: int = 4) -> str:
    """生成 前缀+yyyyMMdd+当日流水 的业务单号（单机演示，唯一约束兜底）。"""
    today = datetime.now().strftime("%Y%m%d")
    like = f"{prefix}{today}%"
    cur.execute(f"SELECT MAX({col}) FROM {table} WHERE {col} LIKE :p", {"p": like})
    max_no = cur.fetchone()[0]
    seq = 1
    if max_no:
        try:
            seq = int(str(max_no)[-seq_len:]) + 1
        except (ValueError, TypeError):
            seq = 1
    return f"{prefix}{today}{seq:0{seq_len}d}"


def get_reg_or_404(cur, reg_id: int) -> dict:
    cur.execute(
        """SELECT id, reg_no, person_id, exam_type, package_id, unit_id, unit_name,
                  industry_code, job_code, region_code, cert_type, batch_no, source, status,
                  register_by, register_at, charge_by, charge_at, assign_by, assign_at,
                  audit_by, audit_at, report_by, report_at, remark
             FROM t_biz_registration WHERE id = :id AND is_deleted = 0""",
        {"id": reg_id},
    )
    row = cur.fetchone()
    if not row:
        raise BizError("体检登记单不存在或已删除", status=404)
    cols = [d[0].lower() for d in cur.description]
    return dict(zip(cols, row))


def ensure_transition(cur, reg_id: int, target: str) -> str:
    """校验登记单状态允许流转到 target，返回当前状态；不满足抛 400。"""
    reg = get_reg_or_404(cur, reg_id)
    cur_status = reg["status"]
    allowed = REG_STATUS_FLOW.get(cur_status, [])
    if target not in allowed:
        raise BizError(
            f"当前状态为「{REG_STATUS_TEXT.get(cur_status, cur_status)}」，"
            f"不允许执行该操作（目标状态：{REG_STATUS_TEXT.get(target, target)}）",
            status=400,
        )
    return cur_status


def mask_id_card(no: str | None) -> str | None:
    """身份证列表脱敏：保留前 6 位与后 4 位。"""
    if not no:
        return None
    s = str(no)
    if len(s) >= 10:
        return f"{s[:6]}********{s[-4:]}"
    return s


def paginate(cur, count_sql: str, list_sql: str, params: dict, page: int, page_size: int):
    """统一分页：返回 (total, rows)。"""
    cur.execute(count_sql, params)
    total = cur.fetchone()[0]
    cur.execute(
        list_sql,
        {**params, "off": (page - 1) * page_size, "lim": page_size},
    )
    return total, rows_to_dicts(cur, cur.fetchall())
