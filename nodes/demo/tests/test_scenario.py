"""DEMO-1: verify the 7-act scenario driver runs end to end in an isolated directory."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scenario import run_scenario  # noqa: E402


def test_scenario_auto_runs_all_seven_acts_live(tmp_path):
    build, out, ui = tmp_path / "build", tmp_path / "out", tmp_path / "ui"
    res = run_scenario(auto=True, settle_s=0.0, build_dir=build, out_dir=out, ui_dir=ui)
    assert res["ok"] is True
    assert len(res["acts"]) == 7
    try:
        import shapely  # noqa: F401
        has_shapely = True
    except ImportError:
        has_shapely = False
    if has_shapely:
        assert res["fallback_acts"] == [], f"unexpected fallbacks: {res['acts']}"
    else:
        assert set(res["fallback_acts"]) <= {3}, f"unexpected fallbacks: {res['acts']}"
    assert (out / "hazard.geojson").exists()
    assert (out / "places.geojson").exists()
    assert (out / "sites.geojson").exists()
    assert (out / "corridors.geojson").exists()
    assert (out / "drone_track.jsonl").exists()

    sites = {f["properties"]["id"]: f["properties"]
             for f in json.loads((out / "sites.geojson").read_text())["features"]}
    assert sites["C-004"]["suitability"] == "VERIFIED"
    assert sites["C-005"]["suitability"] == "REJECTED"

    # Act 2 must never forge a human decision in data/ui/decisions.jsonl.
    assert not (ui / "decisions.jsonl").exists()
    # Act 5 REG-1 create must actually land in places.geojson.
    place_ids = {f["properties"]["id"] for f in json.loads((out / "places.geojson").read_text())["features"]}
    assert "P-9001" in place_ids

    # Verify IFACE-2 events carry no leaked coordinates and carry drone-drop metadata.
    events = [json.loads(line) for line in (build / "node_events.jsonl").read_text().splitlines()]
    assert events and all("lon" not in e and "lat" not in e for e in events)
    assert any(e.get("deployed_by") == "drone" and e.get("site") == "C-004" and e.get("deployed_ts") for e in events)
