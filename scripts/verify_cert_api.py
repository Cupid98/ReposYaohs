# -*- coding: utf-8 -*-
"""P3-1 证件打印候选接口只读验证（不写库）。

用法：python scripts/verify_cert_api.py
依赖：后端 http://127.0.0.1:8000 已启动，内置 admin/Admin@123。
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.request

BASE = "http://127.0.0.1:8000/api"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    return json.loads(op.open(req, timeout=30).read().decode("utf-8"))


def main():
    lg = call("POST", "/auth/login", payload={"username": "admin", "password": admin_password()})
    assert lg["code"] == 0, lg
    token = lg["data"]["token"]

    r = call("GET", "/biz/cert-candidates?page=1&page_size=20", token)
    assert r["code"] == 0, r
    items = r["data"]["list"]
    total = r["data"]["total"]
    print(f"[OK] candidates total={total}")
    assert total >= 3, "演示库应至少有 3 份 PASS/AUDITED 报告"
    for x in items:
        assert x["cert_no_preview"].startswith(("JK", "PX")), x
        assert x["issue_date"] and x["valid_until"], x
        print("  -", x["reg_no"], x["person_name"], x["cert_type_name"],
              x["cert_no_preview"], x["issue_date"], "->", x["valid_until"])

    rt = call("GET", "/biz/cert-candidates?cert_type=CERT_TRAIN", token)
    print(f"[OK] CERT_TRAIN filter total={rt['data']['total']}（当前演示单均为健康证，可为 0）")

    rk = call("GET", "/biz/cert-candidates?keyword=%E5%BC%A0%E4%B8%89", token)
    assert rk["data"]["total"] == 1, rk["data"]["total"]
    print("[OK] keyword=张三 total=1")

    print("VERIFY CERT API PASSED")


if __name__ == "__main__":
    main()
