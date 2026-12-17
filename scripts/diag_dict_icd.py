# -*- coding: utf-8 -*-
"""只读诊断：dict/items、icd/diseases 503 根因（对比后端 SQL 引用列与实际表结构）。不写库。"""
import oracledb

DSN = "127.0.0.1:1521/ORCL19"
conn = oracledb.connect(user="HCCHECK", password="Hccheck2026", dsn=DSN)
cur = conn.cursor()

for tbl in ["T_DICT_ITEM", "T_ICD_DISEASE", "T_DICT_TYPE", "T_ICD_CATEGORY"]:
    try:
        cur.execute(
            "SELECT column_name FROM user_tab_columns WHERE table_name=:t ORDER BY column_id",
            t=tbl,
        )
        cols = [r[0] for r in cur.fetchall()]
        print(f"[COLS] {tbl} ({len(cols)}): {cols}")
    except Exception as e:
        print(f"[COLS] {tbl} ERROR: {e}")

print("-" * 70)

dict_sql = """
SELECT i.id, i.type_code, i.item_code, i.pinyin_code, i.item_name,
       i.sort_no, i.is_default, i.is_disabled, i.remark, i.created_at
  FROM t_dict_item i
 WHERE i.is_deleted = 0 AND i.type_code = :tc
 ORDER BY i.sort_no, i.id
 OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
"""
try:
    cur.execute(dict_sql, tc="GENDER")
    rows = cur.fetchall()
    print(f"[DICT ITEMS] OK rows={len(rows)} sample={rows[:1]}")
except Exception as e:
    print(f"[DICT ITEMS] ERROR: {e}")

icd_sql = """
SELECT d.id, d.icd_code, d.icd_name, d.pinyin_code, d.query_code,
       d.category_code, d.parent_code, d.sort_no, d.is_enabled, d.created_at
  FROM t_icd_disease d
 WHERE d.is_deleted = 0
 ORDER BY d.category_code, d.sort_no, d.icd_code
 OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
"""
try:
    cur.execute(icd_sql)
    rows = cur.fetchall()
    print(f"[ICD DISEASES] OK rows={len(rows)} sample={rows[:1]}")
except Exception as e:
    print(f"[ICD DISEASES] ERROR: {e}")

conn.close()
