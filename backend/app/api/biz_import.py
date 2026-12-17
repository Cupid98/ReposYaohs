"""体检业务 · 体检登记 Excel 批量导入（P2-4）。

- GET  /api/biz/import/registration-template  下载导入模板（含编码对照 sheet）
- POST /api/biz/import/registrations?dry_run=1  上传 xlsx：dry_run 仅校验不写库；正式导入逐行独立事务、部分成功

设计：
- 表头按中文列名映射，列顺序可调；体检类型/行业/工种/区域/证类/套餐支持编码或中文（体检类型）。
- 人员按身份证复用（与登记接口一致），不存在则建档；登记单 source=IMPORT，状态 REGISTERED。
- 正式导入每行一个 db_cursor() 独立事务，单行失败回滚不影响其它行，返回逐行结果。
"""
import io
import re
from datetime import date, datetime

import openpyxl
from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.biz_utils import EXAM_TYPE_TEXT, current_username, next_biz_no
from app.core.database import db_cursor
from app.core.deps import get_current_user
from app.core.exceptions import BizError
from app.core.response import ok
from app.api.biz_reg import PersonInline, RegCreate, _insert_id, _resolve_person

router = APIRouter(tags=["体检业务-批量导入"])

# (中文表头, 字段 key, 列宽, 填写说明)
COLUMNS = [
    ("姓名*", "name", 12, "必填"),
    ("性别", "gender", 8, "男 / 女"),
    ("出生日期", "birth_date", 13, "YYYY-MM-DD"),
    ("身份证号", "id_card_no", 20, "18 位，建议文本格式"),
    ("联系电话", "phone", 14, ""),
    ("民族", "nation", 8, "如 汉"),
    ("文化程度", "education", 10, "如 大专"),
    ("住址", "address", 24, ""),
    ("体检类型", "exam_type", 18, "编码或中文，默认从业人员健康检查"),
    ("套餐编码", "package_code", 14, "如 PKG_PRACT，可空"),
    ("单位名称", "unit_name", 20, ""),
    ("行业编码", "industry_code", 10, "如 C，可空"),
    ("工种编码", "job_code", 10, "如 J001，可空"),
    ("行政区域编码", "region_code", 12, "如 610102，可空"),
    ("证类编码", "cert_type", 13, "CERT_HEALTH / CERT_TRAIN，可空"),
    ("批次号", "batch_no", 14, "集体体检批次，可空"),
    ("备注", "remark", 20, ""),
]

EXAM_TYPE_BY_NAME = {v: k for k, v in EXAM_TYPE_TEXT.items()}
ID_CARD_RE = re.compile(r"^\d{17}[0-9Xx]$")
DATE_RE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$")


def _header_key(value) -> str | None:
    if value is None:
        return None
    s = str(value).strip().replace("*", "").replace(" ", "")
    for label, key, _, _ in COLUMNS:
        if s == label.replace("*", "").replace(" ", ""):
            return key
    return None


def _cell_to_str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        return str(v)
    return str(v).strip()


def _load_code_maps(cur) -> dict:
    cur.execute("SELECT package_code, id, package_name, price FROM t_base_package WHERE is_deleted = 0 ORDER BY id")
    packages = {r[0]: {"id": r[1], "name": r[2], "price": float(r[3] or 0)} for r in cur.fetchall()}
    cur.execute("SELECT industry_code, id, industry_name FROM t_base_industry WHERE is_deleted = 0")
    industries = {r[0]: {"id": r[1], "name": r[2]} for r in cur.fetchall()}
    cur.execute("SELECT job_code, id, job_name FROM t_base_job WHERE is_deleted = 0")
    jobs = {r[0]: {"id": r[1], "name": r[2]} for r in cur.fetchall()}
    cur.execute("SELECT region_code, id, region_name FROM t_base_region WHERE is_deleted = 0")
    regions = {r[0]: {"id": r[1], "name": r[2]} for r in cur.fetchall()}
    cur.execute("SELECT cert_type_code, id, cert_type_name FROM t_base_cert_type WHERE is_deleted = 0")
    certs = {r[0]: {"id": r[1], "name": r[2]} for r in cur.fetchall()}
    return {"packages": packages, "industries": industries, "jobs": jobs, "regions": regions, "certs": certs}


