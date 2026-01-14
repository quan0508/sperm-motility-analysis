import cv2
import numpy as np
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional


@dataclass
class VideoQualityFrameStats:
    frame_idx: int
    blur_laplacian_var: float
    brightness_mean: float
    contrast: float
    density_estimate: float


@dataclass
class VideoQualitySummary:
    n_sampled_frames: int

    focus_mean: float
    focus_p10: float
    focus_p90: float

    brightness_mean: float
    brightness_p10: float
    brightness_p90: float

    contrast_mean: float
    contrast_p10: float
    contrast_p90: float

    density_mean: float
    density_p10: float
    density_p90: float

    focus_ok: bool
    illumination_ok: bool
    density_ok: bool
    overall_ok: bool

    warnings: List[str]


QUALITY_DEFAULTS: Dict[str, Any] = {
    "sample_interval_frames": 10,
    "max_sampled_frames": 300,
    "focus_laplacian_min": 50.0,
    "brightness_min": 50.0,
    "brightness_max": 200.0,
    "contrast_min": 20.0,
    "density_min_per_frame": 10.0,
    "density_max_per_frame": 200.0,
    "min_fraction_frames_ok": 0.8,
}


def _percentiles(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"mean": 0.0, "p10": 0.0, "p90": 0.0}
    arr = np.asarray(values, dtype=float)
    return {
        "mean": float(arr.mean()),
        "p10": float(np.percentile(arr, 10)),
        "p90": float(np.percentile(arr, 90)),
    }


def _estimate_density_per_frame(binary_mask: np.ndarray) -> float:
    # count connected components (excluding background) as proxy for sperm heads
    num_labels, _ = cv2.connectedComponents(binary_mask)
    return max(0.0, float(num_labels - 1))


def _compute_frame_stats(gray: np.ndarray, um_per_px: float, frame_size: Optional[tuple]) -> VideoQualityFrameStats:
    h, w = gray.shape[:2]

    # Focus (blur) via Laplacian variance
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    blur_var = float(lap.var())

    # Brightness & contrast
    brightness_mean = float(gray.mean())
    contrast = float(gray.std())

    # Enhance contrast for thresholding
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    eq = clahe.apply(gray)

    # Otsu threshold
    _, binary = cv2.threshold(eq, 0, 255, cv2.THRESH_OTSU)

    # Morphological opening to clean small noise
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)

    density = _estimate_density_per_frame(opened)

    return VideoQualityFrameStats(
        frame_idx=0,  # will be overwritten by caller
        blur_laplacian_var=blur_var,
        brightness_mean=brightness_mean,
        contrast=contrast,
        density_estimate=density,
    )


