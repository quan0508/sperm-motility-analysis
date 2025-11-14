from fastapi import APIRouter, Depends, HTTPException
from ..db.mongo import get_db
from ..middleware.auth import get_current_user
from ..schemas.analyses import AnalysisSummary
from bson import ObjectId

router = APIRouter()


@router.get("/", response_model=list[AnalysisSummary])
async def list_analyses(video_id: str | None = None, db=Depends(get_db), user=Depends(get_current_user)):
    q = {"user_id": user["_id"]}
    if video_id:
        q["video_id"] = ObjectId(video_id)
    cursor = db["analyses"].find(q).sort("created_at", -1)
    out = []
    async for doc in cursor:
        out.append({
            "id": str(doc["_id"]),
            "video_id": str(doc["video_id"]),
            "job_id": str(doc.get("job_id", "")),
            "summary": doc.get("summary", {}),
        })
    return out


@router.get("/{analysis_id}", response_model=AnalysisSummary)
async def get_analysis(analysis_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    doc = await db["analyses"].find_one({"_id": ObjectId(analysis_id), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return {
        "id": str(doc["_id"]),
        "video_id": str(doc["video_id"]),
        "job_id": str(doc.get("job_id", "")),
        "summary": doc.get("summary", {}),
    }