def _norm_exam_type(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return "PRACTITIONER"
    if s in EXAM_TYPE_TEXT:
        return s
    if s in EXAM_TYPE_BY_NAME:
        return EXAM_TYPE_BY_NAME[s]
    raise BizError(f"体检类型无法识别：{s}（可选 {', '.join(EXAM_TYPE_TEXT.keys())}）")


def _norm_birth_date(raw: str) -> str | None:
    s = (raw or "").strip()
    if not s:
        return None
    m = DATE_RE.match(s)
    if not m:
        raise BizError("出生日期格式应为 YYYY-MM-DD")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return date(y, mo, d).strftime("%Y-%m-%d")
    except ValueError:
        raise BizError("出生日期不是有效日期")


def _normalize_row(raw: dict, maps: dict) -> tuple[dict, list[str]]:
    errors: list[str] = []
    name = (raw.get("name") or "").strip()
    if not name:
        errors.append("姓名必填")

    gender = (raw.get("gender") or "").strip()
    if gender in ("男", "M", "m", "男性"):
        gender = "男"
    elif gender in ("女", "F", "f", "女性"):
        gender = "女"
    elif gender:
        errors.append(f"性别无法识别：{gender}（应为 男/女）")
        gender = None

    id_card = (raw.get("id_card_no") or "").strip().upper()
    if id_card and not ID_CARD_RE.match(id_card):
        errors.append("身份证号应为 18 位（末位可为 X）")

    birth_date = None
    try:
        birth_date = _norm_birth_date(raw.get("birth_date"))
    except BizError as e:
        errors.append(str(e))

    exam_type = "PRACTITIONER"
    try:
        exam_type = _norm_exam_type(raw.get("exam_type"))
    except BizError as e:
        errors.append(str(e))

    def _check_code(field: str, value: str, table_map: dict, label: str) -> tuple[int | None, str | None]:
        value = (value or "").strip()
        if not value:
            return None, None
        hit = table_map.get(value)
        if not hit:
            errors.append(f"{label}编码不存在：{value}")
            return None, value
        return hit["id"], hit["name"]

    package_id, _ = _check_code("package_code", raw.get("package_code"), maps["packages"], "套餐")
    industry_id, _ = _check_code("industry_code", raw.get("industry_code"), maps["industries"], "行业")
    job_id, _ = _check_code("job_code", raw.get("job_code"), maps["jobs"], "工种")
    region_id, _ = _check_code("region_code", raw.get("region_code"), maps["regions"], "行政区域")
    cert_id, _ = _check_code("cert_type", raw.get("cert_type"), maps["certs"], "证类")

    data = {
        "name": name,
        "gender": gender,
        "birth_date": birth_date,
        "id_card_no": id_card or None,
        "phone": (raw.get("phone") or "").strip() or None,
        "nation": (raw.get("nation") or "").strip() or None,
        "education": (raw.get("education") or "").strip() or None,
        "address": (raw.get("address") or "").strip() or None,
        "exam_type": exam_type,
        "package_id": package_id,
        "unit_name": (raw.get("unit_name") or "").strip() or None,
        "industry_code": (raw.get("industry_code") or "").strip() or None,
        "job_code": (raw.get("job_code") or "").strip() or None,
        "region_code": (raw.get("region_code") or "").strip() or None,
        "cert_type": (raw.get("cert_type") or "").strip() or None,
        "batch_no": (raw.get("batch_no") or "").strip() or None,
        "remark": (raw.get("remark") or "").strip() or None,
    }
    # 编码存在性已校验；industry/job/region/cert 直接存编码（登记单存 code）
    return data, errors


def _import_one(cur, data: dict, username: str, user_id: int) -> str:
    person = PersonInline(
        name=data["name"], gender=data["gender"], birth_date=data["birth_date"],
        id_card_no=data["id_card_no"], phone=data["phone"], nation=data["nation"],
        education=data["education"], address=data["address"], region_code=data["region_code"],
    )
    body = RegCreate(
        person=person, exam_type=data["exam_type"], package_id=data["package_id"],
        unit_name=data["unit_name"], industry_code=data["industry_code"], job_code=data["job_code"],
        region_code=data["region_code"], cert_type=data["cert_type"], batch_no=data["batch_no"],
        remark=data["remark"], source="IMPORT",
    )
    person_id = _resolve_person(cur, body, username)
    reg_no = next_biz_no(cur, "TJ", "t_biz_registration", "reg_no")
    _insert_id(
        cur,
        """INSERT INTO t_biz_registration
           (reg_no, person_id, exam_type, package_id, unit_id, unit_name, industry_code,
            job_code, region_code, cert_type, batch_no, source, status, register_by, register_at,
            remark, created_by, created_at)
           VALUES (:reg_no, :pid, :et, :pkg, NULL, :uname, :ic, :jc, :rc, :ct, :bn, 'IMPORT',
                   'REGISTERED', :op_id, SYSDATE, :rm, :op_name, SYSDATE)
           RETURNING id INTO :new_id""",
        {
            "reg_no": reg_no, "pid": person_id, "et": data["exam_type"], "pkg": data["package_id"],
            "uname": data["unit_name"], "ic": data["industry_code"], "jc": data["job_code"],
            "rc": data["region_code"], "ct": data["cert_type"], "bn": data["batch_no"],
            "op_id": user_id, "op_name": username, "rm": data["remark"],
        },
    )
    cur.execute(
        "UPDATE t_biz_person SET first_reg_at = COALESCE(first_reg_at, SYSDATE), last_reg_at = SYSDATE WHERE id = :id",
        {"id": person_id},
    )
    return reg_no


# ============================ 模板下载 ============================
@router.get("/import/registration-template")
def download_template(user: dict = Depends(get_current_user)):
    with db_cursor() as cur:
        maps = _load_code_maps(cur)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "体检登记导入"
    head_fill = PatternFill("solid", fgColor="0F5132")
    head_font = Font(bold=True, color="FFFFFF", size=11, name="微软雅黑")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for idx, (label, _key, width, _note) in enumerate(COLUMNS, start=1):
        c = ws.cell(row=1, column=idx, value=label)
        c.fill = head_fill
        c.font = head_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"
    # 示例行（导入前请删除）
    sample = [
        "张三", "男", "1990-01-01", "61010219900101001X", "13800001111", "汉", "大专",
        "西安市新城区示例路1号", "从业人员健康检查", "PKG_PRACT", "西安康检演示单位", "C", "J001",
        "610102", "CERT_HEALTH", "IMP-DEMO-001", "示例行，正式导入前请删除",
    ]
    for idx, val in enumerate(sample, start=1):
        c = ws.cell(row=2, column=idx, value=val)
        c.font = Font(italic=True, color="909399", size=10)
        c.border = border
    # 身份证列文本格式
    ws.column_dimensions["D"].number_format = "@"

    ws2 = wb.create_sheet("编码对照")
    ws2.append(["类别", "编码", "名称", "备注"])
    for c in ws2[1]:
        c.fill = head_fill
        c.font = head_font
    rows = []
    for code, m in maps["packages"].items():
        rows.append(("套餐", code, m["name"], f"参考价 ¥{m['price']:.2f}"))
    for code, m in maps["industries"].items():
        rows.append(("行业", code, m["name"], ""))
    for code, m in maps["jobs"].items():
        rows.append(("工种", code, m["name"], ""))
    for code, m in maps["regions"].items():
        rows.append(("行政区域", code, m["name"], ""))
    for code, m in maps["certs"].items():
        rows.append(("证类", code, m["name"], ""))
    for code, name in EXAM_TYPE_TEXT.items():
        rows.append(("体检类型", code, name, "也可直接填中文名称"))
    for r in rows:
        ws2.append(list(r))
    for col, w in zip("ABCD", [12, 18, 28, 24]):
        ws2.column_dimensions[col].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="registration-template.xlsx"'},
    )


