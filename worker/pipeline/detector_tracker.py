import os
import pandas as pd
import numpy as np
from typing import List, Dict, Any

try:
    from ultralytics import YOLO
except ImportError:  # pragma: no cover
    YOLO = None


def run_tracking(video_path: str, weights_path: str, conf: float = 0.25, iou: float = 0.5, device: str = "auto") -> pd.DataFrame:
    if YOLO is None:
        raise RuntimeError("ultralytics not installed")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")
    if not os.path.exists(weights_path):
        raise FileNotFoundError(f"Weights not found: {weights_path}")

    model = YOLO(weights_path)

    rows: List[Dict[str, Any]] = []
    # Use Ultralytics built-in tracker; it yields Result objects per frame
    for result in model.track(source=video_path, conf=conf, iou=iou, stream=True, device=device, verbose=False):
        frame_idx = int(result.frame_idx if hasattr(result, "frame_idx") else 0)
        if result.boxes is None:
            continue
        boxes = result.boxes
        ids = boxes.id.cpu().numpy().astype(int) if boxes.id is not None else None
        xyxy = boxes.xyxy.cpu().numpy()
        confs = boxes.conf.cpu().numpy() if boxes.conf is not None else np.zeros(len(xyxy))

        if ids is None:
            # skip detections without track ids
            continue

        for i in range(len(ids)):
            x1, y1, x2, y2 = xyxy[i]
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            rows.append({
                "track_id": int(ids[i]),
                "frame": frame_idx,
                "x_px": float(cx),
                "y_px": float(cy),
                "conf": float(confs[i]),
            })

    df = pd.DataFrame(rows)
    if not df.empty:
        df.sort_values(["track_id", "frame"], inplace=True)
        df.reset_index(drop=True, inplace=True)
    return df
