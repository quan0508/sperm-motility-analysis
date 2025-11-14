import os
from pymongo import MongoClient

mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/sperm_app")
client = MongoClient(mongo_uri)
db = client.get_default_database()

# Users
try:
    db.users.create_index("email", unique=True)
except Exception as e:
    print("users index:", e)

# Videos
db.videos.create_index([("user_id", 1), ("created_at", -1)])

# Jobs
db.jobs.create_index([("user_id", 1), ("created_at", -1)])
db.jobs.create_index([("status", 1), ("created_at", -1)])

# Analyses
db.analyses.create_index("video_id")
db.analyses.create_index([("user_id", 1), ("created_at", -1)])

# Tracks
try:
    db.tracks.create_index([("analysis_id", 1), ("track_id", 1)], unique=True)
except Exception as e:
    print("tracks composite index:", e)

db.tracks.create_index([("analysis_id", 1), ("classification", 1)])

# GridFS files helper index
try:
    db.fs.files.create_index("metadata.video_id")
except Exception:
    pass

print("Indexes created")
