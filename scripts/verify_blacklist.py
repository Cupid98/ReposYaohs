# -*- coding: utf-8 -*-
"""P3-4 职业禁忌黑名单接口验证（任务 #30）。

用法：
  python scripts/verify_blacklist.py            # 只读：登录 + summary + 分页 + 鉴权
  python scripts/verify_blacklist.py --write   # 追加自清理写流程（新增→防重409→改→解除→重复解除400→软删）

说明：写流程产生的自测记录最终为软删（is_deleted=1），不出现在列表；
如需物理清除，可执行脚本末尾打印的 DELETE 语句（需另行确认）。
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
        with opener.open(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def login():
    code, body = call("POST", "/api/auth/login", {"username": USERNAME, "password": PASSWORD})
    check("登录 admin", code == 200 and body.get("code") == 0 and body.get("data", {}).get("token"),
          f"http={code} body={body}")
    return body.get("data", {}).get("token")


def main():
    do_write = "--write" in sys.argv
    token = login()
    if not token:
        print("无法登录，终止。")
        sys.exit(2)

    # 1) 鉴权：无 token 访问应 401
    code, _ = call("GET", "/api/biz/blacklist?page=1&page_size=5")
    check("未登录访问被拦截(401)", code == 401, f"http={code}")

    # 2) 分类统计
    code, body = call("GET", "/api/biz/blacklist/summary", token=token)
    data = body.get("data") or {}
    check("summary 200 且含统计字段",
          code == 200 and body.get("code") == 0 and "active_total" in data and "by_category" in data,
          f"http={code} body={body}")

    # 3) 分页列表
    code, body = call("GET", "/api/biz/blacklist?page=1&page_size=5", token=token)
    data = body.get("data") or {}
    check("list 200 且含 list/total",
          code == 200 and body.get("code") == 0 and isinstance(data.get("list"), list) and "total" in data,
          f"http={code} body={body}")

    # 4) 筛选参数不报错（类别/状态/关键字）
    code, body = call("GET", "/api/biz/blacklist?category=OTHER&status=ACTIVE&keyword=test", token=token)
    check("组合筛选 200", code == 200 and body.get("code") == 0, f"http={code} body={body}")

    if not do_write:
        print(f"\n只读验证完成：PASS={passed} FAIL={failed}（加 --write 执行写流程）")
        sys.exit(1 if failed else 0)

    # ---- 写流程（自清理）----
    idc = f"99999919900101{int(time.time()) % 10000:04d}"
    today = time.strftime("%Y-%m-%d")

    code, body = call("POST", "/api/biz/blacklist", {
        "name": "__黑名单自测__", "gender": "男", "id_card_no": idc,
        "category": "OTHER", "disease_name": "自测病种", "source_type": "MANUAL",
        "found_date": today, "remark": "verify_blacklist.py 自动测试，可删除",
    }, token=token)
    new_id = (body.get("data") or {}).get("blacklist_id")
    check("新增登记 200", code == 200 and body.get("code") == 0 and new_id, f"http={code} body={body}")

    # 防重：同身份证 + 同类别 ACTIVE 应 409
    code, body = call("POST", "/api/biz/blacklist", {
        "name": "__黑名单自测__", "id_card_no": idc, "category": "OTHER",
        "disease_name": "自测病种", "source_type": "MANUAL",
    }, token=token)
    check("重复登记被拦截(409)", code == 409, f"http={code} body={body}")

    # 详情
    code, body = call("GET", f"/api/biz/blacklist/{new_id}", token=token)
    check("详情 200 且身份证不脱敏",
          code == 200 and body.get("data", {}).get("id_card_no") == idc, f"http={code} body={body}")

    # 编辑
    code, body = call("PUT", f"/api/biz/blacklist/{new_id}", {
        "name": "__黑名单自测__", "gender": "男", "id_card_no": idc,
        "category": "OTHER", "disease_name": "自测病种-已修改", "source_type": "MANUAL",
        "found_date": today, "remark": "verify 改",
    }, token=token)
    check("编辑 200", code == 200 and body.get("code") == 0, f"http={code} body={body}")

    # 解除
    code, body = call("POST", f"/api/biz/blacklist/{new_id}/release",
                       {"release_reason": "自测解除"}, token=token)
    check("解除 200 且状态 RELEASED",
          code == 200 and body.get("data", {}).get("status") == "RELEASED", f"http={code} body={body}")

    # 重复解除应 400
    code, body = call("POST", f"/api/biz/blacklist/{new_id}/release",
                       {"release_reason": "再解除"}, token=token)
    check("重复解除被拦截(400)", code == 400, f"http={code} body={body}")

    # 已解除记录不可编辑
    code, body = call("PUT", f"/api/biz/blacklist/{new_id}", {
        "name": "__黑名单自测__", "category": "OTHER", "disease_name": "x",
    }, token=token)
    check("已解除记录不可编辑(400)", code == 400, f"http={code} body={body}")

    # 软删
    code, body = call("DELETE", f"/api/biz/blacklist/{new_id}", token=token)
    check("软删 200", code == 200 and body.get("code") == 0, f"http={code} body={body}")

    # 软删后列表查不到
    code, body = call("GET", f"/api/biz/blacklist?keyword={idc}", token=token)
    total = (body.get("data") or {}).get("total")
    check("软删后列表不可见", code == 200 and total == 0, f"http={code} total={total}")

    print(f"\n写流程完成：PASS={passed} FAIL={failed}")
    print(f"自测记录 blacklist_id={new_id} 已软删（is_deleted=1）。如需物理清除：")
    print(f"  DELETE FROM T_BIZ_BLACKLIST WHERE BLACKLIST_ID = {new_id};")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