def compute_video_quality(
    video_path: str,
    fps: float,
    um_per_px: float,
    cfg: Optional[Dict[str, Any]] = None,
) -> VideoQualitySummary:
    cfg_all = {**QUALITY_DEFAULTS, **(cfg or {})}

    sample_interval = int(cfg_all["sample_interval_frames"])
    max_frames = int(cfg_all["max_sampled_frames"])

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return VideoQualitySummary(
            n_sampled_frames=0,
            focus_mean=0.0,
            focus_p10=0.0,
            focus_p90=0.0,
            brightness_mean=0.0,
            brightness_p10=0.0,
            brightness_p90=0.0,
            contrast_mean=0.0,
            contrast_p10=0.0,
            contrast_p90=0.0,
            density_mean=0.0,
            density_p10=0.0,
            density_p90=0.0,
            focus_ok=False,
            illumination_ok=False,
            density_ok=False,
            overall_ok=False,
            warnings=["Video could not be opened for quality assessment."],
        )

    frame_stats: List[VideoQualityFrameStats] = []
    frame_idx = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % sample_interval == 0 and len(frame_stats) < max_frames:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                stats = _compute_frame_stats(gray, um_per_px=um_per_px, frame_size=(frame.shape[1], frame.shape[0]))
                stats.frame_idx = frame_idx
                frame_stats.append(stats)

            frame_idx += 1

            if len(frame_stats) >= max_frames:
                break
    finally:
        cap.release()

    if not frame_stats:
        return VideoQualitySummary(
            n_sampled_frames=0,
            focus_mean=0.0,
            focus_p10=0.0,
            focus_p90=0.0,
            brightness_mean=0.0,
            brightness_p10=0.0,
            brightness_p90=0.0,
            contrast_mean=0.0,
            contrast_p10=0.0,
            contrast_p90=0.0,
            density_mean=0.0,
            density_p10=0.0,
            density_p90=0.0,
            focus_ok=False,
            illumination_ok=False,
            density_ok=False,
            overall_ok=False,
            warnings=["No frames available for quality assessment."],
        )

    blur_vals = [fs.blur_laplacian_var for fs in frame_stats]
    bright_vals = [fs.brightness_mean for fs in frame_stats]
    contrast_vals = [fs.contrast for fs in frame_stats]
    density_vals = [fs.density_estimate for fs in frame_stats]

    blur_stats = _percentiles(blur_vals)
    bright_stats = _percentiles(bright_vals)
    contrast_stats = _percentiles(contrast_vals)
    density_stats = _percentiles(density_vals)

    # per-frame acceptance
    focus_min = float(cfg_all["focus_laplacian_min"])
    b_min = float(cfg_all["brightness_min"])
    b_max = float(cfg_all["brightness_max"])
    c_min = float(cfg_all["contrast_min"])
    d_min = float(cfg_all["density_min_per_frame"])
    d_max = float(cfg_all["density_max_per_frame"])
    min_frac = float(cfg_all["min_fraction_frames_ok"])

    n = len(frame_stats)

    focus_ok_frames = sum(1 for v in blur_vals if v >= focus_min)
    illum_ok_frames = sum(
        1
        for b, c in zip(bright_vals, contrast_vals)
        if (b_min <= b <= b_max) and (c >= c_min)
    )
    density_ok_frames = sum(1 for d in density_vals if d_min <= d <= d_max)

    frac_focus_ok = focus_ok_frames / n if n else 0.0
    frac_illum_ok = illum_ok_frames / n if n else 0.0
    frac_density_ok = density_ok_frames / n if n else 0.0

    focus_ok = frac_focus_ok >= min_frac
    illumination_ok = frac_illum_ok >= min_frac
    density_ok = frac_density_ok >= min_frac

    overall_ok = focus_ok and illumination_ok and density_ok

    warnings: List[str] = []
    if not focus_ok:
        warnings.append(
            "Focus (sharpness) outside recommended range in a large fraction of frames."
        )
    if not illumination_ok:
        warnings.append(
            "Illumination (brightness/contrast) outside recommended range in a large fraction of frames."
        )
    if not density_ok:
        warnings.append(
            "Estimated sperm density is outside recommended CASA quality range (too sparse or too dense)."
        )

    return VideoQualitySummary(
        n_sampled_frames=n,
        focus_mean=blur_stats["mean"],
        focus_p10=blur_stats["p10"],
        focus_p90=blur_stats["p90"],
        brightness_mean=bright_stats["mean"],
        brightness_p10=bright_stats["p10"],
        brightness_p90=bright_stats["p90"],
        contrast_mean=contrast_stats["mean"],
        contrast_p10=contrast_stats["p10"],
        contrast_p90=contrast_stats["p90"],
        density_mean=density_stats["mean"],
        density_p10=density_stats["p10"],
        density_p90=density_stats["p90"],
        focus_ok=focus_ok,
        illumination_ok=illumination_ok,
        density_ok=density_ok,
        overall_ok=overall_ok,
        warnings=warnings,
    )


def quality_summary_to_dict(summary: VideoQualitySummary) -> Dict[str, Any]:
    return asdict(summary)
