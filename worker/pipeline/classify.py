from typing import Dict, Any, List
from shared.constants import CLASS_PR, CLASS_NP, CLASS_IM


def classify_track(metrics: Dict[str, Any], thr: Dict[str, Any]) -> str:
    pr_vap = float(thr.get("pr", {}).get("vap_um_s", 25.0))
    pr_str = float(thr.get("pr", {}).get("str", 0.8))
    pr_vsl = float(thr.get("pr", {}).get("vsl_um_s", 25.0))
    np_vcl = float(thr.get("np", {}).get("min_vcl_um_s", 5.0))

    if (metrics.get("VAP", 0.0) >= pr_vap and metrics.get("STR", 0.0) >= pr_str) or metrics.get("VSL", 0.0) >= pr_vsl:
        return CLASS_PR
    if metrics.get("VCL", 0.0) >= np_vcl:
        return CLASS_NP
    return CLASS_IM


def aggregate_classes(classes: List[str]) -> Dict[str, Any]:
    total = len(classes)
    pr = sum(1 for c in classes if c == CLASS_PR)
    np_ = sum(1 for c in classes if c == CLASS_NP)
    im = sum(1 for c in classes if c == CLASS_IM)
    return {
        "pr_count": pr,
        "np_count": np_,
        "im_count": im,
        "pr_percent": (pr / total) * 100 if total else 0.0,
        "np_percent": (np_ / total) * 100 if total else 0.0,
        "im_percent": (im / total) * 100 if total else 0.0,
    }
