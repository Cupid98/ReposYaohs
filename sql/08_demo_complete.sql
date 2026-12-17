-- ============================================================================
-- 体检康 · 张三演示单(reg_id=1 / charge_id=1 / person_id=1)完整数据补全
-- 目标库 : Oracle 19c  ORCL19  业务用户 HCCHECK
-- 范围   : 仅补演示数据，不删除任何业务数据；脚本幂等，可重复执行
-- 执行   : sqlplus HCCHECK/<HCCHECK_PASSWORD>@127.0.0.1:1521/ORCL19 @08_demo_complete.sql
-- 说明   : 体检项目表暂无标准单价，收费明细按套餐打包价 120 元在 8 个项目间均摊
--          （每项 15.00，合计 120.00，与收费单实收一致）；正式使用应维护项目单价。
-- 数据声明: 本脚本所有人员姓名、身份证号、手机号、单位均为虚构演示数据，仅用于功能验证；生产环境请勿执行本演示脚本。
-- ============================================================================
SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE

-- 1) 收费明细：先逻辑删除 charge_id=1 的旧明细，再按套餐 8 个项目插入（幂等）
UPDATE t_biz_charge_item
   SET is_deleted = 1, updated_at = SYSDATE
 WHERE charge_id = 1 AND is_deleted = 0;

INSERT INTO t_biz_charge_item
  (charge_id, reg_id, exam_item_id, item_name, qty, price, amount, dept_id, created_by, created_at)
SELECT 1, 1, ei.id, ei.item_name, 1, 15.00, 15.00, ei.dept_id, 'admin', SYSDATE
  FROM t_base_package_item pi
  JOIN t_base_exam_item ei ON ei.id = pi.exam_item_id
 WHERE pi.package_id = 1
   AND pi.is_deleted = 0
   AND ei.is_deleted = 0;

-- 2) 登记单补行业 / 工种（H 住宿和餐饮业 / J001 餐饮服务人员，贴合健康证场景）
UPDATE t_biz_registration
   SET industry_code = 'H', job_code = 'J001',
       updated_by = 'admin', updated_at = SYSDATE
 WHERE id = 1;

-- 3) 收费单补演示发票号
UPDATE t_biz_charge
   SET invoice_no = 'FP202612160001',
       updated_by = 'admin', updated_at = SYSDATE
 WHERE id = 1;

-- 4) 人员档案补地址（与区域 610102 新城区一致）
UPDATE t_biz_person
   SET address = '陕西省西安市新城区演示路1号',
       updated_by = 'admin', updated_at = SYSDATE
 WHERE id = 1;

-- 5) 数值型检查结果补数值 / 单位 / 参考范围（均在正常区间，is_abnormal=0）
-- 血常规（id=5）
UPDATE t_biz_exam_result
   SET result_value = '6.2', result_num = 6.2, unit = '10^9/L',
       reference_range = '4.0-10.0', updated_by = 'admin', updated_at = SYSDATE
 WHERE id = 5 AND reg_id = 1;

-- 肝功能 ALT（id=6）
UPDATE t_biz_exam_result
   SET result_value = '22', result_num = 22, unit = 'U/L',
       reference_range = '0-40', updated_by = 'admin', updated_at = SYSDATE
 WHERE id = 6 AND reg_id = 1;

COMMIT;

-- 校验（期望：charge_item 有效 8 行、金额合计 120.00）
SELECT 'charge_item_rows' AS check_item, COUNT(*) AS val
  FROM t_biz_charge_item WHERE charge_id = 1 AND is_deleted = 0
UNION ALL
SELECT 'charge_item_sum', SUM(amount)
  FROM t_biz_charge_item WHERE charge_id = 1 AND is_deleted = 0
UNION ALL
SELECT 'reg_industry_job', COUNT(*)
  FROM t_biz_registration WHERE id = 1 AND industry_code = 'H' AND job_code = 'J001'
UNION ALL
SELECT 'charge_invoice', COUNT(*)
  FROM t_biz_charge WHERE id = 1 AND invoice_no = 'FP202612160001'
UNION ALL
SELECT 'person_address', COUNT(*)
  FROM t_biz_person WHERE id = 1 AND address IS NOT NULL
UNION ALL
SELECT 'result_numeric', COUNT(*)
  FROM t_biz_exam_result WHERE reg_id = 1 AND id IN (5, 6) AND result_num IS NOT NULL;
