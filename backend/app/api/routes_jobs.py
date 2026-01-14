from fastapi import APIRouter, Depends, HTTPException
from ..db.mongo import get_db
from ..middleware.auth import get_current_user
from ..schemas.jobs import JobCreate, JobOut
from ..core.config import settings
from celery import Celery
from bson import ObjectId
import datetime

router = APIRouter()

# Celery client (fire-and-forget)
celery_client = Celery(broker=settings.REDIS_URL)


@router.post("/analyze", response_model=JobOut)
async def create_job(payload: JobCreate, db=Depends(get_db), user=Depends(get_current_user)):
    # Validate video ownership
    video = await db["videos"].find_one({"_id": ObjectId(payload.video_id), "user_id": user["_id"]})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    job_doc = {
        "user_id": user["_id"],
        "video_id": video["_id"],
        "status": "queued",
        "progress": 0,
        "created_at": datetime.datetime.utcnow(),
    }
    res = await db["jobs"].insert_one(job_doc)

    # enqueue task to 'analysis' queue
    celery_client.send_task("worker.tasks.analyze_video", args=[str(res.inserted_id)], queue="analysis")

    return {"id": str(res.inserted_id), "status": "queued", "progress": 0, "analysis_id": None}


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    job = await db["jobs"].find_one({"_id": ObjectId(job_id), "user_id": user["_id"]})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    analysis_id = job.get("analysis_id")
    if analysis_id:
        # Normalize to string if ObjectId
        analysis_id = str(analysis_id)
    
    return {
        "id": str(job["_id"]),
        "status": job.get("status", "queued"),
        "progress": int(job.get("progress", 0)),
        "error": job.get("error"),
        "analysis_id": analysis_id,
        "quality": job.get("quality"),
    }
