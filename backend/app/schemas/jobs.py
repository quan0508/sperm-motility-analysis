from pydantic import BaseModel
from typing import Optional, Literal


class JobCreate(BaseModel):
    video_id: str


class JobOut(BaseModel):
    id: str
    status: Literal["queued","running","succeeded","failed"]
    progress: int
    error: Optional[str] = None
    analysis_id: Optional[str] = None
