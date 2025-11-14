import os
import cv2
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional

try:
    from ultralytics import YOLO
    import supervision as sv
except ImportError:  # pragma: no cover
    YOLO = None
    sv = None


def run_tracking_legacy(
    video_path: str,
    weights_path: str,
    conf: float = 0.25,
    iou: float = 0.5,
    frame_rate: Optional[float] = None,
    track_activation_threshold: float = 0.25,
    minimum_matching_threshold: float = 0.8,
    lost_track_buffer: int = 30,
    device: str = "auto",
) -> pd.DataFrame:
    """
    Legacy tracking pipeline adapted from your motility.py:
    - Loads YOLO(weights)
    - Runs inference per frame
    - Tracks with supervision.ByteTrack
    - Emits centers in pixel coordinates per tracked id
    """
    if YOLO is None or sv is None:
        raise RuntimeError("ultralytics/supervision not installed")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")
    if not os.path.exists(weights_path):
        raise FileNotFoundError(f"Weights not found: {weights_path}")

    model = YOLO(weights_path)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")

    fps = frame_rate or cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    tracker = sv.ByteTrack(
        track_activation_threshold=track_activation_threshold,
        minimum_matching_threshold=minimum_matching_threshold,
        lost_track_buffer=lost_track_buffer,
        frame_rate=fps,
    )

    rows: List[Dict[str, Any]] = []
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        # YOLO inference per frame
        results = model(frame, conf=conf, iou=iou, device=device)[0]
        detections = sv.Detections.from_ultralytics(results)
        detections = tracker.update_with_detections(detections)

        if detections.tracker_id is None:
            frame_idx += 1
            continue

        for i, tid in enumerate(detections.tracker_id):
            x1, y1, x2, y2 = detections.xyxy[i]
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            conf_i = (
                float(detections.confidence[i])
                if detections.confidence is not None
                else 0.8
            )
            rows.append(
                {
                    "track_id": int(tid),
                    "frame": int(frame_idx),
                    "x_px": float(cx),
                    "y_px": float(cy),
                    "conf": conf_i,
                }
            )

        frame_idx += 1

    cap.release()

    df = pd.DataFrame(rows)
    if not df.empty:
        df.sort_values(["track_id", "frame"], inplace=True)
        df.reset_index(drop=True, inplace=True)
    return df
