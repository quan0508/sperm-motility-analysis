from celery import Celery
from shared.config import get_settings
import platform

settings = get_settings()

celery_app = Celery(
    "sperm_app",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_acks_late=True,
    worker_max_tasks_per_child=20,
    task_default_queue="analysis",
    # Ensure the worker imports our task module so tasks are registered
    include=["worker.tasks"],
    # Route analyze_video explicitly to the analysis queue (belt-and-suspenders)
    task_routes={
        "worker.tasks.analyze_video": {"queue": "analysis"},
    },
)

# Use a Windows-friendly worker pool by default to avoid billiard/prefork issues
if platform.system() == "Windows":
    # 'solo' avoids multiprocessing on Windows which commonly fails with prefork
    celery_app.conf.worker_pool = "solo"
    celery_app.conf.worker_concurrency = 1
