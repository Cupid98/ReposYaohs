# -*- coding: utf-8 -*-
"""科室小结 POST 落库 SQL 演练（事务内执行，最后 ROLLBACK，不提交、不留数据）。

覆盖 save_exam_summary 的关键 SQL：
  INSERT（含 CLOB 正文、IDENTITY 主键）-> 同事务 SELECT 回查 id ->
  UPDATE 第二次保存 -> 读回 CLOB -> 软删后 UPDATE 复活（is_deleted=0）。
仅用于开发自测；不经过 HTTP，不影响正在浏览器测试的单据。

用法：python scripts/verify_exam_summary_write_rollback.py
"""
import oracledb

from _env import oracle_config

_DB = oracle_config()
DSN = _DB["dsn"]
USER = _DB["user"]
PWD = _DB["password"]
RID = 1   # 历史已发证单据（reg_id=1），避免与用户正在测的 reg#61 冲突
DID = 1


def main():
    conn = oracledb.connect(user=USER, password=PWD, dsn=DSN)
    cur = conn.cursor()
    try:
        # 1) INSERT（CLOB 以 str 绑定，thin 模式自动处理）
        cur.execute(
            """INSERT INTO t_biz_exam_summary
                   (reg_id, dept_id, summary, doctor_id, batch_no, created_by, created_at,
                    updated_by, updated_at, is_deleted)
               VALUES (:rid, :did, :sum, :doc, :bn, :op, SYSDATE, :op, SYSDATE, 0)""",
            {"rid": RID, "did": DID, "sum": "【自测回滚-不会提交】科室小结 CLOB 写入演练",
             "doc": 7, "bn": "SELFTEST-ROLLBACK", "op": "selftest"},
        )
        cur.execute(
            "SELECT id FROM t_biz_exam_summary WHERE reg_id=:r AND dept_id=:d",
            {"r": RID, "d": DID},
        )
        sid = cur.fetchone()[0]
        print(f"[1] INSERT ok, id={sid}")

        # 2) UPDATE（模拟同一 reg+dept 第二次保存，走更新分支）
        cur.execute(
            """UPDATE t_biz_exam_summary
                  SET summary=:s, doctor_id=:doc, batch_no=:bn, is_deleted=0,
                      updated_by=:op, updated_at=SYSDATE
                WHERE id=:id""",
            {"s": "【自测回滚】第二次更新正文", "doc": 7, "bn": "SELFTEST-ROLLBACK-2",
             "op": "selftest", "id": sid},
        )
        print(f"[2] UPDATE rowcount={cur.rowcount}")

        # 3) 读回 CLOB
        cur.execute("SELECT summary, is_deleted FROM t_biz_exam_summary WHERE id=:id", {"id": sid})
        summary, is_deleted = cur.fetchone()
        if hasattr(summary, "read"):  # thin 模式 CLOB 返回 LOB 对象，需 read()
            summary = summary.read()
        print(f"[3] READBACK summary={summary!r} is_deleted={is_deleted}")
        assert "第二次更新" in summary and is_deleted == 0

        # 4) 软删后再保存：应能找到旧行并复活（唯一约束 reg+dept 仅一行）
        cur.execute("UPDATE t_biz_exam_summary SET is_deleted=1 WHERE id=:id", {"id": sid})
        cur.execute(
            "SELECT id, is_deleted FROM t_biz_exam_summary WHERE reg_id=:r AND dept_id=:d",
            {"r": RID, "d": DID},
        )
        ex_id, ex_del = cur.fetchone()
        print(f"[4a] soft-deleted existing id={ex_id} is_deleted={ex_del}")
        cur.execute(
            "UPDATE t_biz_exam_summary SET summary=:s, is_deleted=0, updated_at=SYSDATE WHERE id=:id",
            {"s": "【自测回滚】复活后的正文", "id": ex_id},
        )
        print(f"[4b] revive UPDATE rowcount={cur.rowcount}")
        assert cur.rowcount == 1

        print("SQL_WRITE_DRILL_PASS (will ROLLBACK)")
    finally:
        conn.rollback()
        cur.close()
        conn.close()
        print("ROLLED_BACK_NO_RESIDUE")


if __name__ == "__main__":
    main()
