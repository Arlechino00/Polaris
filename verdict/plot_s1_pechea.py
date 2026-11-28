"""Generate a slide-ready Sentinel-1 vs Copernicus EMSR758 (Pechea) validation visual.

Reads real build rasters (s1_after_sigma0_db.tif, s1_change.tif, s1_validation.json) and
Copernicus EMSR758 AOI03 Pechea DEL polygons. Writes a widescreen PNG styled in the
Polaris / Danube Pilot Chart palette.

Usage:
  python verdict/plot_s1_pechea.py D:\\Projects\\cassini-data\\raw\\emsr758\\del --out data/build/s1_pechea_slide.png
"""

import argparse
import glob
import json
import os
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build"

# Polaris / Danube Pilot Chart palette
PAPER = "#F7F4EB"
PANEL = "#EFEADF"
NAVY = "#13263B"
SLATE = "#4A5D70"
GRID = "#D7D1C3"
EMS_MAGENTA = "#C8285C"
S1_TEAL = "#0E7C9E"
AMBER = "#B86B11"


def compute_roc(scores, truth, steps=200):
    """Empirical ROC curve (FPR, TPR) on valid AOI pixels."""
    pos = scores[truth]
    neg = scores[~truth]
    thresholds = np.linspace(1.0, 0.0, steps)
    tpr = np.array([(pos >= t).mean() for t in thresholds])
    fpr = np.array([(neg >= t).mean() for t in thresholds])
    return fpr, tpr


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ems_dir", help="EMSR758 AOI03 DEL product directory")
    ap.add_argument("--build", type=Path, default=BUILD, help="directory with s1_*.tif and s1_validation.json")
    ap.add_argument("--out", type=Path, default=BUILD / "s1_pechea_slide.png")
    args = ap.parse_args()

    pick = lambda name: gpd.read_file(glob.glob(os.path.join(args.ems_dir, f"*_{name}_v1.json"))[0]).to_crs("EPSG:4326")
    aoi = pick("areaOfInterestA")
    flood = pick("observedEventA")
    val = json.loads((args.build / "s1_validation.json").read_text(encoding="utf-8"))

    # Crop sigma0 raster to AOI bounds (+small margin)
    minx, miny, maxx, maxy = aoi.total_bounds
    pad_x, pad_y = (maxx - minx) * 0.04, (maxy - miny) * 0.04
    bounds = (minx - pad_x, miny - pad_y, maxx + pad_x, maxy + pad_y)

    with rasterio.open(args.build / "s1_after_sigma0_db.tif") as src:
        win = from_bounds(*bounds, transform=src.transform)
        sigma0 = src.read(1, window=win)
        w_bounds = rasterio.windows.bounds(win, src.transform)

    with rasterio.open(args.build / "s1_change.tif") as src:
        score, tr, shape = src.read(1), src.transform, src.shape
    in_aoi = rasterize(aoi.geometry, shape, transform=tr).astype(bool)
    truth = rasterize(flood.geometry, shape, transform=tr).astype(bool)
    mask = in_aoi & np.isfinite(score)
    fpr, tpr = compute_roc(score[mask], truth[mask])

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.edgecolor": SLATE,
        "axes.linewidth": 0.9,
        "text.color": NAVY,
        "axes.labelcolor": NAVY,
        "xtick.color": SLATE,
        "ytick.color": SLATE,
    })

    fig = plt.figure(figsize=(16, 9), dpi=180, facecolor=PAPER)

    # Header
    fig.text(0.04, 0.935, "POLARIS  |  Copernicus Sentinel-1 vs. EMS Validation — Pechea Flood (Sept 2024)",
             fontsize=17.5, fontweight="bold", color=NAVY)
    fig.text(0.04, 0.892,
             "REAL DATA · Sentinel-1A GRD VV (σ⁰ calibrated, water mode) evaluated against Copernicus EMSR758 AOI03 flood delineation",
             fontsize=11, color=SLATE)
    fig.text(0.96, 0.935, "REAL DATA", fontsize=10.5, fontweight="bold", color=PAPER, ha="right",
             bbox=dict(boxstyle="round,pad=0.35", facecolor=S1_TEAL, edgecolor="none"))

    # Explicit non-overlapping axes: [left, bottom, width, height]
    ax_map = fig.add_axes([0.06, 0.11, 0.34, 0.72])
    cax = fig.add_axes([0.415, 0.11, 0.014, 0.72])
    ax_roc = fig.add_axes([0.535, 0.455, 0.425, 0.375])
    ax_card = fig.add_axes([0.535, 0.11, 0.425, 0.275])

    # Left panel: Sentinel-1 sigma0 map + EMS flood overlay
    ax_map.set_facecolor("#1A2633")
    extent = [w_bounds[0], w_bounds[2], w_bounds[1], w_bounds[3]]
    im = ax_map.imshow(sigma0, extent=extent, origin="upper", cmap="bone", vmin=-24, vmax=-5, aspect="auto")
    aoi.boundary.plot(ax=ax_map, color="#FFFFFF", linewidth=1.2, linestyle="--", alpha=0.85, aspect=None)
    flood.plot(ax=ax_map, facecolor=EMS_MAGENTA, edgecolor=EMS_MAGENTA, alpha=0.48, linewidth=0.9, aspect=None)
    ax_map.set_xlim(bounds[0], bounds[2])
    ax_map.set_ylim(bounds[1], bounds[3])
    ax_map.set_title("Sentinel-1A VV σ⁰ (dB) + EMSR758 Flood",
                     fontsize=12.5, fontweight="bold", pad=10, loc="left")
    ax_map.set_xlabel("Longitude (°E)", fontsize=10)
    ax_map.set_ylabel("Latitude (°N)", fontsize=10)
    ax_map.tick_params(labelsize=9)

    cbar = fig.colorbar(im, cax=cax)
    cbar.set_label("Backscatter σ⁰ (dB) · darker = open water", fontsize=9.5, color=NAVY, labelpad=8)
    cbar.ax.tick_params(labelsize=8.8, colors=SLATE)

    legend_handles = [
        mpatches.Patch(facecolor=EMS_MAGENTA, edgecolor=EMS_MAGENTA, alpha=0.65, label="EMS observed flood (authority)"),
        plt.Line2D([0], [0], color="#FFFFFF", lw=1.3, ls="--", label="EMSR758 AOI03 Pechea"),
    ]
    leg = ax_map.legend(handles=legend_handles, loc="lower left", frameon=True, facecolor=NAVY,
                        edgecolor="none", fontsize=9, labelcolor=PAPER)
    leg.get_frame().set_alpha(0.88)

    # Top-right panel: ROC curve
    ax_roc.set_facecolor(PANEL)
    ax_roc.grid(True, color=GRID, linewidth=0.8)
    ax_roc.plot([0, 1], [0, 1], linestyle="--", color=SLATE, linewidth=1.1, label="Random ranking (AUC 0.50)")
    ax_roc.plot(fpr, tpr, color=S1_TEAL, linewidth=2.6, label=f"S1 water score (ROC AUC = {val['auc']:.3f})")
    ax_roc.fill_between(fpr, tpr, fpr, where=(tpr >= fpr), color=S1_TEAL, alpha=0.12)

    for t_str, pt_color, offset in [("0.3", AMBER, (10, -14)), ("0.5", EMS_MAGENTA, (10, -8)), ("0.7", NAVY, (10, 4))]:
        t = float(t_str)
        pt_tpr = float((score[mask][truth[mask]] >= t).mean())
        pt_fpr = float((score[mask][~truth[mask]] >= t).mean())
        ax_roc.scatter([pt_fpr], [pt_tpr], color=pt_color, s=42, zorder=5)
        ax_roc.annotate(f"score ≥ {t_str} (recall {pt_tpr:.0%})", (pt_fpr, pt_tpr),
                        xytext=offset, textcoords="offset points", fontsize=8.8, color=NAVY,
                        fontweight="bold")

    ax_roc.set_xlim(0, 1)
    ax_roc.set_ylim(0, 1)
    ax_roc.set_title("Pixel-Level Ranking Skill Inside AOI03 (946k pixels)",
                     fontsize=12.5, fontweight="bold", pad=10, loc="left")
    ax_roc.set_xlabel("False Positive Rate (dry pixels flagged)", fontsize=10)
    ax_roc.set_ylabel("True Positive Rate (flood recall)", fontsize=10)
    ax_roc.legend(loc="lower right", frameon=True, facecolor=PAPER, edgecolor=GRID, fontsize=9.2)

    # Bottom-right panel: Metrics + honest operational role card
    ax_card.axis("off")
    card_bg = mpatches.FancyBboxPatch((0.0, 0.0), 1.0, 1.0, boxstyle="round,pad=0.015,rounding_size=0.03",
                                      facecolor=PANEL, edgecolor=GRID, linewidth=1.2, transform=ax_card.transAxes)
    ax_card.add_patch(card_bg)

    wt = val["sigma0_water_test"]
    enrichment = wt["flooded_share_below"] / wt["dry_share_below"]
    ax_card.text(0.035, 0.87, "Validated Numbers — EMSR758 AOI03 Pechea", fontsize=11.5, fontweight="bold", color=NAVY)
    metrics_lines = [
        f"• ROC AUC (water mode): {val['auc']:.3f}  (mean {val['mean_flooded']:.3f} flooded vs {val['mean_dry']:.3f} dry)",
        f"• σ⁰ < −15 dB water test: {wt['flooded_share_below']:.1%} flooded vs {wt['dry_share_below']:.1%} dry ({enrichment:.2f}×)",
        f"• Flood share in AOI: {val['flood_share']:.2%}  ({wt['flooded_pixels']:,} / {val['aoi_pixels']:,} pixels)",
        "• Galați city demo: 0.00 water score (city did not flood — honest null)",
    ]
    y = 0.70
    for line in metrics_lines:
        ax_card.text(0.035, y, line, fontsize=9.3, color=NAVY)
        y -= 0.14

    banner = mpatches.FancyBboxPatch((0.025, 0.045), 0.95, 0.19, boxstyle="round,pad=0.01,rounding_size=0.02",
                                     facecolor=NAVY, edgecolor="none", transform=ax_card.transAxes)
    ax_card.add_patch(banner)
    ax_card.text(0.50, 0.14,
                 "Sentinel-1 ranks where drones look first  ·  Copernicus EMS is the authority",
                 fontsize=9.6, fontweight="bold", color=PAPER, ha="center", va="center")

    # Footer
    fig.text(0.04, 0.03,
             "Sources: Copernicus Sentinel-1A GRD VV (2024-09-21, calibrated σ⁰) & Copernicus Emergency Management Service EMSR758 AOI03 Pechea DEL v1 (2024-09).",
             fontsize=8.8, color=SLATE)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=180, facecolor=PAPER)
    plt.close(fig)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
