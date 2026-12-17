-- ============================================================
-- 03_create_hccheck_user.sql
-- 以 system 身份执行：创建体检系统专用业务用户 HCCHECK
-- 本机开发库，密码 Hccheck2026（与下方 IDENTIFIED BY 保持一致）；业务表全部归 HCCHECK 所有。
-- ============================================================
-- 幂等：首次 CREATE；若用户已存在则忽略 ORA-01920，随后 ALTER 重置密码/表空间并授权
WHENEVER SQLERROR CONTINUE
CREATE USER HCCHECK IDENTIFIED BY "Hccheck2026"
  DEFAULT TABLESPACE USERS
  TEMPORARY TABLESPACE TEMP;
WHENEVER SQLERROR EXIT SQL.SQLCODE
ALTER USER HCCHECK IDENTIFIED BY "Hccheck2026"
  DEFAULT TABLESPACE USERS
  TEMPORARY TABLESPACE TEMP;
GRANT CONNECT, RESOURCE, UNLIMITED TABLESPACE TO HCCHECK;

EXIT;