# ============================ 导入上传 ============================
@router.post("/import/registrations")
def import_registrations(
    file: UploadFile = File(...),
    dry_run: bool = Query(False, description="true 时仅校验不写库"),
    user: dict = Depends(get_current_user),
):
    username = current_username(user)
    user_id = user["id"]
    content = file.file.read()
    if not content:
        raise BizError("上传文件为空", status=400)
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception:
        raise BizError("无法解析该文件，请使用系统下载的 .xlsx 模板", status=400)
    ws = wb.worksheets[0]
    rows_iter = ws.iter_rows(values_only=True)
    try:
        header = next(rows_iter)
    except StopIteration:
        raise BizError("模板缺少表头", status=400)
    col_map: dict[str, int] = {}
    for idx, h in enumerate(header):
        key = _header_key(h)
        if key:
            col_map[key] = idx
    if "name" not in col_map:
        raise BizError("缺少「姓名*」列，请使用最新导入模板", status=400)

    with db_cursor() as cur:
        maps = _load_code_maps(cur)

    results: list[dict] = []
    success = 0
    failed = 0
    valid = 0
    for row_no, row in enumerate(rows_iter, start=2):
        if row is None or all(c is None or str(c).strip() == "" for c in row):
            continue
        raw = {}
        for key, idx in col_map.items():
            raw[key] = _cell_to_str(row[idx]) if idx < len(row) else ""
        data, errors = _normalize_row(raw, maps)
        name = data.get("name") or raw.get("name", "")
        if errors:
            failed += 1
            results.append({"row": row_no, "name": name, "status": "failed", "message": "；".join(errors)})
            continue
        if dry_run:
            valid += 1
            results.append({"row": row_no, "name": name, "status": "valid", "message": "校验通过（预检未写入）"})
            continue
        try:
            with db_cursor() as cur:
                reg_no = _import_one(cur, data, username, user_id)
            success += 1
            results.append({"row": row_no, "name": name, "status": "success", "reg_no": reg_no, "message": "导入成功"})
        except Exception as e:  # 单行失败回滚，不影响其它行
            failed += 1
            results.append({"row": row_no, "name": name, "status": "failed", "message": str(e)[:200]})

    return ok({
        "dry_run": dry_run,
        "total": success + failed + valid,
        "success": success,
        "failed": failed,
        "valid": valid,
        "results": results,
    }, "预检完成" if dry_run else f"导入完成：成功 {success} 条，失败 {failed} 条")
