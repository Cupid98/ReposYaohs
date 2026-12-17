# -*- coding: utf-8 -*-
"""P2-3 A4 报告预览：验证 GET /biz/reports/1 返回科室原始检查结果 exam_results。只读。"""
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

    r = get("/biz/reports/1", token)
    assert r["code"] == 0, r
    d = r["data"]
    print("report:", d["report_no"], d["person_name"], d["overall_result"], d["report_status"])
    print("reg:", d["reg_no"], d["exam_type"], "unit=", d.get("unit_name"), "cert=", d.get("cert_type"))
    print("report_items:", len(d.get("items") or []))
    er = d.get("exam_results") or []
    print("exam_results:", len(er))
    for x in er:
        print("  ", x.get("dept_name"), "|", x.get("item_name"), "|",
              x.get("result_value") or x.get("result_num"), x.get("unit") or "",
              "| ref:", x.get("reference_range"), "| abn=", x.get("is_abnormal"),
              "| doctor:", x.get("doctor_name"))
    assert len(er) > 0, "exam_results 为空，A4 报告将无科室明细"
    print("REPORT DETAIL OK")


if __name__ == "__main__":
    main()
