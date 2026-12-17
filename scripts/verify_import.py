# -*- coding: utf-8 -*-
"""P2-4 Excel 导入验证：模板下载 + dry_run 预检（不写库）。"""
from _env import admin_password  # 管理员口令从环境变量/backend/.env 读取，勿硬编码
import io
import json
import urllib.request
import uuid

import openpyxl

BASE = "http://127.0.0.1:8000/api"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token=None, data=None, headers=None, raw=False):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    if headers:
        h.update(headers)
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    resp = opener.open(req, timeout=60)
    b = resp.read()
    if raw:
        return resp, b
    return json.loads(b.decode("utf-8"))


def main():
    lg = call("POST", "/auth/login", data=json.dumps({"username": "admin", "password": admin_password()}).encode())
    token = lg["data"]["token"]

    # 1) 模板下载
    resp, content = call("GET", "/biz/import/registration-template", token=token, raw=True)
    assert resp.status == 200 and len(content) > 1000, "模板下载失败"
    wb = openpyxl.load_workbook(io.BytesIO(content))
    print("template sheets:", wb.sheetnames)
    ws = wb["体检登记导入"]
    headers = [c.value for c in ws[1]]
    print("headers:", headers)
    assert "姓名*" in headers and "套餐编码" in headers and "证类编码" in headers
    out = r"F:\DouBao\health-check-system\docs\体检登记导入模板.xlsx"
    with open(out, "wb") as f:
        f.write(content)
    print("template saved:", out, len(content), "bytes")

    before = call("GET", "/biz/registrations?page=1&page_size=1", token=token)["data"]["total"]
    print("registrations before:", before)

    # 2) 构造测试文件：2 合法 + 1 坏数据
    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.title = "体检登记导入"
    ws2.append(["姓名*", "性别", "出生日期", "身份证号", "联系电话", "民族", "文化程度", "住址",
                "体检类型", "套餐编码", "单位名称", "行业编码", "工种编码", "行政区域编码",
                "证类编码", "批次号", "备注"])
    ws2.append(["导入测试甲", "男", "1990-03-03", "610102199003031234", "13900001111", "汉", "大专", "西安",
               "从业人员健康检查", "PKG_PRACT", "测试单位", "C", "J001", "610102", "CERT_HEALTH",
               "IMP-VERIFY-001", "dryrun"])
    ws2.append(["", "女", "1990-03-03", "610102199003031235", "", "", "", "",
                "错误类型", "NO_SUCH_PKG", "", "", "", "", "", "", ""])
    ws2.append(["导入测试丙", "女", "1992-05-05", "610102199205051234", "", "", "", "",
                "GENERAL", "", "", "", "", "", "", "IMP-VERIFY-002", "dryrun2"])
    buf = io.BytesIO()
    wb2.save(buf)
    xlsx = buf.getvalue()

    boundary = "----verify" + uuid.uuid4().hex
    body = b""
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"test.xlsx\"\r\n"
             "Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n").encode()
    body += xlsx + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    r = call("POST", "/biz/import/registrations?dry_run=1", token=token, data=body,
             headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    print("dry_run code:", r["code"], r["message"])
    d = r["data"]
    print("total", d["total"], "valid", d["valid"], "failed", d["failed"])
    for x in d["results"]:
        print("  row", x["row"], x["name"], x["status"], x["message"])
    assert d["valid"] == 2 and d["failed"] == 1, d

    after = call("GET", "/biz/registrations?page=1&page_size=1", token=token)["data"]["total"]
    print("registrations after dry_run:", after)
    assert after == before, "dry_run 不应写库"
    print("IMPORT DRY-RUN OK")


if __name__ == "__main__":
    main()
