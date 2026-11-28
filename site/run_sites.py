"""Single-writer SITE-1 -> SITE-2 pipeline: screen candidates, apply drone recon/sensor gate, write sites.geojson atomically.

Usage:
    python site/run_sites.py \
        --candidates site/candidates_galati.json \
        --hazard data/out/sample/hazard.geojson \
        --events data/node_events.sample.jsonl \
        --blocks data/out/sample/blocks.geojson \
        --frames site/recon_frames_e2e.sample.json \
        --recon-events site/drone_sortie.sample.jsonl \
        --now 2026-11-29T10:20:00Z \
        --out data/out/sites.geojson
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from recon import DEFAULT_REQUESTS, evaluate, read_jsonl, write_atomic
from screen import load_json, screen_sites


def update_manifest(manifest_path, filenames=("sites.geojson",)):
    """Add filenames to an existing IFACE-3 manifest.json atomically if not already listed."""
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        return False
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = list(data.get("files", []))
    changed = False
    for name in filenames:
        if name not in files:
            files.append(name)
            changed = True
    if changed:
        data["files"] = sorted(files)
        write_atomic(manifest_path, data)
    return changed


def run_pipeline(candidates, hazard, events, blocks, places=None,
                 frames=None, recon_events=None, requests=None, now=None,
                 require_settled_report=False):
    """Run SITE-1 screening followed by SITE-2 evaluation in memory and return one FeatureCollection."""
    screened = screen_sites(candidates, hazard, events, blocks, places)
    if frames is None and recon_events is None and now is None:
        return screened
    if now is None:
        raise ValueError("now is required when running SITE-2 recon evaluation")
    return evaluate(
        screened,
        frames or [],
        recon_events if recon_events is not None else events,
        requests or [],
        now,
        require_settled_report=require_settled_report,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--hazard", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--frames", type=Path, default=None)
    parser.add_argument("--recon-events", type=Path, default=None,
                        help="Optional separate JSONL for dropped-sensor events (defaults to --events)")
    parser.add_argument("--requests", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument("--now", default=None, help="ISO-8601 UTC timestamp for SITE-2 evaluation")
    parser.add_argument("--require-settled-report", action="store_true",
                        help="Require a dropped-node report at or after the settle window end")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="Optional manifest.json to update with the output filename")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    places_path = args.blocks.with_name("places.geojson")
    places = {}
    if places_path.is_file():
        places = {
            f["properties"]["id"]: f["geometry"]["coordinates"]
            for f in load_json(places_path)["features"]
            if f["geometry"]["type"] == "Point"
        }

    events = list(read_jsonl(args.events))
    recon_events = list(read_jsonl(args.recon_events)) if args.recon_events else events
    frames = json.loads(args.frames.read_text(encoding="utf-8")) if args.frames else None
    requests = list(read_jsonl(args.requests)) if args.requests and args.requests.is_file() else []

    result = run_pipeline(
        load_json(args.candidates)["candidates"],
        load_json(args.hazard)["features"],
        events,
        load_json(args.blocks)["features"],
        places=places,
        frames=frames,
        recon_events=recon_events,
        requests=requests,
        now=args.now,
        require_settled_report=args.require_settled_report,
    )
    write_atomic(args.out, result)
    if args.manifest:
        update_manifest(args.manifest, (args.out.name,))

    counts = Counter(f["properties"]["suitability"] for f in result["features"])
    summary = ", ".join(
        f"{counts[state]} {state}"
        for state in ("VERIFIED", "RANKED", "REJECTED", "EXCLUDED")
        if counts[state]
    )
    print(f"Wrote {args.out.as_posix()} ({summary})")


if __name__ == "__main__":
    main()
