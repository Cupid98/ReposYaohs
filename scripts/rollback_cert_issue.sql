-- ============================================================================
-- 回滚 P3-3 正式发证联调数据（仅演示库 HCCHECK，需人工确认后执行）
-- ----------------------------------------------------------------------------
-- 作用：删除本次发证产生的 T_BIZ_CERT 台账记录，并把对应登记单状态由
--       CERTIFIED 回退为 REPORTED（发证前 reg1 即 REPORTED）。
-- 注意：
--   1) 执行前先跑第 1 段 SELECT 核对范围，确认无误再执行第 2/3 段；
--   2) 若 reg25/26 曾为批量演示而先“出具报告”（AUDITED→REPORTED），
--      本脚本只回退发证状态到 REPORTED，不回退“出具报告”动作（报告本身保留）；
--   3) 本脚本不删除 T_BIZ_CERT 表结构（sql/10 建表保留，便于再次联调）。
-- ============================================================================

-- 1) 核对将被删除的发证记录（只读）
SELECT cert_id, cert_no, reg_id, cert_type, issue_date, status, issued_by_name
  FROM t_biz_cert
 WHERE reg_id IN (1, 25, 26)
 ORDER BY cert_id;

-- 2) 删除发证台账（T_BIZ_CERT 无被其他表外键引用，可直接删除）
DELETE FROM t_biz_cert WHERE reg_id IN (1, 25, 26);

-- 3) 登记单状态回退：仅回退当前确为 CERTIFIED 的单
UPDATE t_biz_registration
   SET status = 'REPORTED', updated_at = SYSDATE
 WHERE id IN (1, 25, 26) AND status = 'CERTIFIED';

COMMIT;

-- 4) 回滚后核对（应无 reg_id IN (1,25,26) 的台账，且状态回到 REPORTED）
SELECT id, reg_no, status FROM t_biz_registration WHERE id IN (1, 25, 26) ORDER BY id;
