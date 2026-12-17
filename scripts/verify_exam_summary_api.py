# -*- coding: utf-8 -*-
"""方案 A 科室小结持久化 · 只读接口自测（不写任何业务数据）。

验证点：
  1) GET /api/biz/exam-orders 行内含 conclusion_text（项目级检查所见回填）；
  2) GET /api/biz/exam-summaries?reg_id= 列表；
  3) GET /api/biz/exam-summaries?reg_id=&dept_id= 单条（无则 data=null）；
  4) GET /api/biz/reports/{id} 详情带 exam_summaries。

用法：python scripts/verify_exam_summary_api.py
"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000/api"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with opener.open(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def login_with_retry(retries=6):
    last = None
    for i in range(retries):
        try:
            st, r = call("POST", "/auth/login", body={"username": "admin", "password": admin_password()})
            if st == 200 and r.get("code") == 0:
                return r["data"]["token"]
            last = r
        except Exception as e:  # reload 窗口连接被拒
            last = str(e)
        time.sleep(1)
    raise RuntimeError(f"登录失败（后端可能仍在 reload）：{last}")


def main():
    token = login_with_retry()
    print("[login] ok, token len =", len(token))

    # 1) exam-orders 回填 conclusion_text
    st, r = call("GET", "/biz/exam-orders?dept_id=1&page=1&page_size=3", token)
    assert st == 200 and r["code"] == 0, r
    lst = r["data"]["list"]
    assert lst and all("conclusion_text" in x for x in lst), "exam-orders 缺少 conclusion_text 字段"
    print(f"[exam-orders] code=0 total={r['data']['total']} "
          f"首行 conclusion_text={lst[0].get('conclusion_text')!r}")

    # 2) exam-summaries 列表（reg_id=61，只读；该单可能尚无小结）
    st, r = call("GET", "/biz/exam-summaries?reg_id=61", token)
    assert st == 200 and r["code"] == 0, r
    assert isinstance(r["data"]["list"], list)
    print(f"[exam-summaries list reg=61] code=0 count={len(r['data']['list'])}")

    # 3) exam-summaries 单条（dept_id=1，无则 null）
    st, r = call("GET", "/biz/exam-summaries?reg_id=61&dept_id=1", token)
    assert st == 200 and r["code"] == 0, r
    print(f"[exam-summaries one reg=61 dept=1] code=0 data={r['data']!r}")

    # 4) report/42 详情带 exam_summaries
    st, r = call("GET", "/biz/reports/42", token)
    assert st == 200 and r["code"] == 0, r
    assert "exam_summaries" in r["data"], "report 详情缺少 exam_summaries"
    print(f"[report/42] code=0 exam_results={len(r['data'].get('exam_results') or [])} "
          f"exam_summaries={len(r['data'].get('exam_summaries') or [])}")

    print("ALL_READONLY_CHECKS_PASS")


if __name__ == "__main__":
    main()
