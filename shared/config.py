from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional


class Settings(BaseSettings):
    # Database and broker
    MONGO_URI: str = Field(default="mongodb://localhost:27017/sperm_app")
    DATABASE_NAME: str = Field(default="sperm_app")
    REDIS_URL: str = Field(default="redis://localhost:6379/0")

    # Security
    JWT_SECRET: str = Field(default="change_this_secret")
    JWT_EXPIRE_MINUTES: int = Field(default=60)

    # Storage and ML
    YOLO_WEIGHTS_PATH: Optional[str] = None
    VIDEO_STORAGE: str = Field(default="gridfs")

    # WHO metrics defaults
    WHO_MIN_TRACK_SECONDS: float = 1.0
    WHO_GAP_INTERP_FRAMES: int = 2
    WHO_SG_WINDOW: int = 11
    WHO_SG_POLYORDER: int = 3

    # Detection defaults
    DEFAULT_CONF_THRES: float = 0.25
    DEFAULT_IOU_THRES: float = 0.5
    DEVICE: str = Field(default="auto")

    # Upload constraints
    MAX_UPLOAD_MB: int = 512
    ALLOWED_EXTENSIONS: List[str] = Field(default_factory=lambda: [
        "mp4", "avi", "mov", "mkv", "webm"
    ])

    # pydantic-settings v2 config
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
