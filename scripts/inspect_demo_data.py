# -*- coding: utf-8 -*-
"""只读盘点 reg_id=1 演示单据各表数据与基础数据，用于设计完整补全方案。
不做任何写操作。运行：python scripts/inspect_demo_data.py
"""
import sys
import json
import oracledb

sys.stdout.reconfigure(encoding="utf-8")

conn = oracledb.connect(user="HCCHECK", password="Hccheck2026", dsn="127.0.0.1:1521/ORCL19")
cur = conn.cursor()


def q(sql, params=None):
    cur.execute(sql, params or {})
    cols = [d[0].lower() for d in cur.description]
    rows = []
    for row in cur.fetchall():
        d = {}
        for c, v in zip(cols, row):
            if hasattr(v, "read"):
                try:
                    v = v.read()
                except Exception:
                    v = str(v)
            if hasattr(v, "isoformat"):
                v = v.isoformat()
            d[c] = v
        rows.append(d)
    return rows


def show(title, sql, params=None):
    print("\n==== %s ====" % title)
    try:
        rows = q(sql, params)
        print("rows =", len(rows))
        for r in rows:
            print(json.dumps(r, ensure_ascii=False, default=str))
    except Exception as e:
        print("ERROR:", repr(e))


show("PERSON id=1", "SELECT * FROM t_biz_person WHERE id=:1", {"1": 1})
show("REG id=1", "SELECT * FROM t_biz_registration WHERE id=:1", {"1": 1})
show("CHARGE id=1", "SELECT * FROM t_biz_charge WHERE id=:1", {"1": 1})
show("CHARGE_ITEM charge=1", "SELECT * FROM t_biz_charge_item WHERE charge_id=:1 ORDER BY id", {"1": 1})
show("EXAM_ORDER reg=1", "SELECT id,dept_id,exam_item_id,item_name,status,sort_no FROM t_biz_exam_order WHERE reg_id=:1 ORDER BY sort_no,id", {"1": 1})
show("EXAM_RESULT reg=1", "SELECT id,order_id,dept_id,exam_item_id,item_name,result_value,result_num,unit,reference_range,is_abnormal,conclusion_code,doctor_id,exam_at FROM t_biz_exam_result WHERE reg_id=:1 ORDER BY id", {"1": 1})
show("REPORT id=1", "SELECT * FROM t_biz_report WHERE id=:1", {"1": 1})
show("REPORT_ITEM report=1", "SELECT * FROM t_biz_report_item WHERE report_id=:1 ORDER BY sort_no,id", {"1": 1})
show("INDUSTRY", "SELECT * FROM t_base_industry WHERE is_deleted=0 ORDER BY code")
show("JOB", "SELECT * FROM t_base_job WHERE is_deleted=0 ORDER BY code")
show("REGION", "SELECT * FROM t_base_region WHERE is_deleted=0 ORDER BY code")
show("CERT_TYPE", "SELECT * FROM t_base_cert_type WHERE is_deleted=0 ORDER BY code")
show("PACKAGE", "SELECT * FROM t_base_package WHERE is_deleted=0 ORDER BY id")
show("PACKAGE_ITEM pkg=1", "SELECT * FROM t_base_package_item WHERE package_id=1 ORDER BY sort_no,id")
show("EXAM_ITEM", "SELECT * FROM t_base_exam_item WHERE is_deleted=0 ORDER BY id")
show("DEPT", "SELECT * FROM t_sys_dept WHERE is_deleted=0 ORDER BY id")

cur.close()
conn.close()
print("\nDONE")
