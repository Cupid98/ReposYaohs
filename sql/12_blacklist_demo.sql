-- ============================================================================
-- 12. P3-4 职业禁忌黑名单 演示数据（任务 #30，需用户授权后执行）
-- ----------------------------------------------------------------------------
-- 说明：5 条手工登记演示记录，覆盖五类禁忌与 ACTIVE / RELEASED 两种状态；
--   不关联人员/登记/报告外键（PERSON_ID/REG_ID/REPORT_ID 均为空），避免依赖
--   具体演示主数据。姓名、身份证号、手机号、单位均为虚构数据，仅用于界面展示；生产环境请勿执行本演示脚本。
-- 幂等：按 姓名 + 病种 + 未删除 判重，可重复执行。
-- 回滚（需确认）：
--   DELETE FROM T_BIZ_BLACKLIST WHERE REMARK LIKE '【演示】%';
--   COMMIT;
-- ============================================================================
SET DEFINE OFF;

-- 1) 消化道传染病 · 禁忌中（体检发现）
INSERT INTO T_BIZ_BLACKLIST
  (NAME, GENDER, ID_CARD_NO, CATEGORY, DISEASE_NAME, SOURCE_TYPE, STATUS,
   FOUND_DATE, RELEASE_DATE, RELEASE_REASON, REMARK, CREATED_BY, CREATED_AT, UPDATED_AT)
SELECT '李桂兰', '女', '610102198503124528', 'INTESTINAL', '细菌性痢疾', 'EXAM', 'ACTIVE',
       TO_DATE('2026-12-10', 'YYYY-MM-DD'), NULL, NULL,
       '【演示】体检发现消化道传染病，建议调离直接接触食品岗位并复查。', 'system', SYSDATE, SYSDATE
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM T_BIZ_BLACKLIST WHERE NAME = '李桂兰' AND DISEASE_NAME = '细菌性痢疾' AND IS_DELETED = 0);

-- 2) 病毒性肝炎 · 禁忌中（总检报告）
INSERT INTO T_BIZ_BLACKLIST
  (NAME, GENDER, ID_CARD_NO, CATEGORY, DISEASE_NAME, SOURCE_TYPE, STATUS,
   FOUND_DATE, RELEASE_DATE, RELEASE_REASON, REMARK, CREATED_BY, CREATED_AT, UPDATED_AT)
SELECT '王建国', '男', '610103199007251234', 'HEPATITIS', '甲型病毒性肝炎', 'REPORT', 'ACTIVE',
       TO_DATE('2026-12-11', 'YYYY-MM-DD'), NULL, NULL,
       '【演示】总检报告提示甲肝 IgM 阳性，需专科诊治后凭复查结果评估。', 'system', SYSDATE, SYSDATE
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM T_BIZ_BLACKLIST WHERE NAME = '王建国' AND DISEASE_NAME = '甲型病毒性肝炎' AND IS_DELETED = 0);

-- 3) 活动性肺结核 · 禁忌中（体检发现）
INSERT INTO T_BIZ_BLACKLIST
  (NAME, GENDER, ID_CARD_NO, CATEGORY, DISEASE_NAME, SOURCE_TYPE, STATUS,
   FOUND_DATE, RELEASE_DATE, RELEASE_REASON, REMARK, CREATED_BY, CREATED_AT, UPDATED_AT)
SELECT '赵秀芳', '女', '610104197811086621', 'TUBERCULOSIS', '活动性肺结核', 'EXAM', 'ACTIVE',
       TO_DATE('2026-12-12', 'YYYY-MM-DD'), NULL, NULL,
       '【演示】胸片提示活动性肺结核，需定点医院规范治疗。', 'system', SYSDATE, SYSDATE
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM T_BIZ_BLACKLIST WHERE NAME = '赵秀芳' AND DISEASE_NAME = '活动性肺结核' AND IS_DELETED = 0);

-- 4) 化脓性或渗出性皮肤病 · 已解除（手工登记 → 复查合格解除）
INSERT INTO T_BIZ_BLACKLIST
  (NAME, GENDER, ID_CARD_NO, CATEGORY, DISEASE_NAME, SOURCE_TYPE, STATUS,
   FOUND_DATE, RELEASE_DATE, RELEASE_REASON, REMARK, CREATED_BY, CREATED_AT, UPDATED_AT)
SELECT '孙志强', '男', '610105199201307715', 'SKIN', '化脓性皮肤病', 'MANUAL', 'RELEASED',
       TO_DATE('2026-11-20', 'YYYY-MM-DD'), TO_DATE('2026-12-05', 'YYYY-MM-DD'),
       '【演示】经治疗复查皮损愈合，凭复岗证明解除禁忌。',
       '【演示】既往化脓性皮肤病，已解除。', 'system', SYSDATE, SYSDATE
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM T_BIZ_BLACKLIST WHERE NAME = '孙志强' AND DISEASE_NAME = '化脓性皮肤病' AND IS_DELETED = 0);

-- 5) 其他职业禁忌 · 禁忌中（手工登记）
INSERT INTO T_BIZ_BLACKLIST
  (NAME, GENDER, ID_CARD_NO, CATEGORY, DISEASE_NAME, SOURCE_TYPE, STATUS,
   FOUND_DATE, RELEASE_DATE, RELEASE_REASON, REMARK, CREATED_BY, CREATED_AT, UPDATED_AT)
SELECT '周敏', '女', '610106199506183342', 'OTHER', '严重接触性过敏性皮炎', 'MANUAL', 'ACTIVE',
       TO_DATE('2026-12-14', 'YYYY-MM-DD'), NULL, NULL,
       '【演示】接触性过敏，建议调整至不接触致敏原的岗位。', 'system', SYSDATE, SYSDATE
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM T_BIZ_BLACKLIST WHERE NAME = '周敏' AND DISEASE_NAME = '严重接触性过敏性皮炎' AND IS_DELETED = 0);

COMMIT;

PROMPT === 演示数据分布（按类别/状态）===
SELECT CATEGORY, STATUS, COUNT(*) AS CNT
  FROM T_BIZ_BLACKLIST
 WHERE IS_DELETED = 0
 GROUP BY CATEGORY, STATUS
 ORDER BY CATEGORY, STATUS;
