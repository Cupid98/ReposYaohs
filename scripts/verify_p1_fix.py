# -*- coding: utf-8 -*-
"""P1 修复复验：分页上限放宽(le=1000) + rows_to_dicts 处理 CLOB。
运行：python scripts/verify_p1_fix.py
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 禁用系统代理


def req(method, path, token=None, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", "Bearer " + token)
    try:
        with opener.open(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}
    except Exception as e:
        return None, {"_err": str(e)}


st, login = req("POST", "/api/auth/login",
                body={"username": "admin", "password": admin_password()})
if st != 200 or login.get("code") != 0:
    print("LOGIN FAIL", st, login)
    raise SystemExit(1)
token = login["data"]["token"]
print("LOGIN OK tokenLen =", len(token))

checks = [
    ("regions?size500", "/api/base/regions?page=1&page_size=500"),
    ("jobs?size500", "/api/base/jobs?page=1&page_size=500"),
    ("exam-items?size500", "/api/base/exam-items?page=1&page_size=500"),
    ("exam-orders?size300", "/api/biz/exam-orders?page=1&page_size=300&dept_id=1&status=PENDING"),
    ("reg-detail/1(CLOB)", "/api/biz/registrations/1"),
    ("reports?size500", "/api/biz/reports?page=1&page_size=500"),
    ("charges?size500", "/api/biz/charges?page=1&page_size=500"),
]


def find_key(o, key):
    if isinstance(o, dict):
        if key in o:
            return o[key]
        for v in o.values():
            found = find_key(v, key)
            if found is not None:
                return found
    elif isinstance(o, list):
        for v in o:
            found = find_key(v, key)
            if found is not None:
                return found
    return None


all_ok = True
for name, path in checks:
    st, data = req("GET", path, token=token)
    code = data.get("code")
    d = data.get("data")
    if isinstance(d, dict) and "list" in d:
        cnt = len(d["list"])
    elif isinstance(d, list):
        cnt = len(d)
    else:
        cnt = "obj"
    ok = (st == 200 and code == 0)
    all_ok &= ok
    print(("OK   " if ok else "FAIL ") + f"{name:22s} http={st} code={code} count={cnt}")
    if name.startswith("reg-detail") and ok:
        co = find_key(d, "chief_opinion")
        print("      chief_opinion type =", type(co).__name__,
              " preview =", (str(co)[:40] if co else None))

print("ALL PASS" if all_ok else "HAS FAILURE")
