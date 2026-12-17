-- ============================================================
-- 03_create_hccheck_user.sql
-- 以 system 身份执行：创建体检系统专用业务用户 HCCHECK
-- 用法（sqlplus 以 system 登录后执行，脚本会提示输入 HCCHECK 口令，输入不回显）：
--   sqlplus system/<SYSTEM口令>@127.0.0.1:1521/ORCL19
--   SQL> @03_create_hccheck_user.sql
-- 自动化部署可在调用前用 DEFINE 预置口令，例如：
--   sqlplus system/<SYSTEM口令>@127.0.0.1:1521/ORCL19 @03_create_hccheck_user.sql
-- 注意：生产环境请使用强口令，并同步写入 backend/.env 的 ORACLE_PASSWORD；业务表全部归 HCCHECK 所有。
-- ============================================================
WHENEVER SQLERROR CONTINUE
ACCEPT hc_pwd CHAR PROMPT '请输入 HCCHECK 用户口令（输入不回显）: ' HIDE
CREATE USER HCCHECK IDENTIFIED BY "&hc_pwd"
  DEFAULT TABLESPACE USERS
  TEMPORARY TABLESPACE TEMP;
WHENEVER SQLERROR EXIT SQL.SQLCODE
ALTER USER HCCHECK IDENTIFIED BY "&hc_pwd"
  DEFAULT TABLESPACE USERS
  TEMPORARY TABLESPACE TEMP;
GRANT CONNECT, RESOURCE, UNLIMITED TABLESPACE TO HCCHECK;

EXIT;
