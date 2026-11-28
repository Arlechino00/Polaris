"""Tests for LAND-1 (#2-4), single-writer SITE-1/SITE-2 integration, and DRONE-TRACK-1."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from drone_track import DEFAULT_LAUNCH, append_fixes, build_sortie_fixes
from run_sites import run_pipeline, update_manifest
from sat_sample import sample_ems
from screen import load_json, screen_sites, vikor_stability


def test_vikor_stability():
    # Clearly dominant site should win 100% of Dirichlet weightings
    first, top2 = vikor_stability([[0.05, 0.05, 0.05, 0.05], [0.8, 0.8, 0.8, 0.8], [0.9, 0.9, 0.9, 0.9]])
    assert first == [100, 0, 0], first
    assert top2[0] == 100 and top2[1] == 100 and top2[2] == 0, top2

    # Trade-off between two criteria splits first place across weightings
    first2, top2_2 = vikor_stability([[0.0, 0.9, 0.2, 0.2], [0.9, 0.0, 0.2, 0.2]])
    assert sum(first2) == 100 and 30 <= first2[0] <= 70, first2
    assert top2_2 == [100, 100], top2_2

    # Deterministic across calls
    assert vikor_stability([[0.1, 0.5, 0.3, 0.2], [0.4, 0.1, 0.2, 0.5]]) == vikor_stability(
        [[0.1, 0.5, 0.3, 0.2], [0.4, 0.1, 0.2, 0.5]]
    )


def test_screen_carries_stability_and_osm_metadata():
    candidates = load_json(ROOT / "site" / "candidates_galati.json")["candidates"]
    hazard = load_json(ROOT / "data" / "out" / "sample" / "hazard.geojson")["features"]
    blocks = load_json(ROOT / "data" / "out" / "sample" / "blocks.geojson")["features"]
    places = {
        f["properties"]["id"]: f["geometry"]["coordinates"]
        for f in load_json(ROOT / "data" / "out" / "sample" / "places.geojson")["features"]
    }
    with (ROOT / "data" / "node_events.sample.jsonl").open(encoding="utf-8") as fh:
        events = [json.loads(line) for line in fh if line.strip()]

    out = screen_sites(candidates, hazard, events, blocks, places)
    by_id = {f["properties"]["id"]: f["properties"] for f in out["features"]}
    assert by_id["C-004"]["name"].startswith("Școala Generală")
    assert by_id["C-004"]["label"] == "REAL DATA"
    assert by_id["C-004"]["rank_first_pct"] is not None
    assert by_id["C-004"]["top2_pct"] is not None
    assert by_id["C-002"]["rank_first_pct"] is None  # EXCLUDED
    assert by_id["C-001"]["rank_first_pct"] is None  # REJECTED by gas alarm near S1
    ranked_first_sum = sum(
        p["rank_first_pct"] for p in by_id.values() if p["rank_first_pct"] is not None
    )
    assert 98 <= ranked_first_sum <= 102, ranked_first_sum


def test_sat_sample_ems_polygons():
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        ems = tmp / "ems.json"
        aoi = tmp / "aoi.json"
        ems.write_text(json.dumps({
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[[27.7, 45.5], [27.8, 45.5], [27.8, 45.6], [27.7, 45.6], [27.7, 45.5]]]},
                "properties": {},
            }],
        }), encoding="utf-8")
        aoi.write_text(json.dumps({
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[[27.6, 45.46], [27.87, 45.46], [27.87, 45.74], [27.6, 45.74], [27.6, 45.46]]]},
                "properties": {},
            }],
        }), encoding="utf-8")
        cands = [
            {"id": "P1", "lon": 27.75, "lat": 45.55},  # inside flood polygon
            {"id": "P2", "lon": 27.65, "lat": 45.50},  # inside AOI, dry
            {"id": "G1", "lon": 28.05, "lat": 45.44},  # outside AOI (Galati city)
        ]
        sample_ems(cands, ems, aoi_path=aoi)
        assert cands[0]["ems_inside"] is True and "outside AOI" not in cands[0]["ems_source"]
        assert cands[1]["ems_inside"] is False and "outside AOI" not in cands[1]["ems_source"]
        assert cands[2]["ems_inside"] is False and "outside AOI" in cands[2]["ems_source"]


def test_single_writer_and_settle_report_rule():
    candidates = load_json(ROOT / "site" / "candidates_galati.json")["candidates"]
    hazard = load_json(ROOT / "data" / "out" / "sample" / "hazard.geojson")["features"]
    blocks = load_json(ROOT / "data" / "out" / "sample" / "blocks.geojson")["features"]
    places = {
        f["properties"]["id"]: f["geometry"]["coordinates"]
        for f in load_json(ROOT / "data" / "out" / "sample" / "places.geojson")["features"]
    }
    with (ROOT / "data" / "node_events.sample.jsonl").open(encoding="utf-8") as fh:
        events = [json.loads(line) for line in fh if line.strip()]
    frames = load_json(ROOT / "site" / "recon_frames_e2e.sample.json")
    with (ROOT / "site" / "drone_sortie.sample.jsonl").open(encoding="utf-8") as fh:
        recon_events = [json.loads(line) for line in fh if line.strip()]

    # Default mode matches test_pipeline expectations
    res = run_pipeline(
        candidates, hazard, events, blocks, places=places,
        frames=frames, recon_events=recon_events, now="2026-11-29T10:20:00Z",
    )
    by_id = {f["properties"]["id"]: f["properties"] for f in res["features"]}
    assert by_id["C-004"]["suitability"] == "VERIFIED"
    assert by_id["C-005"]["suitability"] == "REJECTED"
    assert by_id["C-008"]["suitability"] == "RANKED"

    # Strict settle-window end-report mode requires a report at/after deployed_ts + 10 min
    early_only = [
        {"node": "D4", "type": "shelter_env", "auth": "ok", "rx_ts": "2026-11-29T10:09:00Z",
         "deployed_by": "drone", "site": "C-004", "deployed_ts": "2026-11-29T10:08:00Z", "co_ppm": 2},
    ]
    strict_early = run_pipeline(
        candidates, hazard, events, blocks, places=places,
        frames=frames, recon_events=early_only, now="2026-11-29T10:20:00Z",
        require_settled_report=True,
    )
    strict_by_id = {f["properties"]["id"]: f["properties"] for f in strict_early["features"]}
    assert strict_by_id["C-004"]["suitability"] == "RANKED", strict_by_id["C-004"]
    assert "awaiting drone sensor (settle report)" in strict_by_id["C-004"]["reasons"]

    # Adding a clean report at 10:19:00Z (after deployed_ts 10:08:00Z + 10 min = 10:18:00Z) verifies C-004
    settled_events = [
        *early_only,
        {"node": "D4", "type": "shelter_env", "auth": "ok", "rx_ts": "2026-11-29T10:19:00Z",
         "deployed_by": "drone", "site": "C-004", "deployed_ts": "2026-11-29T10:08:00Z", "co_ppm": 2},
    ]
    strict_ok = run_pipeline(
        candidates, hazard, events, blocks, places=places,
        frames=frames, recon_events=settled_events, now="2026-11-29T10:20:00Z",
        require_settled_report=True,
    )
    assert {f["properties"]["id"]: f["properties"] for f in strict_ok["features"]}["C-004"]["suitability"] == "VERIFIED"

    # Manifest updater adds sites.geojson atomically without duplicates
    with TemporaryDirectory() as tmpdir:
        mpath = Path(tmpdir) / "manifest.json"
        mpath.write_text(json.dumps({"files": ["places.geojson"]}), encoding="utf-8")
        assert update_manifest(mpath, ("sites.geojson",)) is True
        assert update_manifest(mpath, ("sites.geojson",)) is False
        assert json.loads(mpath.read_text(encoding="utf-8"))["files"] == ["places.geojson", "sites.geojson"]


def test_drone_track_schema_and_time_scale():
    fixes_1x, meta_1x = build_sortie_fixes(
        28.05191, 45.44487, "C-004",
        start_ts="2026-11-29T10:05:00Z", time_scale=1.0,
    )
    assert meta_1x["launch"] == list(DEFAULT_LAUNCH)
    assert meta_1x["drop_ts"] is not None
    phases = []
    for f in fixes_1x:
        assert {"ts", "drone", "lon", "lat", "alt_m", "heading_deg", "speed_ms", "phase", "task", "osnma", "label"} <= f.keys()
        assert "time_scale" not in f  # omitted at real time
        if not phases or phases[-1] != f["phase"]:
            phases.append(f["phase"])
    assert phases == ["launch", "transit", "recon", "drop", "return", "landed"], phases

    fixes_10x, meta_10x = build_sortie_fixes(
        28.05191, 45.44487, "C-004",
        start_ts="2026-11-29T10:05:00Z", time_scale=10,
    )
    assert all(f["time_scale"] == 10 for f in fixes_10x)

    dropped = []
    with TemporaryDirectory() as tmpdir:
        out = Path(tmpdir) / "drone_track.jsonl"
        append_fixes(out, fixes_10x, live=False, on_drop=lambda fix: dropped.append(fix))
        lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == len(fixes_10x)
    assert len(dropped) == 1 and dropped[0]["ts"] == meta_10x["drop_ts"] and dropped[0]["drone"] == "D1"


if __name__ == "__main__":
    test_vikor_stability()
    test_screen_carries_stability_and_osm_metadata()
    test_sat_sample_ems_polygons()
    test_single_writer_and_settle_report_rule()
    test_drone_track_schema_and_time_scale()
    print("LAND-1 + single-writer + DRONE-TRACK-1 tests passed (5 cases)")
