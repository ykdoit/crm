"""应用配置，支持通过环境变量覆盖。"""
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_name: str = "CRM 客户关系管理系统"
    api_prefix: str = "/api/v1"
    data_dir: Path = BASE_DIR / "data"
    database_url: str = ""
    jwt_secret: str = "crm-dev-secret-change-me-please-32bytes"
    access_token_expire_minutes: int = 720
    seed_admin_username: str = "admin"
    seed_admin_password: str = "Admin@123456"
    seed_admin_name: str = "系统管理员"
    seed_demo_data: bool = True
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5181",
        "http://127.0.0.1:5181",
    ]

    def model_post_init(self, __context) -> None:
        if not self.database_url:
            self.database_url = f"sqlite:///{self.data_dir / 'crm.db'}"
        self.data_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
