"""应用配置：从 backend/.env 读取，缺失项使用默认值。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 目录（本文件位于 backend/app/core/config.py，向上两级）
BASE_DIR = Path(__file__).resolve().parents[2]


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

    # 认证与 Token（本机开发默认值；生产请在 .env 覆盖 jwt_secret）
    jwt_secret: str = "tjk-dev-secret-change-me-2026"
    jwt_expire_minutes: int = 720
    admin_default_password: str = "Admin@123"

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
    return Settings()


settings = get_settings()
