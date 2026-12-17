# -*- coding: utf-8 -*-
"""只读查看行业/工种/区域/证类/单位性质/培训内容基础数据的列与行，用于补全演示单编码。"""
import sys
import oracledb

sys.stdout.reconfigure(encoding="utf-8")
conn = oracledb.connect(user="HCCHECK", password="Hccheck2026", dsn="127.0.0.1:1521/ORCL19")
cur = conn.cursor()

for t in ["T_BASE_INDUSTRY", "T_BASE_JOB", "T_BASE_REGION", "T_BASE_CERT_TYPE",
          "T_BASE_UNIT_NATURE", "T_BASE_TRAINING"]:
    print("\n==== %s ====" % t)
    try:
        cur.execute("SELECT * FROM %s" % t)
        cols = [d[0].lower() for d in cur.description]
        print("cols:", cols)
        for row in cur.fetchall():
            vals = []
            for v in row:
                if hasattr(v, "read"):
                    try:
                        v = v.read()
                    except Exception:
                        v = str(v)
                if hasattr(v, "isoformat"):
                    v = v.isoformat()
                vals.append(v)
            print(dict(zip(cols, vals)))
    except Exception as e:
        print("ERROR:", getattr(e, "args", e))

cur.close()
conn.close()
print("\nDONE")
