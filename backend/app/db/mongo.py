from motor.motor_asyncio import AsyncIOMotorClient
from motor.motor_asyncio import AsyncIOMotorGridFSBucket
from ..core.config import settings

_client: AsyncIOMotorClient | None = None
_db = None
_gridfs: AsyncIOMotorGridFSBucket | None = None


async def get_db():
    global _client, _db
    if _client is None or _db is None:
        _client = AsyncIOMotorClient(settings.MONGO_URI)
        try:
            _db = _client.get_default_database()
        except Exception:
            _db = _client[settings.DATABASE_NAME]
    return _db


async def get_gridfs():
    global _gridfs
    if _gridfs is None:
        db = await get_db()
        _gridfs = AsyncIOMotorGridFSBucket(db)
    return _gridfs
