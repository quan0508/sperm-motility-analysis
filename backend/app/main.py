from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core.config import settings
from .api import routes_auth, routes_videos, routes_jobs, routes_analyses, routes_assets

app = FastAPI(title="Sperm Motility API", version="0.1.0")

# CORS (adjust in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(routes_auth.router, prefix="/auth", tags=["auth"])
app.include_router(routes_videos.router, prefix="/videos", tags=["videos"])
app.include_router(routes_jobs.router, prefix="/jobs", tags=["jobs"])
app.include_router(routes_analyses.router, prefix="/analyses", tags=["analyses"])
app.include_router(routes_assets.router, prefix="/assets", tags=["assets"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
