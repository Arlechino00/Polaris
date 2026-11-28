"""Check the Sentinel-1 change score against the Copernicus EMS flood delineation (EMSR758 AOI03 Pechea).

Inside the EMS area of interest: flooded pixels = EMS observedEvent polygons. Reports mean score inside vs
outside, ROC AUC, and precision/recall/IoU at a few thresholds. Writes data/build/s1_validation.json.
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


def auc(pos, neg):
    # rank-based ROC AUC (Mann-Whitney), no sklearn needed
    ranks = rankdata(np.concatenate([pos, neg]))  # average ranks: ties (many zeros) count half
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


assert abs(auc(np.array([2.0, 3.0]), np.array([0.0, 1.0])) - 1.0) < 1e-9  # self-check
assert abs(auc(np.zeros(4), np.zeros(4)) - 0.5) < 1e-9  # all ties -> chance

src = sys.argv[1]
pick = lambda name: gpd.read_file(glob.glob(os.path.join(src, f"*_{name}_v1.json"))[0]).to_crs("EPSG:4326")
aoi, flood = pick("areaOfInterestA"), pick("observedEventA")
with rasterio.open(os.path.join(ROOT, "data", "build", "s1_change.tif")) as s:
    score, tr, shape = s.read(1), s.transform, s.shape
in_aoi = rasterize(aoi.geometry, shape, transform=tr).astype(bool)
truth = rasterize(flood.geometry, shape, transform=tr).astype(bool)
m = in_aoi & np.isfinite(score)
assert m.sum() > 1000, "EMS AOI does not overlap the change raster: widen --bbox in s1_change.py"
pos, neg = score[m & truth], score[m & ~truth]
rng = np.random.default_rng(0)
sub = lambda a: a if len(a) <= 200_000 else rng.choice(a, 200_000, replace=False)
out = {"ems": "EMSR758 AOI03 Pechea DEL v1", "aoi_pixels": int(m.sum()), "flood_share": float(truth[m].mean()),
       "mean_flooded": float(pos.mean()), "mean_dry": float(neg.mean()), "auc": round(auc(sub(pos), sub(neg)), 3),
       "thresholds": {}}
for t in (0.3, 0.5, 0.7):
    pred = score[m] >= t
    tp = (pred & truth[m]).sum()
    out["thresholds"][t] = {"precision": round(float(tp / max(pred.sum(), 1)), 3),
                            "recall": round(float(tp / max(truth[m].sum(), 1)), 3),
                            "iou": round(float(tp / max((pred | truth[m]).sum(), 1)), 3)}
path = os.path.join(ROOT, "data", "build", "s1_validation.json")
json.dump(out, open(path, "w"), indent=1)
print(json.dumps(out, indent=1))
