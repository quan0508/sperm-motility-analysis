from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from typing import Optional
from ..db.mongo import get_db, get_gridfs
from ..middleware.auth import get_current_user
from ..schemas.videos import VideoUploadResponse
from ..core.config import settings
from bson import ObjectId
import datetime

router = APIRouter()


@router.post("/", response_model=VideoUploadResponse)
async def upload_video(
    file: UploadFile = File(...),
    fps: float = Form(default=settings.DEFAULT_FPS),
    microns_per_pixel: float = Form(default=settings.DEFAULT_UM_PER_PX),
    notes: Optional[str] = Form(None),
    db=Depends(get_db),
    fs=Depends(get_gridfs),
    user=Depends(get_current_user),
):
    if fps <= 0 or microns_per_pixel <= 0:
        raise HTTPException(status_code=400, detail="fps and microns_per_pixel must be > 0")

    # Save file to GridFS
    data = await file.read()
    gridfs_id = await fs.upload_from_stream(file.filename, data, metadata={
        "content_type": file.content_type,
        "user_id": str(user["_id"]),
    })

    # Create video document
    doc = {
        "user_id": user["_id"],
        "filename": file.filename,
        "content_type": file.content_type,
        "gridfs_id": gridfs_id,
        "fps": float(fps),
        "microns_per_pixel": float(microns_per_pixel),
        "notes": notes,
        "created_at": datetime.datetime.utcnow(),
    }
    result = await db["videos"].insert_one(doc)
    return {"video_id": str(result.inserted_id)}
