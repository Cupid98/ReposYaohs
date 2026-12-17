# -*- coding: utf-8 -*-
"""E2E 分支验证：总检结论 TRANSFER（调离）-> 生成报告 -> REPORT 来源黑名单联动。

任务 #34。纯 HTTP，在本地 dev 库新建带【E2E调离自测】前缀的单据，走到 PENDING_AUDIT 后
以 TRANSFER 提交总检（生成 report，结论=TRANSFER），再以 source_type=REPORT 关联该登记单/报告
创建禁忌黑名单，验证人员回填、reg/report 关联、重复 409，最后软删黑名单（自清理）。
登记单与报告保留（带前缀），不自动删除。

用法：python scripts/verify_e2e_transfer_blacklist.py
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = admin_password()

passed = 0
failed = 0
reg_id = report_id = blacklist_id = None


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"[PASS] {name}")
    else:
        failed += 1
        print(f"[FAIL] {name} :: {detail}")


def call(method, path, payload=None, token=None):
    url = BASE + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def must_ok(step, code, body):
    ok = code == 200 and body.get("code") == 0
    check(step, ok, f"http={code} body={body}")
    if not ok:
        print("  -> 终止。")
        sys.exit(1)
    return body.get("data") or {}


def login():
    code, body = call("POST", "/api/auth/login", {"username": USERNAME, "password": PASSWORD})
    token = (body.get("data") or {}).get("token")
    check("登录 admin", code == 200 and bool(token), f"http={code} body={body}")
    return token


def pick_package(token):
    _, pkgs_b = call("GET", "/api/base/packages?page=1&page_size=1000", token=token)
    packages = (pkgs_b.get("data") or {}).get("list") or []
    _, pi_b = call("GET", "/api/base/package-items?page=1&page_size=1000", token=token)
    pkg_items = (pi_b.get("data") or {}).get("list") or []
    _, ei_b = call("GET", "/api/base/exam-items?page=1&page_size=1000", token=token)
    exam_items = {e["id"]: e for e in ((ei_b.get("data") or {}).get("list") or [])}
    by_pkg = {}
    for pi in pkg_items:
        by_pkg.setdefault(pi["package_id"], []).append(pi)
    candidates = []
    for p in packages:
        valid = []
        for pi in by_pkg.get(p["id"], []):
            ei = exam_items.get(pi.get("exam_item_id"))
            if ei and ei.get("dept_id"):
                valid.append(ei)
        if valid and float(p.get("price") or 0) > 0:
            candidates.append((p, valid))
    check("存在可用套餐", len(candidates) > 0, f"packages={len(packages)}")
    preferred = [c for c in candidates if 2 <= len(c[1]) <= 12]
    p, valid = sorted(preferred or candidates, key=lambda c: len(c[1]))[0]
    print(f"  选用套餐：#{p['id']} {p.get('package_name')} 有效项目={len(valid)}")
    return p


def main():
    global reg_id, report_id, blacklist_id
    token = login()
    if not token:
        sys.exit(2)
    package = pick_package(token)

    ts = int(time.time())
    id_card = f"99999919900101{ts % 10000:04d}"
    person_name = f"【E2E调离自测】{ts % 100000}"
    today = time.strftime("%Y-%m-%d")

    # 1) 登记
    code, body = call("POST", "/api/biz/registrations", {
        "exam_type": "PRACTITIONER", "package_id": package["id"],
        "unit_name": "【E2E自测】调离分支单位",
        "person": {"name": person_name, "gender": "男", "id_card_no": id_card},
        "source": "MANUAL", "remark": f"E2E TRANSFER 分支验证 {today}",
    }, token=token)
    reg_id = must_ok("1. 新建登记", code, body)["id"]
    print(f"  reg_id={reg_id} person={person_name}")

    # 2) 收费
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/charge", {
        "pay_type": "现金",
        "items": [{"item_name": package.get("package_name") or "体检套餐", "qty": 1,
                   "price": float(package.get("price") or 0)}],
    }, token=token)
    must_ok("2. 收费", code, body)

    # 3) 分检
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/assign", {}, token=token)
    order_count = must_ok("3. 分检", code, body).get("order_count")

    # 4) 分科室录入正常结果 -> PENDING_AUDIT
    code, body = call("GET", f"/api/biz/exam-orders?reg_id={reg_id}&page=1&page_size=1000", token=token)
    orders = (body.get("data") or {}).get("list") or []
    groups = {}
    for o in orders:
        groups.setdefault(o["dept_id"], []).append(o)
    for dept_id, grp in groups.items():
        items = [{"reg_id": reg_id, "order_id": o["id"], "exam_item_id": o.get("exam_item_id"),
                  "item_name": o.get("item_name"), "result_value": "未见异常",
                  "is_abnormal": 0, "result_status": "NORMAL"} for o in grp]
        code, body = call("POST", "/api/biz/exam-results/batch",
                          {"dept_id": dept_id, "items": items}, token=token)
        must_ok(f"4. 科室#{dept_id} 录入 {len(items)} 项", code, body)
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    check("检查完成后进入 PENDING_AUDIT", d.get("status") == "PENDING_AUDIT", f"status={d.get('status')}")

    # 5) 总检结论 TRANSFER（调离）
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/audit", {
        "overall_result": "TRANSFER",
        "chief_opinion": "【E2E自测】发现职业禁忌相关情况，建议调离接触直接入口食品的岗位，并按规定复查。",
    }, token=token)
    report_id = must_ok("5. 总检审核（TRANSFER 调离）", code, body)["report_id"]
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    report = d.get("report") or {}
    check("总检后登记单 AUDITED", d.get("status") == "AUDITED", f"status={d.get('status')}")
    check("报告总体结论=TRANSFER", report.get("overall_result") == "TRANSFER",
          f"overall={report.get('overall_result')}")
    check("报告状态 AUDITED", report.get("report_status") == "AUDITED",
          f"report_status={report.get('report_status')}")

    # 6) REPORT 来源黑名单联动（仅传 reg_id/report_id + 类别，验证人员回填）
    code, body = call("POST", "/api/biz/blacklist", {
        "reg_id": reg_id, "report_id": report_id,
        "category": "OTHER", "disease_name": "职业禁忌（调离）-E2E自测",
        "source_type": "REPORT", "found_date": today,
        "remark": "E2E TRANSFER 分支自动验证，可删除",
    }, token=token)
    blacklist_id = must_ok("6. 以 REPORT 来源创建禁忌标识", code, body).get("blacklist_id")

    code, body = call("GET", f"/api/biz/blacklist/{blacklist_id}", token=token)
    b = body.get("data") or {}
    check("黑名单 source_type=REPORT", b.get("source_type") == "REPORT", f"source={b.get('source_type')}")
    check("黑名单关联 reg_id/report_id",
          str(b.get("reg_id")) == str(reg_id) and str(b.get("report_id")) == str(report_id),
          f"reg={b.get('reg_id')} rep={b.get('report_id')}")
    check("仅传 reg_id/report_id 时人员回填", b.get("name") == person_name,
          f"name={b.get('name')!r} expect={person_name!r}")

    # 7) 同登记单+同类别重复 -> 409
    code, body = call("POST", "/api/biz/blacklist", {
        "reg_id": reg_id, "report_id": report_id,
        "category": "OTHER", "disease_name": "职业禁忌（调离）-E2E自测重复",
        "source_type": "REPORT", "found_date": today,
    }, token=token)
    check("重复标识被拦截(409)", code == 409, f"http={code} body={body}")

    # 8) reg_id 反查 ACTIVE 可见
    code, body = call("GET", f"/api/biz/blacklist?reg_id={reg_id}&status=ACTIVE&page=1&page_size=50", token=token)
    ids = [x.get("blacklist_id") for x in (body.get("data") or {}).get("list", [])]
    check("reg_id 反查包含该 ACTIVE 记录", blacklist_id in ids, f"ids={ids}")

    # 9) 软删黑名单（自清理）
    code, body = call("DELETE", f"/api/biz/blacklist/{blacklist_id}", token=token)
    check("黑名单软删 200", code == 200 and body.get("code") == 0, f"http={code} body={body}")
    code, body = call("GET", f"/api/biz/blacklist?reg_id={reg_id}&status=ACTIVE&page=1&page_size=50", token=token)
    ids = [x.get("blacklist_id") for x in (body.get("data") or {}).get("list", [])]
    check("软删后 reg_id ACTIVE 列表不含", blacklist_id not in ids, f"ids={ids}")

    print("\n" + "=" * 64)
    print(f"TRANSFER 分支完成：PASS={passed} FAIL={failed}")
    print(f"  登记单 reg_id={reg_id}（终态 AUDITED / 结论 TRANSFER）")
    print(f"  报告 report_id={report_id}（report_no 见报告详情，overall=TRANSFER）")
    print(f"  黑名单 blacklist_id={blacklist_id} 已软删（自清理，is_deleted=1）")
    print("  登记单/报告保留在库（带【E2E调离自测】前缀），未自动删除。")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
