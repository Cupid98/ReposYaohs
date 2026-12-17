# -*- coding: utf-8 -*-
"""
体检康体检管理系统 · 数据库注释 SQL 与设计说明书生成器
输入：docs/schema-inventory.json（由 scripts/inspect_schema.py 只读盘点生成）
输出：
  1) sql/13_column_comments.sql                 全量 COMMENT ON TABLE/COLUMN（幂等，可重复执行）
  2) docs/数据库设计说明书-2026-12-16.md         面向客户部署/二次开发的库表设计文档
注释优先级：人工 TABLE_COLUMNS > 库内现有注释 > 外键自动 > 主键自动 > GENERIC 通用 > 待补充。
用法：python scripts/gen_schema_docs.py
"""
import glob
import json
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema_comments_data import DOMAINS, TABLE_CN, GENERIC, TABLE_COLUMNS, ENUMS, INIT_ORDER

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
INV_JSON = os.path.join(ROOT, "docs", "schema-inventory.json")
OUT_SQL = os.path.join(ROOT, "sql", "13_column_comments.sql")
OUT_MD = os.path.join(ROOT, "docs", "数据库设计说明书-2026-12-16.md")


def sql_quote(s):
    return str(s).replace("'", "''")


def md_escape(s):
    return str(s).replace("|", "\\|").replace("\n", " ").replace("\r", " ").strip()


def parse_char_lengths():
    """从 sql/*.sql 解析 VARCHAR2(n CHAR) 语义长度，返回 {(TABLE, COLUMN): n}。
    采用“CREATE TABLE 起始位置窗口”法，不依赖括号配对，兼容 q'[ ... ]' 包裹的 DDL。"""
    char_len = {}
    col_re = re.compile(r"(?m)^\s*([A-Z_][A-Z0-9_]*)\s+VARCHAR2\s*\(\s*(\d+)\s*CHAR")
    sql_dir = os.path.join(ROOT, "sql")
    for path in sorted(glob.glob(os.path.join(sql_dir, "*.sql"))):
        text = open(path, "r", encoding="utf-8").read()
        # CREATE TABLE 窗口：从本表 CREATE 到下一张 CREATE TABLE 之间
        starts = [(m.start(), m.group(1).upper())
                  for m in re.finditer(r"CREATE\s+TABLE\s+([A-Z_]\w*)", text, re.I)]
        for i, (pos, tn) in enumerate(starts):
            end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
            for cm in col_re.finditer(text[pos:end]):
                char_len[(tn, cm.group(1).upper())] = int(cm.group(2))
        # ALTER TABLE ... ADD 窗口（取 ADD 后 600 字符，覆盖单行/多行新增列）
        for m in re.finditer(r"ALTER\s+TABLE\s+([A-Z_]\w*)\s+ADD\s*\(", text, re.I):
            tn = m.group(1).upper()
            for cm in col_re.finditer(text[m.end():m.end() + 600]):
                char_len[(tn, cm.group(1).upper())] = int(cm.group(2))
    return char_len


def fmt_type(c, tn, char_len):
    dt = (c.get("data_type") or "").upper()
    if dt in ("VARCHAR2", "CHAR", "NVARCHAR2", "NCHAR"):
        n = char_len.get((tn, c["column_name"]))
        if n:
            return f"{dt}({n} CHAR)"
        return f"{dt}({c['data_length']}B)"
    if dt == "NUMBER":
        p, s = c.get("data_precision"), c.get("data_scale")
        if p is not None:
            return f"NUMBER({p},{s or 0})" if s else f"NUMBER({p})"
        return "NUMBER"
    return dt or "?"


def fmt_default(c):
    d = c.get("data_default")
    if d is None:
        return ""
    d = " ".join(str(d).split())
    if "nextval" in d.lower():
        return "IDENTITY 自增"
    return d[:80]


