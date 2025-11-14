from pydantic import BaseModel, Field
from typing import Optional

class VideoOut(BaseModel):
    id: str
    filename: str
    content_type: str
    fps: float
    microns_per_pixel: float
    duration_s: Optional[float] = None

class VideoUploadResponse(BaseModel):
    video_id: str
