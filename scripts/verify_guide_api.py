# -*- coding: utf-8 -*-
"""P3-2 体检指引单 / 条码只读验证（不写库）。

用法：python scripts/verify_guide_api.py
依赖：后端 http://127.0.0.1:8000 已启动，内置 admin/Admin@123。
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000/api"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token=None, payload=None, raw=False):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    resp = op.open(req, timeout=30)
    body = resp.read()
    if raw:
        return resp.headers.get("Content-Type"), body
    return json.loads(body.decode("utf-8"))


def main():
    lg = call("POST", "/auth/login", payload={"username": "admin", "password": admin_password()})
    assert lg["code"] == 0, lg
    token = lg["data"]["token"]

    # 1) 条码 SVG
    ct, svg = call("GET", "/biz/barcode?text=" + urllib.parse.quote("TJ202612160001"), token, raw=True)
    assert "svg" in ct, ct
    assert b"<svg" in svg and b"TJ202612160001" in svg, "条码 SVG 内容异常"
    print(f"[OK] barcode SVG {len(svg)} bytes, content-type={ct}")

    # 2) 登记详情 + 科室指引分组
    d = call("GET", "/biz/registrations/1", token)["data"]
    assert d["reg_no"] == "TJ202612160001", d.get("reg_no")
    orders = d.get("orders") or []
    assert orders, "reg1 应有分检指引单"
    groups = {}
    for o in orders:
        groups[o.get("dept_name") or "其他"] = groups.get(o.get("dept_name") or "其他", 0) + 1
    print(f"[OK] reg1 {d['person']['name']} 指引 {len(orders)} 项，分组：{groups}")

    print("VERIFY GUIDE API PASSED")


if __name__ == "__main__":
    main()
