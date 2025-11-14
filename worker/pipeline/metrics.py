import numpy as np
import pandas as pd
from typing import Dict, Any, List, Tuple
from scipy.signal import savgol_filter


def _interp_gaps(frames: np.ndarray, xs: np.ndarray, ys: np.ndarray, max_gap: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    # Ensure contiguous frames, linearly interpolating gaps up to max_gap
    out_frames = [int(frames[0])]
    out_x = [float(xs[0])]
    out_y = [float(ys[0])]
    for i in range(1, len(frames)):
        f_prev, f_cur = int(frames[i - 1]), int(frames[i])
        x_prev, y_prev = float(xs[i - 1]), float(ys[i - 1])
        x_cur, y_cur = float(xs[i]), float(ys[i])
        gap = f_cur - f_prev
        if gap <= 0:
            continue
        if gap == 1:
            out_frames.append(f_cur)
            out_x.append(x_cur)
            out_y.append(y_cur)
        elif gap - 1 <= max_gap:
            # interpolate
            for g in range(1, gap + 1):
                alpha = g / gap
                out_frames.append(f_prev + g)
                out_x.append(x_prev * (1 - alpha) + x_cur * alpha)
                out_y.append(y_prev * (1 - alpha) + y_cur * alpha)
        else:
            # break trajectory (do not stitch across long gap)
            out_frames.append(f_cur)
            out_x.append(x_cur)
            out_y.append(y_cur)
    return np.array(out_frames), np.array(out_x), np.array(out_y)


def _smooth_path(p: np.ndarray, window: int, poly: int) -> np.ndarray:
    n = len(p)
    if n < 3:
        return p
    w = min(window if window % 2 == 1 else window - 1, n if n % 2 == 1 else n - 1)
    if w < 3:
        return p
    xs = savgol_filter(p[:, 0], window_length=w, polyorder=min(poly, w - 1))
    ys = savgol_filter(p[:, 1], window_length=w, polyorder=min(poly, w - 1))
    return np.column_stack([xs, ys])


def compute_track_metrics(track_df: pd.DataFrame, fps: float, um_per_px: float, sg_win: int, sg_poly: int) -> Dict[str, Any]:
    f = track_df["frame"].to_numpy().astype(int)
    x = track_df["x_px"].to_numpy().astype(float) * um_per_px
    y = track_df["y_px"].to_numpy().astype(float) * um_per_px

    # times
    t = (f - f[0]) / float(fps)
    if len(t) < 2:
        return {
            "duration_s": 0.0,
            "frames": int(len(t)),
            "VCL": 0.0,
            "VSL": 0.0,
            "VAP": 0.0,
            "LIN": 0.0,
            "STR": 0.0,
            "WOB": 0.0,
            "ALH": 0.0,
            "BCF": 0.0,
        }

    p = np.column_stack([x, y])
    dt = np.diff(t)
    dp = np.diff(p, axis=0)
    step_dist = np.linalg.norm(dp, axis=1)

    VCL = float(np.mean(step_dist / np.clip(dt, 1e-6, None)))
    duration = float(t[-1] - t[0]) if t[-1] > t[0] else float(len(t) - 1) / float(fps)
    VSL = float(np.linalg.norm(p[-1] - p[0]) / max(duration, 1e-6))

    ps = _smooth_path(p, window=sg_win, poly=sg_poly)
    dps = np.diff(ps, axis=0)
    VAP = float(np.mean(np.linalg.norm(dps, axis=1) / np.clip(dt, 1e-6, None)))

    LIN = float(VSL / max(VCL, 1e-6))
    STR = float(VSL / max(VAP, 1e-6))
    WOB = float(VAP / max(VCL, 1e-6))

    dev = p - ps
    lat = np.linalg.norm(dev, axis=1)
    if len(lat) >= 3:
        ALH = float(0.5 * (np.percentile(lat, 95) - np.percentile(lat, 5)))
        dlat = np.diff(lat)
        zc = np.sum((dlat[:-1] <= 0) & (dlat[1:] > 0)) + np.sum((dlat[:-1] >= 0) & (dlat[1:] < 0))
        BCF = float(zc / max(duration, 1e-6))
    else:
        ALH = 0.0
        BCF = 0.0

    return {
        "duration_s": float(duration),
        "frames": int(len(t)),
        "VCL": VCL,
        "VSL": VSL,
        "VAP": VAP,
        "LIN": LIN,
        "STR": STR,
        "WOB": WOB,
        "ALH": ALH,
        "BCF": BCF,
    }


def compute_metrics(tracks_df: pd.DataFrame, fps: float, um_per_px: float, cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    if tracks_df is None or tracks_df.empty:
        return [], {"n_tracks": 0}

    max_gap = int(cfg.get("gap_interp_frames", 2))
    sg_win = int(cfg.get("sg_window", 11))
    sg_poly = int(cfg.get("sg_polyorder", 3))
    min_track_s = float(cfg.get("min_track_seconds", 1.0))

    out: List[Dict[str, Any]] = []

    for tid, group in tracks_df.groupby("track_id"):
        g = group.sort_values("frame").drop_duplicates(subset=["frame"])  # ensure order
        frames = g["frame"].to_numpy()
        xs = g["x_px"].to_numpy()
        ys = g["y_px"].to_numpy()
        frames_i, xs_i, ys_i = _interp_gaps(frames, xs, ys, max_gap)
        g2 = pd.DataFrame({"frame": frames_i, "x_px": xs_i, "y_px": ys_i})
        m = compute_track_metrics(g2, fps=fps, um_per_px=um_per_px, sg_win=sg_win, sg_poly=sg_poly)
        if m["duration_s"] >= min_track_s:
            m.update({"track_id": int(tid)})
            out.append(m)

    # summary
    if out:
        arr = pd.DataFrame(out)
        summary = {
            "n_tracks": int(len(out)),
            "vcl_mean_um_s": float(arr["VCL"].mean()),
            "vsl_mean_um_s": float(arr["VSL"].mean()),
            "vap_mean_um_s": float(arr["VAP"].mean()),
            "lin_mean": float(arr["LIN"].mean()),
            "str_mean": float(arr["STR"].mean()),
            "wob_mean": float(arr["WOB"].mean()),
            "alh_mean_um": float(arr["ALH"].mean()),
            "bcf_mean_hz": float(arr["BCF"].mean()),
        }
    else:
        summary = {"n_tracks": 0}

    return out, summary
