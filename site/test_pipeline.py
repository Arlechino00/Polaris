"""Exercise the SITE-1 to SITE-2 GeoJSON handoff through both CLIs."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
NOW = "2026-11-29T10:20:00Z"
PRESERVED = {"id", "kind", "rank", "vikor_q", "visibility", "source", "label"}
REQUIRED = PRESERVED | {"suitability", "reasons", "evidence", "nodes", "drone_rank"}
EXPECTED = {
    "C-004": ("VERIFIED", "drone recon clear and sensor settled", "D4"),
    "C-005": ("REJECTED", "CO 45 ppm at D5", "D5"),
    "C-008": ("RANKED", "awaiting drone sensor (6 min left)", "D8"),
}


def read_sites(path):
    collection = json.loads(path.read_text(encoding="utf-8"))
    assert collection["type"] == "FeatureCollection", path
    sites = {}
    for feature in collection["features"]:
        props = feature["properties"]
        assert REQUIRED <= props.keys(), (path, props.get("id"), REQUIRED - props.keys())
        assert props["id"] not in sites, (path, props["id"])
        sites[props["id"]] = props
    return sites


def test_pipeline():
    with TemporaryDirectory() as directory:
        temp = Path(directory)
        screened = temp / "sites.geojson"
        verified = temp / "sites_verified.geojson"
        subprocess.run([
            sys.executable, "site/screen.py", "--candidates", "site/candidates_galati.json",
            "--hazard", "data/out/sample/hazard.geojson", "--events", "data/node_events.sample.jsonl",
            "--blocks", "data/out/sample/blocks.geojson", "--out", str(screened),
        ], cwd=ROOT, check=True)
        subprocess.run([
            sys.executable, "site/recon.py", "--sites", str(screened),
            "--frames", "site/recon_frames_e2e.sample.json", "--events", "site/drone_sortie.sample.jsonl",
            "--requests", str(temp / "site_recon_requests.jsonl"), "--now", NOW, "--out", str(verified),
        ], cwd=ROOT, check=True)
        before, after = read_sites(screened), read_sites(verified)

    assert before.keys() == after.keys(), (before.keys(), after.keys())
    assert {site for site, props in before.items() if props["suitability"] == "RANKED"} == EXPECTED.keys(), before
    excluded = {site for site, props in before.items() if props["suitability"] == "EXCLUDED"}
    assert excluded == {"C-002", "C-003", "C-007"}, excluded
    rejected = {site for site, props in before.items() if props["suitability"] == "REJECTED"}
    assert rejected == {"C-001", "C-006"}, rejected
    for site, original in before.items():
        result = after[site]
        for field in PRESERVED:
            assert result[field] == original[field], (site, field, original[field], result[field])
        if site in excluded or site in rejected:
            assert result == original and result["drone_rank"] is None, (site, result)

    for site, (suitability, reason, node) in EXPECTED.items():
        result = after[site]
        assert result["suitability"] == suitability and reason in result["reasons"], (site, result)
        assert {"DRONE", "NODE"} <= set(result["evidence"]) and node in result["nodes"], (site, result)
        assert result["drone_rank"] is None, (site, result)


if __name__ == "__main__":
    test_pipeline()
    print("SITE-1 -> SITE-2 pipeline tests passed")