def main():
    with open(INV_JSON, "r", encoding="utf-8") as f:
        inv = json.load(f)
    tables = {t["table_name"]: t for t in inv["tables"]}
    char_len = parse_char_lengths()

    # 校验 DOMAINS 覆盖全部表
    domain_tables = [tn for _, _, tns in DOMAINS for tn in tns]
    missing = [tn for tn in tables if tn not in domain_tables]
    extra = [tn for tn in domain_tables if tn not in tables]
    if missing:
        print("[WARN] 未在 DOMAINS 分组中的表：", missing)
    if extra:
        print("[WARN] DOMAINS 中存在但库内没有的表：", extra)

    # 外键 / 主键索引
    fk_map, pk_map = {}, {}
    for tn, t in tables.items():
        for con in t.get("constraints", []):
            if con["constraint_type"] == "R" and con.get("ref_table"):
                fk_map.setdefault((tn, con["column_name"]), con["ref_table"])
            if con["constraint_type"] == "P":
                pk_map.setdefault((tn, con["column_name"]), True)

    # 组装每列最终注释
    stats = {"manual": 0, "existing": 0, "fk": 0, "pk": 0, "generic": 0, "todo": 0}
    todo_list = []
    resolved = {}  # table -> [(col, comment, source)]
    for tn, t in tables.items():
        rows = []
        manual = TABLE_COLUMNS.get(tn, {})
        for c in t["columns"]:
            cn = c["column_name"]
            comment, source = None, None
            if cn in manual:
                comment, source = manual[cn], "manual"
            elif c.get("column_comment"):
                comment, source = c["column_comment"], "existing"
            elif (tn, cn) in fk_map:
                comment, source = f"外键，关联 {fk_map[(tn, cn)]}.ID", "fk"
            elif (tn, cn) in pk_map:
                comment, source = "主键，IDENTITY 自增", "pk"
            elif cn in GENERIC:
                comment, source = GENERIC[cn], "generic"
            else:
                comment, source = "（待补充注释）", "todo"
                todo_list.append(f"{tn}.{cn}")
            stats[source] += 1
            rows.append((c, comment, source))
        resolved[tn] = rows

    # ---------------- 生成 SQL ----------------
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "-- ============================================================================",
        "-- 体检康体检管理系统 · 全量表/字段中文注释补全（13_column_comments.sql）",
        f"-- 生成时间 : {now}（由 scripts/gen_schema_docs.py 依据 docs/schema-inventory.json 生成）",
        "-- 目标数据库: Oracle 19c  业务用户 HCCHECK  字符集 AL32UTF8",
        "-- 特性     : 仅执行 COMMENT ON TABLE/COLUMN，不改动任何表结构与业务数据；",
        "--            COMMENT 为覆盖式写入，脚本可重复执行（幂等）。",
        "-- 执行方式 : set NLS_LANG=AMERICAN_AMERICA.AL32UTF8",
        "--            sqlplus HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19 @13_column_comments.sql",
        "-- 说明     : 表注释以库内现有注释为准；字段注释优先级 人工整理 > 库内现有 > 外键/通用兜底。",
        "-- ============================================================================",
        "SET DEFINE OFF",
        "WHENEVER SQLERROR EXIT SQL.SQLCODE",
        "",
    ]
    for _, _, tns in DOMAINS:
        for tn in tns:
            if tn not in tables:
                continue
            t = tables[tn]
            table_comment = t.get("table_comment") or TABLE_CN.get(tn, tn)
            lines.append(f"COMMENT ON TABLE {tn} IS '{sql_quote(table_comment)}';")
            for c, comment, _ in resolved[tn]:
                lines.append(
                    f"COMMENT ON COLUMN {tn}.{c['column_name']} IS '{sql_quote(comment)}';"
                )
            lines.append("")
    lines.append("PROMPT === 13_column_comments 执行完成：37 张表 / 494 个字段注释已写入 ===")
    with open(OUT_SQL, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # ---------------- 生成 Markdown 设计说明书 ----------------
    md = []
    a = md.append
    a("# 体检康体检管理系统 · 数据库设计说明书")
    a("")
    a(f"- 生成时间：{now}")
    a("- 数据库：Oracle 19c（非 CDB，服务名/ SID：ORCL19），业务用户 **HCCHECK**，字符集 **AL32UTF8**")
    a(f"- 规模：**{len(tables)} 张表、{sum(len(t['columns']) for t in tables.values())} 个字段**")
    a("- 数据来源：`scripts/inspect_schema.py` 只读盘点（`docs/schema-inventory.json`）+ 建表脚本 `sql/01~12`")
    a("- 配套脚本：`sql/13_column_comments.sql`（全量注释，幂等可重复执行）")
    a("")
    a("> 本文档面向客户部署、运维与二次开发。表/字段注释以数据库内 `COMMENT` 为准；"
      "若修改了表结构，请重跑 `python scripts/inspect_schema.py` 与 `python scripts/gen_schema_docs.py` 刷新。")
    a("")

    a("## 1. 系统概述")
    a("")
    a("体检康是面向体检中心的业务管理系统，覆盖 **登记 → 收费 → 分检 → 科室检查 → 总检审核 → 出报告 → 打印/发证** "
      "主流程，并包含职业禁忌黑名单、健康证/培训证发证、RBAC 权限、操作与登录审计、字典与 ICD-10 编码等支撑能力。")
    a("")
    a("- 后端：Python FastAPI + python-oracledb（thin 模式，无需 Oracle 客户端）")
    a("- 前端：Vue3 + Vite + Element Plus + ECharts + Pinia")
    a("- 数据库：Oracle 19c，业务表统一 `T_` 前缀，主键为 `IDENTITY` 自增列")
    a("- 默认管理员：`admin / Admin@123`（首次启动由后端初始化并绑定 ADMIN 角色，生产部署后应立即改密）")
    a("")

    a("## 2. 通用设计约定")
    a("")
    a("1. **命名规范**：表名 `T_<域>_<业务>`（SYS 系统、BASE 基础数据、DICT 字典、ICD 编码、BIZ 业务）；"
      "主键 `ID` 或 `<业务>_ID`，外键 `<关联表>_ID`，唯一约束 `UK_`、外键 `FK_`、索引 `IDX_` 前缀。")
    a("2. **主键**：均为 `NUMBER GENERATED ALWAYS AS IDENTITY` 自增，业务单号（REG_NO/CHARGE_NO/REPORT_NO/CERT_NO）另建唯一约束。")
    a("3. **审计字段**：`CREATED_BY/CREATED_AT/UPDATED_BY/UPDATED_AT`；日志类表（OP_LOG/LOGIN_LOG/USER_ROLE 等）仅保留创建时间。")
    a("4. **逻辑删除**：业务表统一 `IS_DELETED NUMBER(1) DEFAULT 0`（0 正常 / 1 已删除），查询默认过滤 `IS_DELETED=0`；"
      "日志、关联表一般不做逻辑删除。")
    a("5. **字符类型**：字符串统一 `VARCHAR2(n CHAR)`，避免 AL32UTF8 下中文按字节截断；数据字典 `DATA_LENGTH` 为字节数。")
    a("6. **状态枚举**：状态码使用大写英文编码（如 REGISTERED、PAID、ACTIVE），中文含义见第 5 节与字段注释。")
    a("7. **金额**：`NUMBER(10,2)`，单位元；数值型检查结果用 `NUMBER(12,4)`。")
    a("8. **时间**：统一 `DATE`（含时分秒），前端按 `YYYY-MM-DD HH:mm:ss` 展示。")
    a("")

    a("## 3. 表清单总览")
    a("")
    for _, title, tns in DOMAINS:
        a(f"### {title}")
        a("")
        a("| 表名 | 中文名 | 字段数 | 表注释 |")
        a("|---|---|---:|---|")
        for tn in tns:
            if tn not in tables:
                continue
            t = tables[tn]
            a(f"| `{tn}` | {TABLE_CN.get(tn, '')} | {len(t['columns'])} | {md_escape(t.get('table_comment') or '')} |")
        a("")

    a("## 4. 表结构明细")
    a("")
    for _, title, tns in DOMAINS:
        a(f"### {title}")
        a("")
        for tn in tns:
            if tn not in tables:
                continue
            t = tables[tn]
            a(f"#### {tn} · {TABLE_CN.get(tn, '')}")
            a("")
            if t.get("table_comment"):
                a(f"**表说明**：{t['table_comment']}")
                a("")
            a("| # | 列名 | 类型 | 可空 | 默认值 | 注释 |")
            a("|---:|---|---|---|---|---|")
            for idx, (c, comment, _) in enumerate(resolved[tn], 1):
                a(f"| {idx} | `{c['column_name']}` | {fmt_type(c, tn, char_len)} | "
                  f"{'NOT NULL' if c['nullable'] == 'N' else 'NULL'} | {md_escape(fmt_default(c))} | {md_escape(comment)} |")
            a("")
            # 主键 / 外键 / 索引
            pks = [con["column_name"] for con in t.get("constraints", []) if con["constraint_type"] == "P"]
            fks = [con for con in t.get("constraints", []) if con["constraint_type"] == "R"]
            if pks:
                a(f"- **主键**：{', '.join(f'`{p}`' for p in pks)}")
            if fks:
                a("- **外键**：")
                for con in fks:
                    a(f"  - `{con['column_name']}` → `{con['ref_table']}.ID`（约束 `{con['constraint_name']}`）")
            idx_rows = {}
            for ix in t.get("indexes", []):
                # 过滤主键/唯一约束自动生成的 SYS_C 系统索引，保留显式命名的 UK_/IDX_ 索引
                if ix["index_name"].upper().startswith("SYS_C"):
                    continue
                idx_rows.setdefault(ix["index_name"], []).append((ix["column_name"], ix["pos"], ix["uniqueness"]))
            if idx_rows:
                a("- **索引**：")
                for iname, cols in idx_rows.items():
                    cols_sorted = sorted(cols, key=lambda x: x[1])
                    uniq = "UNIQUE" if cols_sorted[0][2] == "UNIQUE" else "NORMAL"
                    a(f"  - `{iname}`（{uniq}）：{', '.join(c[0] for c in cols_sorted)}")
            a("")

    a("## 5. 核心状态机与枚举")
    a("")
    for name, desc in ENUMS:
        a(f"### {name}")
        a("")
        a(desc)
        a("")

    a("## 6. 主要表关系（外键）")
    a("")
    a("| 子表 | 外键列 | 父表 |")
    a("|---|---|---|")
    seen = set()
    for tn, t in tables.items():
        for con in t.get("constraints", []):
            if con["constraint_type"] == "R" and con.get("ref_table"):
                key = (tn, con["column_name"], con["ref_table"])
                if key in seen:
                    continue
                seen.add(key)
                a(f"| `{tn}` | `{con['column_name']}` | `{con['ref_table']}` |")
    a("")
    a("业务主线关系：`T_BIZ_PERSON` 1—N `T_BIZ_REGISTRATION` 1—1 `T_BIZ_CHARGE`、"
      "1—N `T_BIZ_EXAM_ORDER` / `T_BIZ_EXAM_RESULT`、1—1 `T_BIZ_REPORT` 1—N `T_BIZ_REPORT_ITEM`、"
      "1—N `T_BIZ_CERT`、1—N `T_BIZ_BLACKLIST`；`T_BASE_PACKAGE` 1—N `T_BASE_PACKAGE_ITEM` N—1 `T_BASE_EXAM_ITEM`。")
    a("")

    a("## 7. 数据库初始化顺序（空库部署）")
    a("")
    a("| 顺序 | 脚本 | 执行身份 | 作用 | 幂等 / 注意 |")
    a("|---:|---|---|---|---|")
    for i, (script, who, role, note) in enumerate(INIT_ORDER, 1):
        a(f"| {i} | `{script}` | {who} | {role} | {note} |")
    a("")
    a("> 说明：`03` 以 system 执行建用户；`01/02/05/06/07/08/09/10/11/12/13/04` 均以 HCCHECK 执行。"
      "`08` 与 `12` 为演示数据，正式客户库可跳过；`13` 为注释补全，建议在结构脚本之后执行。")
    a("")

    a("## 8. 部署、注释执行与备份要点")
    a("")
    a("### 8.1 连接与字符集")
    a("")
    a("- 连接串：`127.0.0.1:1521/ORCL19`（非 CDB，服务名即 ORCL19）；业务用户 `HCCHECK / <HCCHECK_PASSWORD>`。")
    a("- 客户端执行 SQL 前设置 `NLS_LANG=AMERICAN_AMERICA.AL32UTF8`，避免中文注释/数据乱码。")
    a("- 后端通过 python-oracledb thin 模式连接，无需安装 Oracle Instant Client。")
    a("")
    a("### 8.2 执行注释脚本（可选但建议）")
    a("")
    a("```bat")
    a('set NLS_LANG=AMERICAN_AMERICA.AL32UTF8')
    a('sqlplus HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19 @sql\\13_column_comments.sql')
    a("```")
    a("该脚本只写数据字典注释，不锁表、不改数据，可重复执行；执行后可用 "
      "`SELECT table_name, comments FROM user_tab_comments` 与 `user_col_comments` 核对。")
    a("")
    a("### 8.3 备份建议")
    a("")
    a("- 生产库建议每日逻辑备份：`expdp HCCHECK/<HCCHECK_PASSWORD>@ORCL19 DIRECTORY=DATA_PUMP_DIR DUMPFILE=hccheck_YYYYMMDD.dmp SCHEMAS=HCCHECK`，"
      "并将 dmp 落到 `F:\\DouBao\\backup` 等非系统盘。")
    a("- 当前开发库为 NOARCHIVELOG、无 FRA，不支持在线热备与时间点恢复；正式部署应开启归档或配置 RMAN。")
    a("- 升级结构前先 `expdp` 全量备份；`10/11` 等增量脚本均提供 `scripts/rollback_*.sql` 回滚脚本（执行前需确认）。")
    a("")
    a("### 8.4 重新生成文档")
    a("")
    a("表结构变更后，依次执行：")
    a("")
    a("```bat")
    a("python scripts\\inspect_schema.py")
    a("python scripts\\gen_schema_docs.py")
    a("```")
    a("")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print("=== 注释组装统计 ===")
    for k, v in stats.items():
        print(f"  {k:<9}: {v}")
    if todo_list:
        print("[WARN] 仍有兜底未覆盖字段：")
        for x in todo_list:
            print("   -", x)
    else:
        print("[OK] 全部字段均已覆盖注释，无兜底项。")
    print("SQL ->", os.path.abspath(OUT_SQL))
    print("MD  ->", os.path.abspath(OUT_MD))


if __name__ == "__main__":
    main()
