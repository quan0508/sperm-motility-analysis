from pydantic import BaseModel
from typing import Optional, Literal, List


class VideoQualitySummary(BaseModel):
    n_sampled_frames: int

    focus_mean: float
    focus_p10: float
    focus_p90: float

    brightness_mean: float
    brightness_p10: float
    brightness_p90: float

    contrast_mean: float
    contrast_p10: float
    contrast_p90: float

    density_mean: float
    density_p10: float
    density_p90: float

    focus_ok: bool
    illumination_ok: bool
    density_ok: bool
    overall_ok: bool

    warnings: List[str] = []


class JobCreate(BaseModel):
    video_id: str


class JobOut(BaseModel):
    id: str
    status: Literal["queued","running","succeeded","failed"]
    progress: int
    error: Optional[str] = None
    analysis_id: Optional[str] = None
    quality: Optional[VideoQualitySummary] = None
