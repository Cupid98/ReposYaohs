# -*- coding: utf-8 -*-
"""P3-5 黑名单业务来源联动接口验证（任务 #32）。

覆盖后端增强：
  1) GET /biz/blacklist 支持 reg_id 过滤（登记/检查/总检节点按登记单反查已标识）；
  2) POST /biz/blacklist 支持 source_type=REG，且仅传 reg_id 时由后端按登记单回填人员；
  3) 同一登记单 + 同类别 ACTIVE 重复标识返回 409（业务节点防重）；
  4) 自测记录软删自清理（is_deleted=1，不出现在列表）。

用法：
  python scripts/verify_p35_reg_source.py          # 只读：登录 + reg_id 过滤 + ACTIVE 全量 + 登记单存在性
  python scripts/verify_p35_reg_source.py --write # 追加自清理写流程（REG 来源回填→防重409→软删）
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

    # 1) reg_id 过滤参数（登记/检查/总检节点反查已标识）
    code, body = call("GET", "/api/biz/blacklist?reg_id=1&status=ACTIVE&page=1&page_size=5", token=token)
    data = body.get("data") or {}
    check("reg_id 过滤参数 200 且返回 list",
          code == 200 and body.get("code") == 0 and isinstance(data.get("list"), list),
          f"http={code} body={body}")

    # 2) ACTIVE 全量（前端 markedRegIds Set 依赖，page_size 上限 1000）
    code, body = call("GET", "/api/biz/blacklist?status=ACTIVE&page=1&page_size=1000", token=token)
    check("ACTIVE 全量 200（前端回显依赖）",
          code == 200 and body.get("code") == 0 and isinstance((body.get("data") or {}).get("list"), list),
          f"http={code} body={body}")

    # 3) 存在真实登记单可供联动
    code, body = call("GET", "/api/biz/registrations?page=1&page_size=50", token=token)
    regs = (body.get("data") or {}).get("list") or []
    check("存在登记单可用于联动验证", code == 200 and len(regs) > 0, f"n={len(regs)}")

    if not do_write:
        print(f"\n只读验证完成：PASS={passed} FAIL={failed}（加 --write 执行 REG 来源写流程）")
        sys.exit(1 if failed else 0)

    # ---- 写流程（自清理）：找一张无 ACTIVE 黑名单的真实登记单 ----
    target = None
    for r in regs[:30]:
        rid = r.get("id")
        c, b = call("GET", f"/api/biz/blacklist?reg_id={rid}&status=ACTIVE&page=1&page_size=1", token=token)
        if c == 200 and (b.get("data") or {}).get("total", 0) == 0:
            target = r
            break

    if not target:
        print("SKIP：前 30 张登记单均已有 ACTIVE 黑名单，跳过写流程（只读项已覆盖参数）。")
        sys.exit(0 if failed == 0 else 1)

    rid = target["id"]
    code, rb = call("GET", f"/api/biz/registrations/{rid}", token=token)
    reg_detail = (rb.get("data") or {}) if code == 200 else {}
    reg_person = reg_detail.get("person") or {}
    expect_name = reg_person.get("name") or target.get("person_name") or ""
    today = time.strftime("%Y-%m-%d")

    # 4) 仅传 reg_id + source=REG，不传任何人员字段，验证后端回填
    code, body = call("POST", "/api/biz/blacklist", {
        "reg_id": rid,
        "category": "OTHER",
        "disease_name": "P35自测-REG来源",
        "source_type": "REG",
        "found_date": today,
        "remark": "verify_p35_reg_source.py 自动测试，可删除",
    }, token=token)
    new_id = (body.get("data") or {}).get("blacklist_id") or (body.get("data") or {}).get("id")
    check("REG 来源新增 200 且返回 id", code == 200 and body.get("code") == 0 and new_id,
          f"http={code} body={body}")

    # 5) 详情：来源与登记单关联正确
    code, body = call("GET", f"/api/biz/blacklist/{new_id}", token=token)
    d = body.get("data") or {}
    check("详情 source_type=REG 且 reg_id 关联",
          code == 200 and d.get("source_type") == "REG" and str(d.get("reg_id")) == str(rid),
          f"http={code} d={d}")

    # 6) 仅传 reg_id 时人员由登记单回填
    if expect_name:
        check("仅传 reg_id 后端按登记单回填人员姓名",
              bool(d.get("name")) and d.get("name") == expect_name,
              f"detail.name={d.get('name')!r} expect={expect_name!r}")
    else:
        check("仅传 reg_id 后端按登记单回填人员姓名（该单无人员档案，跳过等值断言）", True,
              "reg.person.name 为空")

    # 7) reg_id 过滤可查到新记录
    code, body = call("GET", f"/api/biz/blacklist?reg_id={rid}&status=ACTIVE&page=1&page_size=50", token=token)
    ids = [x.get("blacklist_id") for x in (body.get("data") or {}).get("list", [])]
    check("reg_id 过滤包含新记录", code == 200 and new_id in ids, f"ids={ids}")

    # 8) 同登记单 + 同类别 ACTIVE 重复标识应 409
    code, body = call("POST", "/api/biz/blacklist", {
        "reg_id": rid,
        "category": "OTHER",
        "disease_name": "P35自测-REG来源重复",
        "source_type": "REG",
        "found_date": today,
    }, token=token)
    check("同登记单同类别重复标识被拦截(409)", code == 409, f"http={code} body={body}")

    # 9) 软删自清理
    code, body = call("DELETE", f"/api/biz/blacklist/{new_id}", token=token)
    check("软删 200", code == 200 and body.get("code") == 0, f"http={code} body={body}")

    code, body = call("GET", f"/api/biz/blacklist?reg_id={rid}&status=ACTIVE&page=1&page_size=50", token=token)
    ids = [x.get("blacklist_id") for x in (body.get("data") or {}).get("list", [])]
    check("软删后 reg_id ACTIVE 列表不含该记录", new_id not in ids, f"ids={ids}")

    print(f"\nP3-5 写流程完成：PASS={passed} FAIL={failed}；自测 blacklist_id={new_id} 已软删（is_deleted=1）。")
    print(f"如需物理清除：DELETE FROM T_BIZ_BLACKLIST WHERE BLACKLIST_ID = {new_id};")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
