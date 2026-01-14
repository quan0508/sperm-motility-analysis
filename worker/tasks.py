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
            set_video_quality,
            save_preview_image,
            update_analysis_summary,
        )
        from .pipeline.detector_tracker_legacy import run_tracking_legacy
        from .pipeline.metrics import compute_metrics
        from .pipeline.classify import classify_track, aggregate_classes
        from .pipeline.quality import compute_video_quality, quality_summary_to_dict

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
        fps = float(meta["fps"])  # may fall back to system default
        um_per_px = float(meta["um_per_px"])  # may fall back to system default

        # --- video quality gate (non-fatal) ---
        quality_cfg = {
            # nothing for now; QUALITY_DEFAULTS are used inside the module
        }
        q_summary = compute_video_quality(tmp_path, fps=fps, um_per_px=um_per_px, cfg=quality_cfg)
        q_doc = quality_summary_to_dict(q_summary)

        # persist quality on video and job
        set_video_quality(video_id, q_doc)
        update_job(job_id, progress=15, quality=q_doc)

        # tracking
        # Prefer explicit YOLO_WEIGHTS_PATH if set; otherwise default to ONNX model for CPU inference
        weights_path = settings.YOLO_WEIGHTS_PATH or "weights/YOLO11n-VISEM.onnx"

        # Force CPU for ONNX inference unless explicitly overridden in settings
        device = settings.DEVICE or "cpu"

        tracks_df = run_tracking_legacy(
            video_path=tmp_path,
            weights_path=weights_path,
            conf=settings.DEFAULT_CONF_THRES,
            iou=settings.DEFAULT_IOU_THRES,
            frame_rate=fps,
            track_activation_threshold=0.25,
            minimum_matching_threshold=0.8,
            lost_track_buffer=30,
            device=device,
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

        # attach quality summary to analysis summary as well
        summary["quality"] = q_doc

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

        # Generate and save up to two preview frames with detected sperm, if possible.
        # We embed small PNG previews directly into the analysis summary (base64)
        # so the frontend can render them without going through /assets.
        try:
            if not tracks_df.empty:
                import cv2
                import tempfile
                import numpy as np
                import base64

                unique_frames = np.sort(tracks_df["frame"].unique())
                if len(unique_frames) == 0:
                    raise ValueError("No frames available for preview generation")

                # Choose up to two representative frames: earliest and mid-sequence
                frame_indices = [int(unique_frames[0])]
                if len(unique_frames) > 1:
                    frame_indices.append(int(unique_frames[len(unique_frames) // 2]))

                cap = cv2.VideoCapture(tmp_path)
                preview_images_b64: list[str] = []

                for idx in frame_indices:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                    ret, frame = cap.read()
                    if not ret:
                        continue

                    frame_tracks = tracks_df[tracks_df["frame"] == idx]
                    for _, row in frame_tracks.iterrows():
                        cx, cy = int(row["x_px"]), int(row["y_px"])
                        cv2.circle(frame, (cx, cy), 6, (0, 255, 0), 2)

                    # Encode frame as PNG bytes and then base64 so it can live in the summary document
                    success, buf = cv2.imencode(".png", frame)
                    if not success:
                        continue
                    png_bytes = buf.tobytes()
                    b64 = base64.b64encode(png_bytes).decode("ascii")
                    preview_images_b64.append(b64)

                cap.release()

                if preview_images_b64:
                    summary["preview_image_1"] = preview_images_b64[0]
                    if len(preview_images_b64) > 1:
                        summary["preview_image_2"] = preview_images_b64[1]

                # Persist updated summary so frontend can see embedded preview images
                update_analysis_summary(analysis_id, summary)
        except Exception:
            # Preview generation is best-effort and should not fail the analysis
            pass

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
