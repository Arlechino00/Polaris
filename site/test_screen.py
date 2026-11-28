"""Run with python site/test_screen.py."""

from math import isclose

from screen import screen_sites, vikor


def candidate(site_id, **overrides):
    return {
        "id": site_id, "kind": "shelter", "lon": 28.04, "lat": 45.435,
        "capacity": 80, "slope": 0.04, "dem_low": False, "ems_inside": False,
        **overrides,
    }


def event(node, **overrides):
    return {
        "node": node, "rx_ts": "2026-11-29T10:08:00Z", "auth": "ok",
        "type": "shelter_env", **overrides,
    }


def properties(candidates, events=(), hazard=(), places=None):
    blocks = [{
        "geometry": {"type": "Point", "coordinates": [28.04, 45.435]},
        "properties": {"pop": 20},
    }]
    output = screen_sites(candidates, hazard, events, blocks, places)
    return {f["properties"]["id"]: f["properties"] for f in output["features"]}


def test_exclusion():
    hazard = [{"geometry": {"type": "Polygon", "coordinates": [[
        [28.039, 45.434], [28.041, 45.434], [28.041, 45.436],
        [28.039, 45.436], [28.039, 45.434],
    ]]}}]
    excluded = candidate("C-001", lon=28.039, s1_water=0.5, ems_inside=True,
                         dem_low=True, slope=0.16, drone={"verdict": "VERIFIED", "osnma": True})
    result = properties([excluded], hazard=hazard)["C-001"]
    assert result["suitability"] == "EXCLUDED"
    assert result["rank"] is result["vikor_q"] is result["drone_rank"] is None
    assert result["reasons"] == [
        "inside hazard polygon", "inside EMS footprint", "S1 water 0.5", "low DEM terrain",
        "slope 0.16 exceeds 0.15",
    ]
    assert result["evidence"] == ["EMS", "S1", "DEM"]
    at_limit = properties([candidate("C-002", slope=0.15, s1_water=0.49)])["C-002"]
    assert at_limit["suitability"] == "RANKED"


def test_vikor():
    costs = [[0.8, 0, 0, 0], [0.4, 0.4, 0.4, 0.4], [0, 0, 0, 0]]
    scores = vikor(costs)
    # A: S=0.2, scaled R=0.8. B: S=0.4, scaled R=0.4.
    assert all(isclose(actual, expected) for actual, expected in zip(scores, [0.5, 0.4, 0.0], strict=True))
    assert scores[2] < scores[1] < scores[0]
    assert isclose(vikor([costs[0]])[0], scores[0])
    first, larger, farther = properties([
        candidate("C-001"), candidate("C-002", capacity=999), candidate("C-003", lon=28.08),
    ]).values()
    assert first["vikor_q"] == larger["vikor_q"] < farther["vikor_q"]


def test_sensor_penalty():
    candidates = [
        candidate("C-001"),
        candidate("C-002", lon=28.045, capacity=500),
        candidate("C-003", lon=28.05, capacity=1000),
    ]
    events = [
        event("N-1", site="C-001", co_ppm=4, gas_alarm=False),
        event("N-7", site="C-002", deployed_by="drone", co_ppm=42, gas_alarm=True),
        event("N-7", type="gnss_interference"),
        event("N-8", lon=28.045, lat=45.436, co_ppm=30),
        event("N-9", site="C-003", co_ppm=80, auth="bad"),
        event("N-10", site="C-003", co_ppm=80, rx_ts="2026-11-29T09:52:00Z"),
        event("N-11", site="C-001", co_ppm=90, rx_ts="2026-11-29T09:52:00Z"),
        event("N-12", lon=28.045, lat=45.4371, co_ppm=90),
    ]
    result = properties(candidates, events, places={"N-7": (28.045, 45.435)})
    clean, penalized, stale = (result[c["id"]] for c in candidates)
    assert clean["vikor_q"] < penalized["vikor_q"]
    assert penalized["nodes"] == ["N-12", "N-7", "N-8"]
    assert "NODE" in penalized["evidence"]
    assert {"CO 42 ppm at N-7", "gas alarm at N-7", "GNSS interference at N-7",
            "CO 30 ppm at N-8"} <= set(penalized["reasons"])
    assert "CO 90 ppm at N-11" not in clean["reasons"]
    assert "not sensed" not in stale["reasons"]
    assert "no recent sensor readings" in stale["reasons"]
    assert "NODE" not in stale["evidence"]


def test_drone_and_queue():
    candidates = [
        candidate("C-001", drone={"verdict": "VERIFIED", "osnma": False}),
        candidate("C-002", kind="medpoint", drone={"verdict": "VERIFIED", "osnma": True}),
        candidate("C-003", drone={"verdict": "REJECTED", "osnma": True}),
        candidate("C-004", slope=0.12, drone={"verdict": "REJECTED", "osnma": False}),
        candidate("C-005", slope=0.14),
    ]
    result = properties(candidates, [event("N-1", site="C-001", co_ppm=2)])
    capped, verified, rejected, missing, lower = (result[c["id"]] for c in candidates)
    assert capped["suitability"] == missing["suitability"] == "RANKED"
    assert "drone fix not authenticated" in capped["reasons"]
    assert "drone fix not authenticated" in missing["reasons"]
    assert "DRONE" in capped["evidence"]
    assert verified["suitability"] == "VERIFIED" and verified["drone_rank"] is None
    assert verified["visibility"] == "officer" and capped["visibility"] == "public"
    assert rejected["suitability"] == "REJECTED" and rejected["drone_rank"] is None
    assert "drone inspection rejected site" in rejected["reasons"]
    assert missing["nodes"] == [] and "not sensed" in missing["reasons"]
    assert missing["vikor_q"] > capped["vikor_q"]
    assert (missing["drone_rank"], lower["drone_rank"], capped["drone_rank"]) == (1, 2, 3)


if __name__ == "__main__":
    test_exclusion()
    test_vikor()
    test_sensor_penalty()
    test_drone_and_queue()
    print("SITE-1 tests passed (4 cases)")
