"""游标结果转换工具：Oracle 列名转小写、DATE 转 ISO 字符串、LOB 转 Python 原生值。"""
from typing import Any


def rows_to_dicts(cur, rows) -> list[dict[str, Any]]:
    cols = [d[0].lower() for d in cur.description]
    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(zip(cols, row))
        for key, value in list(item.items()):
            if value is None:
                continue
            if hasattr(value, "isoformat"):
                # Oracle DATE / TIMESTAMP
                item[key] = value.isoformat()
            elif hasattr(value, "read"):
                # Oracle LOB（CLOB/BLOB）在 thin 模式下为 ThinLobImpl，
                # FastAPI 无法直接序列化，需读出为 str / bytes。
                try:
                    item[key] = value.read()
                except Exception:
                    item[key] = str(value)
        result.append(item)
    return result


def scalar_var(var):
    """从 RETURNING 绑定变量取标量值。

    python-oracledb thin 模式下 RETURNING INTO 的 Var.getvalue() 可能返回列表
    （如 [4]），统一归一化为首个标量，避免把 list 当作绑定参数传给后续 SQL
    而触发 ORA-01484（数组仅可与 PL/SQL 语句关联）。
    """
    value = var.getvalue()
    if isinstance(value, (list, tuple)):
        return value[0] if value else None
    return value
