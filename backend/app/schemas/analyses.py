from pydantic import BaseModel
from typing import Optional, Dict, Any


class AnalysisSummary(BaseModel):
    id: str
    video_id: str
    job_id: str
    summary: Dict[str, Any]

