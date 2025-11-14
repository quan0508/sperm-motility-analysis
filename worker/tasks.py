import os
import traceback
from shared.config import get_settings
from .celery_app import celery_app

settings = get_settings()


@celery_app.task(name="worker.tasks.ping")
def ping():
    return "pong"


@celery_app.task(name="worker.tasks.analyze_video")
def analyze_video(job_id: str):
    """Analyze a video by job_id. Heavy imports are deferred to runtime so the
    worker can start and register tasks even if optional ML deps are missing.
    """
    try:
        # Defer heavy imports until task runs
        from .pipeline.io.storage import (
            read_video_to_temp,
            save_analysis,
            save_tracks,
            update_job,
        )
        from .pipeline.detector_tracker_legacy import run_tracking_legacy
        from .pipeline.metrics import compute_metrics
        from .pipeline.classify import classify_track, aggregate_classes

        # set job running
        update_job(job_id, status="running", progress=5)

        # fetch video and download to temp
        from pymongo import MongoClient
        from bson import ObjectId
        client = MongoClient(settings.MONGO_URI)
        db = client.get_default_database()
        if db is None:
            db = client[settings.DATABASE_NAME]
        job = db["jobs"].find_one({"_id": ObjectId(job_id)})
        if not job:
            update_job(job_id, status="failed", error="Job not found")
            return
        video_id = str(job["video_id"])

        tmp_path, meta = read_video_to_temp(video_id)
        fps = float(meta["fps"])  # required at upload
        um_per_px = float(meta["um_per_px"])  # required at upload

        update_job(job_id, progress=15)

        # tracking
        weights_path = settings.YOLO_WEIGHTS_PATH or "weights/ver_18_best(sperm).pt"
        tracks_df = run_tracking_legacy(
            video_path=tmp_path,
            weights_path=weights_path,
            conf=settings.DEFAULT_CONF_THRES,
            iou=settings.DEFAULT_IOU_THRES,
            frame_rate=fps,
            track_activation_threshold=0.25,
            minimum_matching_threshold=0.8,
            lost_track_buffer=30,
            device=settings.DEVICE,
        )

        update_job(job_id, progress=50)

        # metrics
        metrics_cfg = {
            "gap_interp_frames": settings.WHO_GAP_INTERP_FRAMES,
            "sg_window": settings.WHO_SG_WINDOW,
            "sg_polyorder": settings.WHO_SG_POLYORDER,
            "min_track_seconds": settings.WHO_MIN_TRACK_SECONDS,
        }
        track_metrics, summary = compute_metrics(tracks_df, fps=fps, um_per_px=um_per_px, cfg=metrics_cfg)

        # classify
        thr = {
            "pr": {"vap_um_s": 25.0, "str": 0.8, "vsl_um_s": 25.0},
            "np": {"min_vcl_um_s": 5.0},
        }
        classes = []
        out_tracks = []
        for m in track_metrics:
            cls = classify_track(m, thr)
            classes.append(cls)
            out_tracks.append({
                "track_id": int(m["track_id"]),
                "metrics": {
                    "vcl_um_s": m["VCL"],
                    "vsl_um_s": m["VSL"],
                    "vap_um_s": m["VAP"],
                    "lin": m["LIN"],
                    "str": m["STR"],
                    "wob": m["WOB"],
                    "alh_um": m["ALH"],
                    "bcf_hz": m["BCF"],
                    "duration_s": m["duration_s"],
                    "frames": m["frames"],
                },
                "classification": cls,
            })

        class_summary = aggregate_classes(classes)
        summary.update(class_summary)

        # persist
        analysis_id = save_analysis(
            user_id=str(job["user_id"]),
            video_id=video_id,
            job_id=job_id,
            params={
                "weights_path": weights_path,
                "fps": fps,
                "um_per_px": um_per_px,
            },
            summary=summary,
        )
        save_tracks(analysis_id, out_tracks)

        update_job(job_id, status="succeeded", progress=100, analysis_id=analysis_id)

    except Exception as e:
        # Make best-effort to update job on failure
        try:
            from .pipeline.io.storage import update_job  # type: ignore
            tb = traceback.format_exc()
            update_job(job_id, status="failed", error=f"{e}\n{tb}")
        except Exception:
            pass
        raise
    finally:
        try:
            if 'tmp_path' in locals() and tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except Exception:
            pass
