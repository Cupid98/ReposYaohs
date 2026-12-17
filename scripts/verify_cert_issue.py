# -*- coding: utf-8 -*-
"""P3-3 正式发证联调验证（会对 reg_id=1 真实写库：发证 + 打印计数）。

前置：
  1) 已执行 sql/10_cert_issue.sql（建 T_BIZ_CERT）；
  2) 后端已重启加载新代码（http://127.0.0.1:8000）；
  3) 内置 admin/Admin@123。

用法：python scripts/verify_cert_issue.py
幂等：若 reg1 已发证，则跳过发证写操作，仅校验台账 / 打印 / 状态。
回滚：见 scripts/rollback_cert_issue.sql（需人工确认后执行）。
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000/api"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
REG_ID = 1


def call(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        resp = op.open(req, timeout=30)
        return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {"message": e.reason}
        return e.code, body


def main():
    st, lg = call("POST", "/auth/login", payload={"username": "admin", "password": admin_password()})
    assert st == 200 and lg["code"] == 0, lg
    token = lg["data"]["token"]

    # 0) 台账表是否就绪（未建表时给出明确提示）
    st, rec = call("GET", "/biz/cert-records?page=1&page_size=5", token)
    if st >= 500:
        raise SystemExit("T_BIZ_CERT 尚未就绪：请先执行 sql/10_cert_issue.sql 并重启后端。")
    assert st == 200 and rec["code"] == 0, rec
    print(f"[OK] 发证台账可访问，当前 total={rec['data']['total']}")

    # 1) 候选：reg1 合格且带发证状态字段
    st, cand = call("GET", "/biz/cert-candidates?page=1&page_size=50", token)
    assert st == 200 and cand["code"] == 0, cand
    row = next((x for x in cand["data"]["list"] if x["reg_id"] == REG_ID), None)
    assert row is not None, "候选中未找到 reg1（需 PASS/AUDITED 报告）"
    print(f"[OK] 候选 reg1：{row['person_name']} / 预览号 {row['cert_no_preview']} / "
          f"已发证={row.get('issued_cert_no')}")

    cert_no = row.get("issued_cert_no")
    if not cert_no:
        # 2) 单张发证
        st, issued = call("POST", "/biz/cert-issue", token, {"reg_id": REG_ID})
        assert st == 200 and issued["code"] == 0, issued
        d = issued["data"]
        cert_no = d["cert_no"]
        assert cert_no.startswith("JK") and len(cert_no) == 14, cert_no
        assert d["expire_date"] == "2027-12-16", d  # 2026-12-16 + 12 月
        print(f"[OK] 发证成功：{cert_no}，有效期至 {d['expire_date']}，操作人 {d['issued_by_name']}")

        # 3) 重复发证应被拦截（409/400）
        st2, dup = call("POST", "/biz/cert-issue", token, {"reg_id": REG_ID})
        assert st2 in (400, 409), (st2, dup)
        print(f"[OK] 重复发证被拦截：HTTP {st2} / {dup.get('message')}")
    else:
        print(f"[SKIP] reg1 已发证 {cert_no}，跳过发证写操作")

    # 4) 台账可按证号/姓名检索
    st, rec2 = call("GET", f"/biz/cert-records?keyword={urllib.parse.quote(cert_no)}", token)
    assert st == 200 and rec2["data"]["total"] >= 1, rec2
    cert_row = rec2["data"]["list"][0]
    assert cert_row["cert_no"] == cert_no, cert_row
    cert_id = cert_row["cert_id"]
    print(f"[OK] 台账检索到 {cert_no}（cert_id={cert_id}，打印次数={cert_row['print_count']}）")

    # 5) 打印计数 +1
    st, pr = call("POST", f"/biz/cert-records/{cert_id}/print", token)
    assert st == 200 and pr["code"] == 0, pr
    assert pr["data"]["print_count"] >= 1, pr
    print(f"[OK] 打印计数：{pr['data']['print_count']}")

    # 6) 登记单状态已流转 CERTIFIED
    st, reg = call("GET", f"/biz/registrations/{REG_ID}", token)
    assert st == 200 and reg["data"]["status"] == "CERTIFIED", reg["data"].get("status")
    print(f"[OK] 登记单 {REG_ID} 状态 = CERTIFIED")

    # 7) 批量端点对已发证单返回失败明细（不新增写）
    st, batch = call("POST", "/biz/cert-issue/batch", token, {"reg_ids": [REG_ID]})
    assert st == 200 and batch["code"] == 0, batch
    assert batch["data"]["success_count"] == 0 and batch["data"]["failed_count"] == 1, batch["data"]
    print(f"[OK] 批量发证幂等：成功 0 / 失败 1（{batch['data']['failed'][0]['reason']}）")

    print("VERIFY CERT ISSUE PASSED")


if __name__ == "__main__":
    import urllib.parse  # noqa: E402
    main()
