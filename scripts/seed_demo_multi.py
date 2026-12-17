# -*- coding: utf-8 -*-
"""
体检康 · 批量造多状态演示单据（走后端真实状态机，数据规范、可复现）。

覆盖状态：REGISTERED / CHARGED / ASSIGNED / EXAMINING / PENDING_AUDIT / AUDITED
（REPORTED 由张三 TJ202612160001 代表，本脚本不重复造已出具报告单）

幂等：按批次号 batch_no=DEMO-MULTI-20261216 查询，已存在则整体跳过，不重复创建。
前置：后端 127.0.0.1:8000 运行中；admin/Admin@123 可登录；PKG_PRACT(package_id=1) 已配置 8 项。

用法：
    $env:PYTHONIOENCODING="utf-8"; python scripts/seed_demo_multi.py
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.request
import urllib.error
from collections import Counter

BASE = "http://127.0.0.1:8000/api"
BATCH = "DEMO-MULTI-20261216"
ADMIN = {"username": "admin", "password": admin_password()}

# 禁用系统代理，避免本地请求被挂起
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token=None, body=None):
    url = BASE + path
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json; charset=utf-8")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with _OPENER.open(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {detail}")
    if payload.get("code") != 0:
        raise RuntimeError(f"{method} {path} -> code={payload.get('code')} msg={payload.get('message')}")
    return payload.get("data")


def login():
    return call("POST", "/auth/login", body=ADMIN)["token"]


def build_charge_items(token):
    """取从业人员套餐 8 个项目，按套餐价 120 均摊每项 15.00 构造收费明细。"""
    resp = call("GET", "/base/exam-items?page=1&page_size=500", token)
    items = sorted(resp["list"], key=lambda x: x["id"])[:8]
    assert len(items) == 8, f"体检项目不足 8 项，实际 {len(items)}"
    return [
        {
            "exam_item_id": it["id"],
            "item_name": it["item_name"],
            "qty": 1,
            "price": 15.0,
            "dept_id": it.get("dept_id") or 1,
        }
        for it in items
    ]


def process(spec, token, charge_items):
    target = spec["target"]
    reg_body = {
        "exam_type": "PRACTITIONER",
        "package_id": 1,
        "unit_name": spec["unit"],
        "industry_code": spec["industry"],
        "job_code": spec["job"],
        "region_code": spec["region"],
        "cert_type": "CERT_HEALTH",
        "batch_no": BATCH,
        "source": "MANUAL",
        "remark": f"批量演示数据-目标状态{target}",
    }
    if spec.get("person_id"):
        reg_body["person_id"] = spec["person_id"]
    else:
        reg_body["person"] = spec["person"]

    reg = call("POST", "/biz/registrations", token, reg_body)
    rid, rno = reg["id"], reg["reg_no"]

    # 收费（CHARGED 及之后状态）
    if target in ("CHARGED", "ASSIGNED", "EXAMINING", "PENDING_AUDIT", "AUDITED"):
        call("POST", f"/biz/registrations/{rid}/charge", token, {
            "pay_type": "现金", "discount": 0, "paid_amount": 120.0,
            "invoice_no": spec["invoice"], "items": charge_items,
        })

    # 分检（ASSIGNED 及之后）
    if target in ("ASSIGNED", "EXAMINING", "PENDING_AUDIT", "AUDITED"):
        call("POST", f"/biz/registrations/{rid}/assign", token, {})

    # 检查中：只录入前 3 项，状态应停在 EXAMINING
    if target == "EXAMINING":
        orders = call("GET", f"/biz/exam-orders?reg_id={rid}&page=1&page_size=200", token)["list"]
        pick = orders[:3]
        batch_items = [
            {
                "reg_id": rid, "order_id": o["id"], "exam_item_id": o["exam_item_id"],
                "item_name": o["item_name"], "result_value": "正常", "is_abnormal": 0,
            }
            for o in pick
        ]
        call("POST", "/biz/exam-results/batch", token, {"dept_id": 1, "items": batch_items})

    # 待总检 / 已审核：全部 8 项按科室分组录入，完成后自动 PENDING_AUDIT
    if target in ("PENDING_AUDIT", "AUDITED"):
        orders = call("GET", f"/biz/exam-orders?reg_id={rid}&page=1&page_size=200", token)["list"]
        groups = {}
        for o in orders:
            groups.setdefault(o["dept_id"], []).append(o)
        for dept, gs in groups.items():
            batch_items = [
                {
                    "reg_id": rid, "order_id": o["id"], "exam_item_id": o["exam_item_id"],
                    "item_name": o["item_name"], "result_value": "正常", "is_abnormal": 0,
                }
                for o in gs
            ]
            call("POST", "/biz/exam-results/batch", token, {"dept_id": int(dept), "items": batch_items})

    # 已审核：总检审核生成报告（不出具，停在 AUDITED）
    if target == "AUDITED":
        call("POST", f"/biz/registrations/{rid}/audit", token, {
            "overall_result": "PASS",
            "chief_opinion": "各科室检查结果未见明显异常，符合从业人员健康检查合格标准。",
        })

    detail = call("GET", f"/biz/registrations/{rid}", token)
    actual = detail["status"]
    if actual != target:
        raise RuntimeError(f"{rno} 期望状态 {target}，实际 {actual}")
    return rid, rno, actual, spec.get("person_id") or spec["person"]["name"]


SPECS = [
    {
        "target": "REGISTERED", "unit": "西安餐饮示范店", "industry": "H", "job": "J001", "region": "610102",
        "person": {"name": "王五", "gender": "男", "birth_date": "1992-01-15", "id_card_no": "610102199201151234",
                    "nation": "汉族", "education": "高中", "phone": "13900001001",
                    "address": "陕西省西安市新城区演示路2号", "region_code": "610102"},
    },
    {
        "target": "CHARGED", "unit": "西安安康食品加工厂", "industry": "C", "job": "J002", "region": "610103",
        "invoice": "FP202612160002",
        "person": {"name": "赵六", "gender": "女", "birth_date": "1993-02-20", "id_card_no": "610103199302202345",
                    "nation": "汉族", "education": "大专", "phone": "13900001002",
                    "address": "陕西省西安市碑林区演示路3号", "region_code": "610103"},
    },
    {
        "target": "ASSIGNED", "unit": "西安惠民超市", "industry": "F", "job": "J003", "region": "610113",
        "invoice": "FP202612160003",
        "person": {"name": "孙七", "gender": "男", "birth_date": "1994-03-25", "id_card_no": "610113199403253456",
                    "nation": "汉族", "education": "本科", "phone": "13900001003",
                    "address": "陕西省西安市雁塔区演示路4号", "region_code": "610113"},
    },
    {
        "target": "EXAMINING", "unit": "西安洁净保洁公司", "industry": "O", "job": "J004", "region": "610104",
        "invoice": "FP202612160004", "person_id": 2,
    },
    {
        "target": "PENDING_AUDIT", "unit": "西安丽人美容美发店", "industry": "O", "job": "J005", "region": "610102",
        "invoice": "FP202612160005",
        "person": {"name": "周八", "gender": "女", "birth_date": "1995-04-30", "id_card_no": "610102199504304567",
                    "nation": "回族", "education": "中专", "phone": "13900001005",
                    "address": "陕西省西安市新城区演示路5号", "region_code": "610102"},
    },
    {
        "target": "AUDITED", "unit": "西安社区卫生服务中心", "industry": "Q", "job": "J006", "region": "610113",
        "invoice": "FP202612160006",
        "person": {"name": "吴九", "gender": "男", "birth_date": "1996-05-05", "id_card_no": "610113199605055678",
                    "nation": "汉族", "education": "本科", "phone": "13900001006",
                    "address": "陕西省西安市雁塔区演示路6号", "region_code": "610113"},
    },
]


def main():
    token = login()
    print("[1/3] 登录成功")

    exist = call("GET", f"/biz/registrations?batch_no={BATCH}&page=1&page_size=1000", token)
    if exist.get("total", 0) > 0:
        print(f"[SKIP] 批次 {BATCH} 已存在 {exist['total']} 条单据，跳过创建（如需重造请先清理该批次）。")
        return

    charge_items = build_charge_items(token)
    print(f"[2/3] 收费明细模板 {len(charge_items)} 项，每项 15.00，合计 120.00")

    print("[3/3] 按状态机逐条造数 ...")
    results = []
    for spec in SPECS:
        rid, rno, status, name = process(spec, token, charge_items)
        results.append((rid, rno, status, name, spec["unit"]))
        print(f"  - reg_id={rid:<3} {rno}  {status:<14} {name} / {spec['unit']}")

    rows = call("GET", f"/biz/registrations?batch_no={BATCH}&page=1&page_size=1000", token)["list"]
    counter = Counter(r["status"] for r in rows)
    print("\n===== 批次造数完成 =====")
    print(f"批次 {BATCH} 共 {len(rows)} 条，状态分布：{dict(counter)}")
    for r in sorted(rows, key=lambda x: x["id"]):
        print(f"  {r['reg_no']}  {r['status']:<14} {r.get('person_name')}  {r.get('unit_name')}")


if __name__ == "__main__":
    main()
