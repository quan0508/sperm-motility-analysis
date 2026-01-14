import os
import tempfile
import gridfs
from typing import Tuple, Dict, Any, List
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
from shared.config import get_settings

settings = get_settings()

_client = None
_db = None
_fs = None


def _get_sync_db():
    global _client, _db, _fs
    if _client is None or _db is None or _fs is None:
        _client = MongoClient(settings.MONGO_URI)
        try:
            _db = _client.get_default_database()
        except Exception:
            _db = _client[settings.DATABASE_NAME]
        _fs = gridfs.GridFSBucket(_db)
    return _db, _fs


def read_video_to_temp(video_id: str) -> Tuple[str, Dict[str, Any]]:
    db, fs = _get_sync_db()
    video = db["videos"].find_one({"_id": ObjectId(video_id)})
    if not video:
        raise FileNotFoundError("Video doc not found")
    grid_id = video["gridfs_id"]
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
    with fs.open_download_stream(grid_id) as stream, open(tmp.name, "wb") as f:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
    meta = {
        "fps": float(video.get("fps", settings.DEFAULT_FPS)),
        "um_per_px": float(video.get("microns_per_pixel", settings.DEFAULT_UM_PER_PX)),
        "user_id": str(video.get("user_id")),
    }
    return tmp.name, meta


def save_analysis(user_id: str, video_id: str, job_id: str, params: Dict[str, Any], summary: Dict[str, Any]) -> str:
    db, _ = _get_sync_db()
    doc = {
        "user_id": ObjectId(user_id),
        "video_id": ObjectId(video_id),
        "job_id": ObjectId(job_id),
        "params": params,
        "summary": summary,
        "created_at": datetime.utcnow(),
    }
    res = db["analyses"].insert_one(doc)
    return str(res.inserted_id)


def save_tracks(analysis_id: str, tracks: List[Dict[str, Any]]):
    db, _ = _get_sync_db()
    if not tracks:
        return
    for t in tracks:
        t["analysis_id"] = ObjectId(analysis_id)
    db["tracks"].insert_many(tracks)


def save_preview_image(analysis_id: str, image_path: str, content_type: str = "image/png") -> str:
    """Save a preview image for an analysis in GridFS and return its file id."""
    db, fs = _get_sync_db()
    filename = f"analysis_{analysis_id}_preview.png"
    with open(image_path, "rb") as f:
        data = f.read()
    metadata = {"analysis_id": ObjectId(analysis_id), "content_type": content_type}
    file_id = fs.upload_from_stream(filename, data, metadata=metadata)
    return str(file_id)


def update_analysis_summary(analysis_id: str, summary: Dict[str, Any]) -> None:
    """Persist an updated summary dict on an existing analysis document."""
    db, _ = _get_sync_db()
    db["analyses"].update_one({"_id": ObjectId(analysis_id)}, {"$set": {"summary": summary}})


def update_job(job_id: str, **fields):
    db, _ = _get_sync_db()
    db["jobs"].update_one({"_id": ObjectId(job_id)}, {"$set": fields})


def set_video_quality(video_id: str, quality: Dict[str, Any]) -> None:
    """Persist computed video quality summary on the video document."""
    db, _ = _get_sync_db()
    db["videos"].update_one({"_id": ObjectId(video_id)}, {"$set": {"quality": quality}})
