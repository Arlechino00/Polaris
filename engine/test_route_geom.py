"""Tests for geometry-based route-segment matching when props['edge'] is null."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import engine  # noqa: E402

SAMPLE_ROUTES = os.path.join(ROOT, "data", "out", "sample", "routes.geojson")


def test_sample_routes_match_geometry_when_edge_is_null():
    graph = engine._load_graph()
    if not graph:
        return
    with open(SAMPLE_ROUTES, encoding="utf-8") as fh:
        features = json.load(fh)["features"]
    assert all(f["properties"].get("edge") is None for f in features)
    walk, applied, missing = engine._route_walk(features)
    assert missing == 0, f"expected 0 missing routes, got {missing}"
    assert applied > 0, f"expected blocked/unsure edges applied, got {applied}"

    edge_map = engine._route_edge_map(features)
    matched_ids = {rid for rids in edge_map.values() for rid in rids}
    assert matched_ids == {"R1", "R2", "R3"}, matched_ids

    # Explicit nonexistent edge ID still counts as missing (does not fall back).
    bad = [{"type": "Feature", "geometry": features[0]["geometry"],
            "properties": {"id": "R-BAD", "verdict": "BLOCKED", "edge": [-1, -2]}}]
    _, bad_applied, bad_missing = engine._route_walk(bad)
    assert bad_applied == 0 and bad_missing == 1


if __name__ == "__main__":
    test_sample_routes_match_geometry_when_edge_is_null()
    print("route geometry edge matching tests passed")
