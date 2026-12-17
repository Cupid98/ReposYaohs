-- ============================================================================
-- 回滚 14_exam_summary.sql（方案 A 科室小结持久化，任务 #42）
-- ----------------------------------------------------------------------------
-- 警告：本脚本会删除 T_BIZ_EXAM_SUMMARY 全部科室小结数据，并删除
--   T_BIZ_EXAM_RESULT.CONCLUSION_TEXT 列（项目级检查所见）。
--   执行前请先备份（expdp 或导出相关表）。
-- 幂等：对象不存在时自动跳过；可重复执行。
-- 用法（HCCHECK，脚本文件方式）：
--   $env:NLS_LANG="AMERICAN_AMERICA.AL32UTF8"
--   & "F:\WINDOWS.X64_193000_db_home\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19" '@F:\DouBao\health-check-system\scripts\rollback_exam_summary.sql'
-- ============================================================================
SET DEFINE OFF;

DECLARE
  v_cnt NUMBER;
BEGIN
  -- 1) 删除科室小结表（含约束、索引）
  SELECT COUNT(*) INTO v_cnt FROM user_tables WHERE table_name = 'T_BIZ_EXAM_SUMMARY';
  IF v_cnt > 0 THEN
    EXECUTE IMMEDIATE 'DROP TABLE T_BIZ_EXAM_SUMMARY CASCADE CONSTRAINTS';
  END IF;

  -- 2) 删除结果表新增的检查所见列
  SELECT COUNT(*) INTO v_cnt FROM user_tab_columns
   WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'CONCLUSION_TEXT';
  IF v_cnt > 0 THEN
    EXECUTE IMMEDIATE 'ALTER TABLE T_BIZ_EXAM_RESULT DROP COLUMN CONCLUSION_TEXT';
  END IF;
END;
/

PROMPT === ROLLBACK DONE（以下两项应均无记录）===
SELECT table_name FROM user_tables WHERE table_name = 'T_BIZ_EXAM_SUMMARY';
SELECT column_name FROM user_tab_columns
 WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'CONCLUSION_TEXT';
