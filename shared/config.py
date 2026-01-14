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

    # CASA / kinematics defaults (system-level, not user-tunable)
    DEFAULT_FPS: float = 30.0
    DEFAULT_UM_PER_PX: float = 0.26

    # WHO-style metrics defaults
    # ~10 frames at 30 fps -> ~0.33 s minimum track duration
    WHO_MIN_TRACK_SECONDS: float = 10.0 / 30.0
    WHO_GAP_INTERP_FRAMES: int = 2
    WHO_SG_WINDOW: int = 5
    WHO_SG_POLYORDER: int = 2

    # Tracker association defaults (for custom trackers; ByteTrack has its own logic)
    TRACK_MAX_DISTANCE_UM: float = 50.0

    # Detection defaults
    DEFAULT_CONF_THRES: float = 0.25
    DEFAULT_IOU_THRES: float = 0.5
    DEVICE: str = Field(default="auto")

    # Upload constraints (server hard limit)
    MAX_UPLOAD_MB: int = 800
    ALLOWED_EXTENSIONS: List[str] = Field(default_factory=lambda: [
        "mp4", "avi", "mov", "mkv", "webm"
    ])

    # pydantic-settings v2 config
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
