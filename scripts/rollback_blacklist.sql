-- ============================================================================
-- P3-4 职业禁忌五病黑名单 回滚脚本（任务 #30）
-- ----------------------------------------------------------------------------
-- 对应正向脚本：sql/11_blacklist.sql
-- 影响范围：sql/11 仅“新增” T_BIZ_BLACKLIST 表（含 5 个索引、3 个外键、注释），
--           未修改任何既有表结构或业务数据。
-- 回滚方式（二选一，均需在用户明确确认后由 sqlplus 执行）：
--
-- 【方式 A：仅清空数据、保留表结构】（适用于想保留表、清掉演示/自测记录）
--   DELETE FROM T_BIZ_BLACKLIST WHERE IS_DELETED = 1;
--   -- 如需仅清自测数据：
--   -- DELETE FROM T_BIZ_BLACKLIST WHERE NAME LIKE '__黑名单自测%' OR REMARK LIKE '%verify_blacklist%';
--   COMMIT;
--
-- 【方式 B：彻底删除表】（索引、外键、注释随表一并删除；不可逆）
--   DROP TABLE T_BIZ_BLACKLIST CASCADE CONSTRAINTS;
--
-- 执行范式（PowerShell，先设 NLS_LANG）：
--   $env:NLS_LANG="AMERICAN_AMERICA.AL32UTF8"
--   & "F:\WINDOWS.X64_193000_db_home\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19" '@F:\DouBao\health-check-system\scripts\rollback_blacklist.sql'
-- ============================================================================
SET DEFINE OFF;

-- 默认不自动执行 DROP，避免误删；确认后可取消下方注释。
-- DROP TABLE T_BIZ_BLACKLIST CASCADE CONSTRAINTS;

-- 若仅需清理软删/自测数据，可执行：
-- DELETE FROM T_BIZ_BLACKLIST WHERE IS_DELETED = 1;
-- COMMIT;

PROMPT 回滚脚本已加载：默认仅提示，未执行任何 DDL/DML。请按需要取消注释后执行。
