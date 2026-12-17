"""应用配置：从 backend/.env 读取，缺失项使用默认值。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 目录（本文件位于 backend/app/core/config.py，向上两级）
BASE_DIR = Path(__file__).resolve().parents[2]

# 仅用于本机开发（APP_ENV=dev）的兜底密钥；生产环境必须通过 JWT_SECRET 注入随机长字符串。
DEV_FALLBACK_JWT_SECRET = "dev-only-insecure-secret-do-not-use-in-prod-2026"
DEV_DEFAULT_ADMIN_PASSWORD = "Admin@123"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "体检康体检管理系统"
    app_env: str = "dev"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # 认证与 Token：生产环境（APP_ENV=prod）必须在 backend/.env 设置 JWT_SECRET。
    jwt_secret: str = ""
    jwt_expire_minutes: int = 720
    # 内置 admin 初始密码：仅在 admin 不存在时用于首次创建；生产请在 .env 设置并在首登后修改。
    admin_default_password: str = DEV_DEFAULT_ADMIN_PASSWORD

    oracle_user: str = "system"
    oracle_password: str = ""
    oracle_dsn: str = "127.0.0.1:1521/ORCL19"
    oracle_pool_min: int = 1
    oracle_pool_max: int = 5

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    env = (s.app_env or "dev").strip().lower()
    is_prod = env in ("prod", "production")

    if not s.jwt_secret:
        if is_prod:
            raise RuntimeError(
                "生产环境（APP_ENV=prod）必须在 backend/.env 设置 JWT_SECRET（随机长字符串），"
                "禁止使用公开兜底密钥。"
            )
        # 开发环境：使用仅本机生效的固定兜底密钥，保证重启后登录态稳定。
        s.jwt_secret = DEV_FALLBACK_JWT_SECRET

    if is_prod and s.admin_default_password == DEV_DEFAULT_ADMIN_PASSWORD:
        print("[security][WARN] 仍在使用内置管理员默认密码 Admin@123；"
              "请在 backend/.env 设置 ADMIN_DEFAULT_PASSWORD，并在首次登录后立即修改。")

    return s


settings = get_settings()
