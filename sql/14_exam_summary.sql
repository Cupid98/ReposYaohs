-- ============================================================================
-- 14. 科室检查小结持久化 + 项目级检查所见（方案 A，任务 #42）
-- ----------------------------------------------------------------------------
-- 用途：
--   1) T_BIZ_EXAM_RESULT 增加 CONCLUSION_TEXT：科室医生录入的项目级
--      “检查所见/结论描述”自由文本，与既有 CONCLUSION_CODE（总检级枚举代码）并存。
--   2) 新建 T_BIZ_EXAM_SUMMARY：按“登记单 + 科室”唯一保存科室小结（CLOB），
--      供科室页编辑保存、总检审核时带出参考。
-- 特性：仅新增列 / 表 / 索引 / 注释，不修改既有业务数据；可重复执行（幂等）。
-- 执行（HCCHECK，必须用脚本文件，勿用管道喂多行）：
--   $env:NLS_LANG="AMERICAN_AMERICA.AL32UTF8"
--   & "F:\WINDOWS.X64_193000_db_home\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19" '@F:\DouBao\health-check-system\sql\14_exam_summary.sql'
-- 回滚（需确认后执行）：scripts/rollback_exam_summary.sql
-- 注意：本脚本执行后，需同步更新后端 biz_exam.py 与前端 Exam.vue（由助手完成）。
-- ============================================================================
SET DEFINE OFF;

-- 1) 结果表增加项目级检查所见列
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM user_tab_columns
   WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'CONCLUSION_TEXT';
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE 'ALTER TABLE T_BIZ_EXAM_RESULT ADD (CONCLUSION_TEXT VARCHAR2(1000 CHAR))';
  END IF;
  EXECUTE IMMEDIATE 'COMMENT ON COLUMN T_BIZ_EXAM_RESULT.CONCLUSION_TEXT IS ''检查所见/项目结论描述（科室医生自由文本，区别于 CONCLUSION_CODE 总检级枚举代码）''';
END;
/

-- 2) 科室小结表（登记单 + 科室 唯一）
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM user_tables WHERE table_name = 'T_BIZ_EXAM_SUMMARY';
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE q'[
CREATE TABLE T_BIZ_EXAM_SUMMARY (
    ID           NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    REG_ID       NUMBER NOT NULL,
    DEPT_ID      NUMBER NOT NULL,
    SUMMARY      CLOB,
    DOCTOR_ID    NUMBER,
    BATCH_NO     VARCHAR2(40 CHAR),
    CREATED_BY   VARCHAR2(50 CHAR),
    CREATED_AT   DATE DEFAULT SYSDATE,
    UPDATED_BY   VARCHAR2(50 CHAR),
    UPDATED_AT   DATE,
    IS_DELETED   NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_BIZ_EXAM_SUMMARY_REG_DEPT UNIQUE (REG_ID, DEPT_ID),
    CONSTRAINT FK_BIZ_EXAM_SUMMARY_REG    FOREIGN KEY (REG_ID)    REFERENCES T_BIZ_REGISTRATION (ID),
    CONSTRAINT FK_BIZ_EXAM_SUMMARY_DEPT    FOREIGN KEY (DEPT_ID)   REFERENCES T_SYS_DEPT (ID),
    CONSTRAINT FK_BIZ_EXAM_SUMMARY_DOCTOR FOREIGN KEY (DOCTOR_ID) REFERENCES T_SYS_USER (ID)
)]';
  END IF;
END;
/

-- 3) 索引（幂等）
DECLARE
  PROCEDURE add_idx(p_name VARCHAR2, p_ddl VARCHAR2) IS
    v_cnt NUMBER;
  BEGIN
    SELECT COUNT(*) INTO v_cnt FROM user_indexes WHERE index_name = p_name;
    IF v_cnt = 0 THEN
      EXECUTE IMMEDIATE p_ddl;
    END IF;
  END;
BEGIN
  add_idx('IDX_BIZ_EXAM_SUMMARY_REG',  'CREATE INDEX IDX_BIZ_EXAM_SUMMARY_REG ON T_BIZ_EXAM_SUMMARY (REG_ID)');
  add_idx('IDX_BIZ_EXAM_SUMMARY_DEPT', 'CREATE INDEX IDX_BIZ_EXAM_SUMMARY_DEPT ON T_BIZ_EXAM_SUMMARY (DEPT_ID)');
END;
/

-- 4) 注释（幂等覆盖）
COMMENT ON TABLE  T_BIZ_EXAM_SUMMARY IS '科室检查小结（按登记单+科室唯一；科室医生录入的本科室总体意见，供总检审核参考）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.ID IS '主键';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.REG_ID IS '登记单ID（T_BIZ_REGISTRATION.ID）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.DEPT_ID IS '科室ID（T_SYS_DEPT.ID）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.SUMMARY IS '科室小结正文（CLOB，科室医生自由文本）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.DOCTOR_ID IS '录入医生ID（T_SYS_USER.ID）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.BATCH_NO IS '录入批次号（可选，与科室检查结果批次呼应）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.CREATED_BY IS '创建人（登录账号）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.CREATED_AT IS '创建时间';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.UPDATED_BY IS '最后更新人（登录账号）';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.UPDATED_AT IS '最后更新时间';
COMMENT ON COLUMN T_BIZ_EXAM_SUMMARY.IS_DELETED IS '逻辑删除：0 正常 / 1 已删除（小结按登记单+科室唯一，更新时复活软删行）';

-- 5) 验证
PROMPT === VERIFY: T_BIZ_EXAM_RESULT.CONCLUSION_TEXT ===
SELECT column_name, data_type, data_length, char_used FROM user_tab_columns
 WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'CONCLUSION_TEXT';
PROMPT === VERIFY: T_BIZ_EXAM_SUMMARY ===
SELECT table_name FROM user_tables WHERE table_name = 'T_BIZ_EXAM_SUMMARY';
SELECT column_name, data_type, nullable FROM user_tab_columns
 WHERE table_name = 'T_BIZ_EXAM_SUMMARY' ORDER BY column_id;
PROMPT === VERIFY: indexes ===
SELECT index_name FROM user_indexes WHERE table_name = 'T_BIZ_EXAM_SUMMARY' ORDER BY index_name;
