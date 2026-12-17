-- ============================================================================
-- 09_p2_enhance.sql
-- P2-2 / P2-4 / P2-3 写库增强（用户 2026-12-16 确认 ①②③ 全部执行）
--   ① T_BIZ_EXAM_RESULT 增加 RESULT_STATUS（正常/复查/弃检）
--   ② 新建 T_BIZ_MEDICAL_RECORD（既往病史/家族史/职业史/问诊）
--   ③ 新建 T_BASE_OPINION_TEMPLATE（主检意见范文）+ 6 条种子
-- 幂等：可重复执行；Oracle 19c 非 CDB，业务用户 HCCHECK。
-- 用法：sqlplus HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19 @09_p2_enhance.sql
-- ============================================================================
SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE

-- ----------------------------------------------------------------------------
-- ① 科室检查结果增加状态列：NORMAL 正常 / RECHECK 建议复查 / SKIP 弃检
-- ----------------------------------------------------------------------------
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM user_tab_columns
   WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'RESULT_STATUS';
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE 'ALTER TABLE T_BIZ_EXAM_RESULT ADD (RESULT_STATUS VARCHAR2(20 CHAR) DEFAULT ''NORMAL'' NOT NULL)';
  END IF;
  EXECUTE IMMEDIATE 'COMMENT ON COLUMN T_BIZ_EXAM_RESULT.RESULT_STATUS IS ''结果状态：NORMAL 正常 / RECHECK 建议复查 / SKIP 弃检''';
END;
/

-- ----------------------------------------------------------------------------
-- ② 体检问诊 / 既往病史 / 家族史 / 职业史记录
-- ----------------------------------------------------------------------------
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM user_tables WHERE table_name = 'T_BIZ_MEDICAL_RECORD';
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE q'[
      CREATE TABLE T_BIZ_MEDICAL_RECORD (
        ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        REG_ID        NUMBER NOT NULL,
        PERSON_ID     NUMBER,
        RECORD_TYPE   VARCHAR2(30 CHAR) DEFAULT 'HISTORY' NOT NULL,
        CONTENT       CLOB,
        DOCTOR_ID     NUMBER,
        CREATED_BY    VARCHAR2(50 CHAR),
        CREATED_AT    DATE DEFAULT SYSDATE,
        UPDATED_BY    VARCHAR2(50 CHAR),
        UPDATED_AT    DATE,
        IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
        CONSTRAINT FK_BIZ_MR_REG FOREIGN KEY (REG_ID) REFERENCES T_BIZ_REGISTRATION (ID)
      )
    ]';
    EXECUTE IMMEDIATE 'CREATE INDEX IDX_BIZ_MR_REG ON T_BIZ_MEDICAL_RECORD (REG_ID)';
  END IF;
  EXECUTE IMMEDIATE 'COMMENT ON TABLE T_BIZ_MEDICAL_RECORD IS ''体检问诊/既往病史/家族史/职业史记录''';
  EXECUTE IMMEDIATE 'COMMENT ON COLUMN T_BIZ_MEDICAL_RECORD.RECORD_TYPE IS ''HISTORY 既往病史 / FAMILY 家族史 / OCCUPATIONAL 职业史 / INQUIRY 问诊''';
END;
/

-- ----------------------------------------------------------------------------
-- ③ 主检医师常用意见范文模板
-- ----------------------------------------------------------------------------
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM user_tables WHERE table_name = 'T_BASE_OPINION_TEMPLATE';
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE q'[
      CREATE TABLE T_BASE_OPINION_TEMPLATE (
        ID             NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        TEMPLATE_CODE  VARCHAR2(50 CHAR) NOT NULL,
        TEMPLATE_NAME  VARCHAR2(100 CHAR) NOT NULL,
        CONTENT        CLOB NOT NULL,
        CATEGORY       VARCHAR2(30 CHAR) DEFAULT 'PASS',
        SORT_NO        NUMBER DEFAULT 0,
        STATUS         NUMBER(1) DEFAULT 1 NOT NULL,
        CREATED_BY     VARCHAR2(50 CHAR),
        CREATED_AT     DATE DEFAULT SYSDATE,
        UPDATED_BY     VARCHAR2(50 CHAR),
        UPDATED_AT     DATE,
        IS_DELETED     NUMBER(1) DEFAULT 0 NOT NULL,
        CONSTRAINT UK_BASE_OPINION_CODE UNIQUE (TEMPLATE_CODE)
      )
    ]';
  END IF;
  EXECUTE IMMEDIATE 'COMMENT ON TABLE T_BASE_OPINION_TEMPLATE IS ''主检医师常用意见范文模板''';
END;
/

-- 种子：6 条常用范文（按 TEMPLATE_CODE 幂等）
INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_PASS_NORMAL', '未见异常·合格', '本次体检各项检查指标未见明显异常，符合从业人员健康检查要求，综合评定为合格。', 'PASS', 1, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_PASS_NORMAL');

INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_LAB_NORMAL', '检验正常', '血常规、肝功能等实验室检查结果均在参考范围内，未见明显异常。', 'PASS', 2, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_LAB_NORMAL');

INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_CHEST_NORMAL', '胸片正常', '胸部 X 线检查未见明显活动性病变。', 'PASS', 3, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_CHEST_NORMAL');

INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_HEALTH_ADVICE', '健康建议', '建议保持规律作息与均衡饮食，适当运动，定期进行健康体检。', 'PASS', 4, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_HEALTH_ADVICE');

INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_RECHECK', '建议复查', '部分检查指标异常，建议复查后再行综合结论。', 'RECHECK', 5, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_RECHECK');

INSERT INTO T_BASE_OPINION_TEMPLATE (TEMPLATE_CODE, TEMPLATE_NAME, CONTENT, CATEGORY, SORT_NO, STATUS, CREATED_BY, CREATED_AT)
SELECT 'OP_OCCUP_TABOO', '职业禁忌·调离', '发现职业禁忌相关情况，建议调离接触直接入口食品的岗位，并按规定复查。', 'TRANSFER', 6, 1, 'system', SYSDATE FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM T_BASE_OPINION_TEMPLATE WHERE TEMPLATE_CODE = 'OP_OCCUP_TABOO');

COMMIT;

-- ----------------------------------------------------------------------------
-- 执行后校验
-- ----------------------------------------------------------------------------
PROMPT === VERIFY: RESULT_STATUS COLUMN ===
SELECT column_name, data_type, data_default FROM user_tab_columns
 WHERE table_name = 'T_BIZ_EXAM_RESULT' AND column_name = 'RESULT_STATUS';

PROMPT === VERIFY: NEW TABLES ===
SELECT table_name FROM user_tables
 WHERE table_name IN ('T_BIZ_MEDICAL_RECORD', 'T_BASE_OPINION_TEMPLATE') ORDER BY table_name;

PROMPT === VERIFY: OPINION TEMPLATES ===
SELECT template_code, template_name, category, sort_no FROM T_BASE_OPINION_TEMPLATE
 WHERE is_deleted = 0 ORDER BY sort_no;

EXIT;
