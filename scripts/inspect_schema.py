# -*- coding: utf-8 -*-
"""
只读盘点 HCCHECK 数据字典：表 / 字段 / 注释 / 约束 / 索引，导出 JSON 供生成设计文档与注释脚本。
纯 SELECT，不写库。用法：python scripts/inspect_schema.py
"""
import json
import os

import oracledb

from _env import oracle_config

_DB = oracle_config()
DSN = _DB["dsn"]
USER = _DB["user"]
PWD = _DB["password"]
OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "schema-inventory.json")


def q(cur, sql):
    cur.execute(sql)
    cols = [d[0].lower() for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _default(o):
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return str(o)


def main():
    conn = oracledb.connect(user=USER, password=PWD, dsn=DSN)
    cur = conn.cursor()

    tables = q(cur, """
        SELECT t.TABLE_NAME AS table_name,
               c.COMMENTS    AS table_comment,
               t.NUM_ROWS    AS num_rows,
               t.LAST_ANALYZED AS last_analyzed
        FROM USER_TABLES t
        LEFT JOIN USER_TAB_COMMENTS c ON c.TABLE_NAME = t.TABLE_NAME
        WHERE t.TABLE_NAME NOT LIKE 'BIN$%'
        ORDER BY t.TABLE_NAME
    """)

    columns = q(cur, """
        SELECT c.TABLE_NAME   AS table_name,
               c.COLUMN_ID     AS column_id,
               c.COLUMN_NAME   AS column_name,
               c.DATA_TYPE     AS data_type,
               c.DATA_LENGTH   AS data_length,
               c.DATA_PRECISION AS data_precision,
               c.DATA_SCALE    AS data_scale,
               c.NULLABLE      AS nullable,
               c.DATA_DEFAULT  AS data_default,
               cc.COMMENTS     AS column_comment
        FROM USER_TAB_COLUMNS c
        LEFT JOIN USER_COL_COMMENTS cc
               ON cc.TABLE_NAME = c.TABLE_NAME AND cc.COLUMN_NAME = c.COLUMN_NAME
        ORDER BY c.TABLE_NAME, c.COLUMN_ID
    """)

    constraints = q(cur, """
        SELECT c.TABLE_NAME        AS table_name,
               c.CONSTRAINT_NAME   AS constraint_name,
               c.CONSTRAINT_TYPE   AS constraint_type,
               c.STATUS            AS status,
               cc.COLUMN_NAME      AS column_name,
               cc.POSITION         AS position,
               r.TABLE_NAME        AS ref_table,
               r.CONSTRAINT_NAME   AS ref_constraint
        FROM USER_CONSTRAINTS c
        JOIN USER_CONS_COLUMNS cc ON cc.CONSTRAINT_NAME = c.CONSTRAINT_NAME
        LEFT JOIN USER_CONSTRAINTS r ON r.CONSTRAINT_NAME = c.R_CONSTRAINT_NAME
        ORDER BY c.TABLE_NAME, c.CONSTRAINT_NAME, cc.POSITION
    """)

    indexes = q(cur, """
        SELECT i.TABLE_NAME  AS table_name,
               i.INDEX_NAME   AS index_name,
               i.UNIQUENESS   AS uniqueness,
               ic.COLUMN_NAME AS column_name,
               ic.COLUMN_POSITION AS pos
        FROM USER_INDEXES i
        JOIN USER_IND_COLUMNS ic ON ic.INDEX_NAME = i.INDEX_NAME
        WHERE i.TABLE_NAME NOT LIKE 'BIN$%'
        ORDER BY i.TABLE_NAME, i.INDEX_NAME, ic.COLUMN_POSITION
    """)

    col_map, con_map, idx_map = {}, {}, {}
    for c in columns:
        col_map.setdefault(c["table_name"], []).append(c)
    for c in constraints:
        con_map.setdefault(c["table_name"], []).append(c)
    for i in indexes:
        idx_map.setdefault(i["table_name"], []).append(i)

    inv = []
    miss_t = miss_c = total_c = 0
    for t in tables:
        tn = t["table_name"]
        if not t["table_comment"]:
            miss_t += 1
        tcols = col_map.get(tn, [])
        for c in tcols:
            total_c += 1
            if not c["column_comment"]:
                miss_c += 1
        inv.append({
            **t,
            "columns": tcols,
            "constraints": con_map.get(tn, []),
            "indexes": idx_map.get(tn, []),
        })

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"schema": USER, "tables": inv}, f,
                  ensure_ascii=False, indent=2, default=_default)

    txt_out = os.path.join(os.path.dirname(OUT), "schema-columns.txt")
    with open(txt_out, "w", encoding="utf-8") as f:
        f.write("TABLE\tCOLUMN\tTYPE\tNULLABLE\tDEFAULT\tCOMMENT\n")
        for t in inv:
            for c in t["columns"]:
                if c["data_precision"]:
                    typ = f"{c['data_type']}({c['data_precision']},{c['data_scale'] or 0})"
                elif c["data_length"]:
                    typ = f"{c['data_type']}({c['data_length']})"
                else:
                    typ = c["data_type"]
                default = " ".join(str(c["data_default"] or "").split())
                f.write(f"{t['table_name']}\t{c['column_name']}\t{typ}\t"
                        f"{c['nullable']}\t{default}\t{c['column_comment'] or ''}\n")

    print(f"表数={len(tables)} 字段数={total_c} 缺表注释={miss_t} 缺字段注释={miss_c}")
    print("表清单：")
    for t in tables:
        flag = "有注释" if t["table_comment"] else "【缺表注释】"
        print(f"  {t['table_name']:<30} {flag}")
    print("JSON ->", os.path.abspath(OUT))
    conn.close()


if __name__ == "__main__":
    main()
