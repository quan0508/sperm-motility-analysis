from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from ..db.mongo import get_db
from ..middleware.auth import get_current_user
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorGridFSBucket

router = APIRouter()


@router.get("/{file_id}")
async def get_asset(file_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    bucket = AsyncIOMotorGridFSBucket(db)
    try:
        oid = ObjectId(file_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid file id")

    # In a full implementation, check metadata for user ownership.
    try:
        stream = await bucket.open_download_stream(oid)
    except Exception:
        raise HTTPException(status_code=404, detail="Asset not found")

    async def file_iterator():
        while True:
            chunk = await stream.readchunk()
            if not chunk:
                break
            yield chunk
        await stream.close()

    headers = {"Content-Type": stream.metadata.get("content_type", "application/octet-stream") if stream.metadata else "application/octet-stream"}
    return StreamingResponse(file_iterator(), headers=headers)
