# -*- coding: utf-8 -*-
"""脚本统一凭据加载（公开仓库不硬编码口令）。

优先级：环境变量 > 项目 backend/.env（该文件已被 .gitignore 忽略，不入库）。

- Oracle 连接：ORACLE_USER / ORACLE_PASSWORD / ORACLE_DSN
- 应用管理员登录：ADMIN_PASSWORD（或 backend/.env 的 ADMIN_DEFAULT_PASSWORD）

本地运行时从 backend/.env 读取，无需手动设置环境变量；
客户部署或 CI 中可通过环境变量注入。
"""
from __future__ import annotations

import os
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
BACKEND_ENV = PROJECT_ROOT / "backend" / ".env"


def _parse_env_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            data[key] = val
    return data


_FILE_ENV = _parse_env_file(BACKEND_ENV)


def _resolve(key: str, *aliases: str, default: str | None = None) -> str | None:
    for name in (key, *aliases):
        val = os.environ.get(name)
        if val:
            return val
        val = _FILE_ENV.get(name)
        if val:
            return val
    return default


def oracle_config() -> dict[str, str]:
    """返回 oracledb.connect(**cfg) 所需的 user/password/dsn。"""
    user = _resolve("ORACLE_USER", default="HCCHECK") or "HCCHECK"
    dsn = _resolve("ORACLE_DSN", default="127.0.0.1:1521/ORCL19") or "127.0.0.1:1521/ORCL19"
    password = _resolve("ORACLE_PASSWORD")
    if not password:
        raise SystemExit(
            "[env] 未找到 Oracle 口令：请设置环境变量 ORACLE_PASSWORD，"
            "或在 backend/.env 配置 ORACLE_PASSWORD（该文件不入库）。"
        )
    return {"user": user, "password": password, "dsn": dsn}


def admin_username() -> str:
    return _resolve("ADMIN_USERNAME", default="admin") or "admin"


def admin_password() -> str:
    """返回应用管理员登录密码（ADMIN_PASSWORD 或 backend/.env 的 ADMIN_DEFAULT_PASSWORD）。"""
    pwd = _resolve("ADMIN_PASSWORD", "ADMIN_DEFAULT_PASSWORD")
    if not pwd:
        raise SystemExit(
            "[env] 未找到管理员密码：请设置环境变量 ADMIN_PASSWORD，"
            "或在 backend/.env 配置 ADMIN_DEFAULT_PASSWORD（该文件不入库）。"
        )
    return pwd
