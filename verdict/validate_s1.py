"""Check the Sentinel-1 change score against the Copernicus EMS flood delineation (EMSR758 AOI03 Pechea).

Inside the EMS area of interest: flooded pixels = EMS observedEvent polygons. Reports mean score inside vs
outside, ROC AUC, an F1/IoU drop-threshold sweep, and a -15 dB after-scene water test when calibrated.
Writes data/build/s1_validation.json.
Usage: python verdict/validate_s1.py path/to/EMSR758_AOI03_DEL_PRODUCT dir
"""
import glob
import json
import os
import sys

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy.stats import rankdata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "data", "build")


def auc(pos, neg):
    # rank-based ROC AUC (Mann-Whitney), no sklearn needed
    ranks = rankdata(np.concatenate([pos, neg]))  # average ranks: ties (many zeros) count half
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def threshold_metrics(scores, truth, threshold):
    pred = scores >= threshold
    tp = int(np.count_nonzero(pred & truth))
    predicted = int(np.count_nonzero(pred))
    flooded = int(np.count_nonzero(truth))
    return {
        "precision": tp / max(predicted, 1),
        "recall": tp / max(flooded, 1),
        "f1": 2 * tp / max(predicted + flooded, 1),
        "iou": tp / max(predicted + flooded - tp, 1),
    }


assert abs(auc(np.array([2.0, 3.0]), np.array([0.0, 1.0])) - 1.0) < 1e-9  # self-check
assert abs(auc(np.zeros(4), np.zeros(4)) - 0.5) < 1e-9  # all ties -> chance

src = sys.argv[1]
pick = lambda name: gpd.read_file(glob.glob(os.path.join(src, f"*_{name}_v1.json"))[0]).to_crs("EPSG:4326")
aoi, flood = pick("areaOfInterestA"), pick("observedEventA")
with rasterio.open(os.path.join(BUILD, "s1_change.tif")) as s:
    score, tr, shape, crs = s.read(1), s.transform, s.shape, s.crs
    tags = s.tags()
    full_db = float(tags.get("FULL_DB", "6"))  # older rasters used the fixed 6 dB default
    if not np.isfinite(full_db) or full_db <= 0:
        raise ValueError("s1_change.tif FULL_DB tag must be finite and positive")
in_aoi = rasterize(aoi.geometry, shape, transform=tr).astype(bool)
truth = rasterize(flood.geometry, shape, transform=tr).astype(bool)
m = in_aoi & np.isfinite(score)
assert m.sum() > 1000, "EMS AOI does not overlap the change raster: widen --bbox in s1_change.py"
valid_scores, valid_truth = score[m], truth[m]
pos, neg = valid_scores[valid_truth], valid_scores[~valid_truth]
if not len(pos) or not len(neg):
    raise ValueError("EMS AOI overlap must contain both flooded and dry pixels")
rng = np.random.default_rng(0)
sub = lambda a: a if len(a) <= 200_000 else rng.choice(a, 200_000, replace=False)
out = {"ems": "EMSR758 AOI03 Pechea DEL v1", "aoi_pixels": int(m.sum()), "flood_share": float(valid_truth.mean()),
       "mean_flooded": float(pos.mean()), "mean_dry": float(neg.mean()), "auc": round(auc(sub(pos), sub(neg)), 3),
       "full_db": full_db, "thresholds": {}}
for t in (0.3, 0.5, 0.7):
    metrics = threshold_metrics(valid_scores, valid_truth, t)
    out["thresholds"][t] = {key: round(metrics[key], 3) for key in ("precision", "recall", "iou")}

water = tags.get("MODE") == "water"  # score is not a dB drop, so the drop sweep does not apply
sweep = {} if water else {step / 2: threshold_metrics(valid_scores, valid_truth, (step / 2) / full_db)
         for step in range(1, 17)}
# Increasing threshold order breaks F1 ties in favor of the lowest drop.
out["mode"] = tags.get("MODE", "change")
out["fitted_drop_db"] = max(sweep, key=lambda t: sweep[t]["f1"]) if sweep else None
out["drop_thresholds_db"] = {t: {key: round(metrics[key], 6) for key in ("f1", "iou")}
                             for t, metrics in sweep.items()}

if tags.get("CALIBRATED") == "YES":
    with rasterio.open(os.path.join(BUILD, "s1_after_sigma0_db.tif")) as s:
        if (s.shape, s.transform, s.crs) != (shape, tr, crs):
            raise ValueError("s1_after_sigma0_db.tif must match the change raster grid")
        after_db = s.read(1)
    valid_after = in_aoi & np.isfinite(after_db)
    water_test = {"threshold_db": -15.0}
    for label, pixels in (("flooded", valid_after & truth), ("dry", valid_after & ~truth)):
        water_test[f"{label}_pixels"] = int(pixels.sum())
        water_test[f"{label}_share_below"] = float((after_db[pixels] < -15).mean()) if pixels.any() else None
    out["sigma0_water_test"] = water_test

path = os.path.join(BUILD, "s1_validation.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
