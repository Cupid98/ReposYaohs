"""
Oracle 只读连接检查脚本（不执行任何 DDL/DML，仅查询数据字典）。

连接参数从环境变量读取：
  ORACLE_USER      用户名，默认 system
  ORACLE_PASSWORD  密码（必填，不硬编码进脚本）
  ORACLE_DSN       默认 127.0.0.1:1521/ORCL19

PowerShell 用法（口令通过环境变量注入，勿写入脚本）：
  $env:ORACLE_USER='system'; $env:ORACLE_PASSWORD='<SYSTEM_PASSWORD>'
  python F:/DouBao/health-check-system/scripts/check_connection.py
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

import oracledb  # noqa: E402


def main() -> int:
    user = os.environ.get("ORACLE_USER", "system")
    pwd = os.environ.get("ORACLE_PASSWORD", "")
    dsn = os.environ.get("ORACLE_DSN", "127.0.0.1:1521/ORCL19")

    if not pwd:
        print("缺少 ORACLE_PASSWORD 环境变量")
        return 1

    try:
        conn = oracledb.connect(user=user, password=pwd, dsn=dsn)
    except Exception as exc:  # 连接失败不重试，避免错误密码反复尝试锁定账号
        print(f"CONNECT_FAILED: {type(exc).__name__}: {str(exc)[:300]}")
        return 2

    cur = conn.cursor()

    def q(sql: str):
        try:
            cur.execute(sql)
            return cur.fetchall()
        except Exception as exc:  # 个别字典视图权限不足时返回错误而不是中断
            return [("ERR", str(exc)[:200])]

    print("CONNECT_OK")
    print("VERSION       :", q("SELECT banner FROM v$version WHERE ROWNUM=1"))
    print("INSTANCE      :", q("SELECT instance_name, status, host_name FROM v$instance"))
    print("DATABASE      :", q("SELECT name, open_mode, log_mode FROM v$database"))
    print("CHARACTERSET  :", q("SELECT value FROM nls_database_parameters WHERE parameter='NLS_CHARACTERSET'"))
    print("NCHAR_CHARSET :", q("SELECT value FROM nls_database_parameters WHERE parameter='NLS_NCHAR_CHARACTERSET'"))
    print("CURRENT_USER  :", q("SELECT USER FROM DUAL"))
    print("TABLE_COUNT   :", q("SELECT COUNT(*) FROM user_tables"))
    rows = q("SELECT table_name FROM user_tables ORDER BY table_name")
    print("TABLES        :", [r[0] for r in rows][:80])
    print("SERVICES      :", q("SELECT name FROM v$active_services WHERE name NOT LIKE 'SYS%'"))

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
