# -*- coding: utf-8 -*-
"""P2-1 查询统计接口冒烟：登录 admin，调用 overview/workload/arrival，打印关键结果。
只读，不写库。用法：python scripts/verify_stats.py
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.request

BASE = "http://127.0.0.1:8000/api"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, payload):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    return json.loads(opener.open(req, timeout=30).read().decode("utf-8"))


def get(path, token):
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"Bearer {token}"})
    return json.loads(opener.open(req, timeout=30).read().decode("utf-8"))


def main():
    login = post("/auth/login", {"username": "admin", "password": admin_password()})
    assert login.get("code") == 0, login
    token = login["data"]["token"]
    print("[OK] login as admin")

    r = get("/biz/stats/overview", token)
    assert r["code"] == 0, r
    o = r["data"]
    print("\n== overview cards ==")
    print(json.dumps(o["cards"], ensure_ascii=False))
    print("status_dist:", [(x["code"], x["count"]) for x in o["status_dist"]])
    print("exam_type_dist:", [(x["code"], x["count"]) for x in o["exam_type_dist"]])
    print("industry_dist:", [(x.get("name") or x["code"], x["count"]) for x in o["industry_dist"]])
    print("region_dist:", [(x.get("name") or x["code"], x["count"]) for x in o["region_dist"]])
    print("job_dist:", [(x.get("name") or x["code"], x["count"]) for x in o["job_dist"]])
    print("dept_dist:", [(x.get("name"), x["done_count"], x["reg_count"]) for x in o["dept_dist"]])

    r = get("/biz/stats/workload", token)
    assert r["code"] == 0, r
    w = r["data"]
    print("\n== workload ==")
    print("users:", len(w["list"]), " dept_workload:", len(w["dept_workload"]))
    for u in w["list"][:8]:
        print("  ", u.get("real_name") or u.get("username"),
              "reg", u["register_count"], "charge", u["charge_count"],
              "exam", u["exam_count"], "audit", u["audit_count"],
              "report", u["report_count"], "total", u["total"])
    print("dept_workload:", [(d["dept_name"], d["result_count"], d["reg_count"], d["abnormal_count"]) for d in w["dept_workload"]])

    for gb in ["industry", "region", "job", "status"]:
        r = get(f"/biz/stats/arrival?group_by={gb}", token)
        assert r["code"] == 0, r
        a = r["data"]
        print(f"\n== arrival[{gb}] rows={len(a['list'])} ==")
        for row in a["list"][:6]:
            print("  ", row.get("dim_name") or row.get("dim_code"),
                  "reg", row["reg_count"], "charged", row["charged_count"],
                  "examined", row["examined_count"], "reported", row["reported_count"],
                  "pass", row["pass_count"], "fail", row["fail_count"])

    # 带筛选参数（日期范围 + 状态）验证绑定
    r = get("/biz/stats/overview?date_from=2026-12-01&date_to=2026-12-31&status=REPORTED", token)
    assert r["code"] == 0, r
    print("\n[OK] overview with filters, reg_count =", r["data"]["cards"]["reg_count"])

    print("\nALL STATS ENDPOINTS OK")


if __name__ == "__main__":
    main()
