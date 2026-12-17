# -*- coding: utf-8 -*-
"""P2 后端增强验证：意见范文 CRUD 资源、检查结果 result_status、指引单/结果 person_id。只读。"""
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

    r = get("/base/opinion-templates?page=1&page_size=200", token)
    assert r["code"] == 0, r
    ops = r["data"]["list"]
    print("opinion templates:", len(ops))
    for o in ops:
        print("  ", o["template_code"], o["template_name"], o["category"], "content_len=", len(o.get("content") or ""))
    assert len(ops) >= 6

    r = get("/biz/exam-results?reg_id=1&page_size=50", token)
    assert r["code"] == 0, r
    res = r["data"]["list"]
    print("exam-results reg1:", len(res), "all have result_status:", all("result_status" in x for x in res))
    for x in res[:3]:
        print("  ", x["item_name"], "->", x.get("result_status"))
    assert res and all("result_status" in x for x in res)

    r = get("/biz/exam-orders?dept_id=4&page_size=50", token)
    assert r["code"] == 0, r
    orders = r["data"]["list"]
    print("exam-orders dept4:", len(orders), "all have person_id:", all("person_id" in o for o in orders))

    if res:
        pid = res[0].get("person_id")
        r = get(f"/biz/exam-results?person_id={pid}&page_size=50", token)
        assert r["code"] == 0, r
        print("person_id filter", pid, "-> total", r["data"]["total"])

    print("P2 BACKEND OK")


if __name__ == "__main__":
    main()
