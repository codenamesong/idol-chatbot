from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def find_env_file() -> Path | None:
    for directory in Path(__file__).resolve().parents:
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None


class Settings(BaseSettings):
    upstage_api_key: str
    service_api_key: str
    manager_password: str

    model_config = SettingsConfigDict(env_file=find_env_file(), extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(**{})
