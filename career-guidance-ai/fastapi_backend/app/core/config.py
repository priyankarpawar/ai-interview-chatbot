from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "Smart Career Guidance & Skill Gap Analysis Platform"
    api_v1_prefix: str = "/api/v1"

    mysql_user: str = Field(default="root", alias="DB_USER")
    mysql_password: str = Field(default="admin@123", alias="DB_PASSWORD")
    mysql_host: str = Field(default="localhost", alias="DB_HOST")
    mysql_port: int = Field(default=3306, alias="DB_PORT")
    mysql_db: str = Field(default="smart_career_guidance", alias="DB_NAME")

    jwt_secret_key: str = Field(default="change-me-in-production", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    @property
    def database_url(self) -> str:
        return (
            "mysql+pymysql://"
            f"{self.mysql_user}:{self.mysql_password}@"
            f"{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

