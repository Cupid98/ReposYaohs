# -*- coding: utf-8 -*-
"""E2E 端到端验证：体检登记 -> 收费 -> 分检 -> 科室检查 -> 总检审核 -> 出具报告 -> 打印。

任务 #33。纯 HTTP（urllib，绕过系统代理），在本地 dev 库创建一张带【E2E自测】前缀的
独立测试单据走完整状态机，不修改/删除任何既有业务数据，不重启服务。

用法：
  python scripts/verify_e2e_reg_to_report.py

说明：
- 每次运行新建唯一人员（虚构身份证）与登记单，可重复执行；
- 流程结束后单据停在 REPORTED/PRINTED，脚本不自动删除（已走流程的单据无法走登记删除接口，
  物理清理需另行确认 SQL）；末尾打印 reg_id / report_id 便于人工核对与清理。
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
reg_id = None
report_id = None
reg_no = None
report_no = None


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
        print("  -> 终止后续步骤（避免连锁误判）。")
        sys.exit(1)
    return body.get("data") or {}


def login():
    code, body = call("POST", "/api/auth/login", {"username": USERNAME, "password": PASSWORD})
    token = (body.get("data") or {}).get("token")
    check("登录 admin", code == 200 and bool(token), f"http={code} body={body}")
    return token


def pick_package(token):
    """选一个套餐：其套餐项目关联的体检项目均有科室，且项目数适中（2~12），价格>0。"""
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
        items = by_pkg.get(p["id"], [])
        valid = []
        for pi in items:
            ei = exam_items.get(pi.get("exam_item_id"))
            if ei and ei.get("dept_id"):
                valid.append({"exam_item_id": ei["id"], "item_name": ei.get("item_name"),
                              "dept_id": ei["dept_id"], "unit": ei.get("unit")})
        if valid and float(p.get("price") or 0) > 0:
            candidates.append((p, valid))

    check("存在「项目齐全且有科室、价格>0」的套餐", len(candidates) > 0,
          f"packages={len(packages)} package_items={len(pkg_items)} exam_items={len(exam_items)}")
    if not candidates:
        return None, []

    # 优先项目数 2~12 的套餐，避免录入过多；否则取项目数最少的可用套餐
    preferred = [c for c in candidates if 2 <= len(c[1]) <= 12]
    p, valid = sorted(preferred or candidates, key=lambda c: len(c[1]))[0]
    print(f"  选用套餐：#{p['id']} {p.get('package_name')} 价格={p.get('price')} 有效项目={len(valid)}")
    return p, valid


def main():
    global reg_id, report_id, reg_no, report_no
    token = login()
    if not token:
        sys.exit(2)

    package, pkg_items = pick_package(token)
    if not package:
        print("基础数据不足，无法走通分检，请先在基础数据中配置套餐项目与科室。")
        sys.exit(2)

    ts = int(time.time())
    id_card = f"99999919900101{ts % 10000:04d}"
    person_name = f"【E2E自测】流程{ts % 100000}"
    today = time.strftime("%Y-%m-%d")

    # 1) 新建登记（内联人员，身份证唯一 -> 新建档案）
    code, body = call("POST", "/api/biz/registrations", {
        "exam_type": "PRACTITIONER",
        "package_id": package["id"],
        "unit_name": "【E2E自测】演示单位",
        "person": {"name": person_name, "gender": "男", "id_card_no": id_card},
        "source": "MANUAL",
        "remark": f"E2E 全流程自动验证 {today}，可清理",
    }, token=token)
    data = must_ok("1. 新建体检登记", code, body)
    reg_id = data["id"]
    reg_no = data["reg_no"]
    print(f"  reg_id={reg_id} reg_no={reg_no} person={person_name} id_card={id_card}")

    # 2) 登记详情：初始状态 REGISTERED，人员/套餐正确
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = must_ok("2. 登记详情可查", code, body)
    check("初始状态为 REGISTERED", d.get("status") == "REGISTERED", f"status={d.get('status')}")
    check("登记关联人员姓名正确", (d.get("person") or {}).get("name") == person_name,
          f"person={d.get('person')}")
    check("登记关联套餐正确", d.get("package_id") == package["id"], f"package_id={d.get('package_id')}")

    # 3) 收费（按套餐价生成一条收费明细，total=package.price）
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/charge", {
        "pay_type": "现金",
        "items": [{"item_name": package.get("package_name") or "体检套餐", "qty": 1,
                   "price": float(package.get("price") or 0)}],
    }, token=token)
    cdata = must_ok("3. 收费成功", code, body)
    check("收费金额=套餐价", abs(float(cdata.get("total") or 0) - float(package["price"])) < 0.01,
          f"total={cdata.get('total')} pkg_price={package.get('price')}")
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    check("收费后状态 CHARGED", d.get("status") == "CHARGED", f"status={d.get('status')}")
    check("已生成收费单与明细", bool(d.get("charge")) and len(d.get("charge_items") or []) >= 1,
          f"charge={d.get('charge')} items={len(d.get('charge_items') or [])}")

    # 4) 分检（生成科室指引单）
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/assign", {}, token=token)
    adata = must_ok("4. 分检成功并生成指引单", code, body)
    order_count = adata.get("order_count")
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    orders = d.get("orders") or []
    check("分检后状态 ASSIGNED", d.get("status") == "ASSIGNED", f"status={d.get('status')}")
    check("指引单数量=分检返回数量且均为 PENDING",
          len(orders) == order_count and all(o.get("status") == "PENDING" for o in orders),
          f"orders={len(orders)} order_count={order_count}")

    # 5) 科室检查结果录入（按科室分组批量提交，全部置 DONE）
    code, body = call("GET", f"/api/biz/exam-orders?reg_id={reg_id}&page=1&page_size=1000", token=token)
    orders = (body.get("data") or {}).get("list") or []
    check("检查订单查询返回指引单", len(orders) == order_count, f"orders={len(orders)}")
    groups = {}
    for o in orders:
        groups.setdefault(o["dept_id"], []).append(o)
    saved_total = 0
    for dept_id, grp in groups.items():
        items = [{
            "reg_id": reg_id,
            "order_id": o["id"],
            "exam_item_id": o.get("exam_item_id"),
            "item_name": o.get("item_name"),
            "result_value": "未见异常",
            "is_abnormal": 0,
            "result_status": "NORMAL",
        } for o in grp]
        code, body = call("POST", "/api/biz/exam-results/batch",
                          {"dept_id": dept_id, "items": items}, token=token)
        rdata = must_ok(f"5. 科室#{dept_id} 批量录入 {len(items)} 项", code, body)
        saved_total += rdata.get("saved") or 0
    check("累计录入结果数=指引单数", saved_total == len(orders), f"saved={saved_total} orders={len(orders)}")

    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    orders = d.get("orders") or []
    results = d.get("results") or []
    check("全部指引单 DONE", len(orders) > 0 and all(o.get("status") == "DONE" for o in orders),
          f"statuses={[o.get('status') for o in orders]}")
    check("检查结果数=指引单数", len(results) == len(orders), f"results={len(results)} orders={len(orders)}")
    check("全部完成后登记单推进到 PENDING_AUDIT", d.get("status") == "PENDING_AUDIT",
          f"status={d.get('status')}")

    # 6) 总检审核（生成报告 + 汇总报告明细）
    chief = "【E2E自测】各科室检查结果未见明显异常，综合评定为合格。"
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/audit", {
        "overall_result": "PASS",
        "chief_opinion": chief,
    }, token=token)
    adata = must_ok("6. 总检审核完成并生成报告", code, body)
    report_id = adata.get("report_id")
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    report = d.get("report") or {}
    check("总检后状态 AUDITED", d.get("status") == "AUDITED", f"status={d.get('status')}")
    check("报告已生成且结论 PASS / 状态 AUDITED",
          report.get("id") == report_id and report.get("overall_result") == "PASS"
          and report.get("report_status") == "AUDITED",
          f"report={report}")
    # 报告明细（report_item）由 audit 汇总，需走报告详情接口（登记详情不内嵌 items）
    code, body = call("GET", f"/api/biz/reports/{report_id}", token=token)
    rep6 = body.get("data") or {}
    check("报告明细已汇总（report_item 条数=检查结果数）",
          len(rep6.get("items") or []) == len(d.get("results") or []),
          f"report_items={len(rep6.get('items') or [])} results={len(d.get('results') or [])}")

    # 7) 出具报告（登记单 -> REPORTED）
    code, body = call("POST", f"/api/biz/registrations/{reg_id}/report", {}, token=token)
    must_ok("7. 出具报告", code, body)
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    check("出具后状态 REPORTED", d.get("status") == "REPORTED", f"status={d.get('status')}")

    # 8) 报告详情（正式报告数据完整）
    code, body = call("GET", f"/api/biz/reports/{report_id}", token=token)
    rep = must_ok("8. 报告详情可查", code, body)
    report_no = rep.get("report_no")
    check("报告号生成", bool(report_no), f"report_no={report_no}")
    check("报告人员/结论正确", rep.get("person_name") == person_name and rep.get("overall_result") == "PASS",
          f"person={rep.get('person_name')} overall={rep.get('overall_result')}")
    check("报告明细 items 非空", len(rep.get("items") or []) > 0, f"items={len(rep.get('items') or [])}")
    check("报告含科室原始结果 exam_results", len(rep.get("exam_results") or []) == len(orders),
          f"exam_results={len(rep.get('exam_results') or [])} orders={len(orders)}")
    check("主检意见已落库", bool(rep.get("chief_opinion")) and "E2E" in (rep.get("chief_opinion") or ""),
          f"chief_opinion={rep.get('chief_opinion')}")

    # 9) 模拟打印（报告状态 -> PRINTED）
    code, body = call("POST", f"/api/biz/reports/{report_id}/print", {}, token=token)
    must_ok("9. 报告打印登记", code, body)
    code, body = call("GET", f"/api/biz/reports/{report_id}", token=token)
    rep = body.get("data") or {}
    check("打印后报告状态 PRINTED 且有打印时间",
          rep.get("report_status") == "PRINTED" and bool(rep.get("print_at")),
          f"status={rep.get('report_status')} print_at={rep.get('print_at')}")

    # 10) 终态
    code, body = call("GET", f"/api/biz/registrations/{reg_id}", token=token)
    d = body.get("data") or {}
    check("最终登记单状态 REPORTED（已出报告）", d.get("status") == "REPORTED", f"status={d.get('status')}")

    print("\n" + "=" * 64)
    print(f"E2E 流程完成：PASS={passed} FAIL={failed}")
    print(f"  登记单：reg_id={reg_id} reg_no={reg_no} 终态={d.get('status')}")
    print(f"  报告：  report_id={report_id} report_no={report_no} 状态={rep.get('report_status')}")
    print(f"  人员：  person_name={person_name} id_card={id_card}")
    print("  说明：测试单据保留在库中（带【E2E自测】前缀），未自动删除；")
    print("        如需物理清理，请在确认后按 reg_id/report_id/person_id 执行对应 DELETE（外键关联）。")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
