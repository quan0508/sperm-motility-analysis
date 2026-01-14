from fastapi import APIRouter, Depends, HTTPException, Response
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

    try:
        # Read entire file content into memory for simplicity/reliability.
        # These preview images are small so this is acceptable.
        chunks = []
        while True:
            chunk = await stream.readchunk()
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        await stream.close()

    data = b"".join(chunks)
    content_type = (
        stream.metadata.get("content_type", "application/octet-stream")
        if getattr(stream, "metadata", None) is not None
        else "application/octet-stream"
    )
    return Response(content=data, media_type=content_type)
