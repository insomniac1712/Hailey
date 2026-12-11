from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Hailey"
    log_level: str = "INFO"
    boards_file: str = "boards.json"
    database_url: str = Field(
        default="postgresql+psycopg://hailey:hailey@localhost:5432/hailey",
        repr=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
