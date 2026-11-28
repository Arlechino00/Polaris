"""Run the SITE-2 checks with python site/test_recon.py."""

from recon import evaluate


def ts(minute, second=0):
    return f"2026-11-29T10:{minute:02}:{second:02}Z"


def candidate(site="C-001", q=0.4, suitability="RANKED"):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [28.045, 45.438]},
        "properties": {
            "id": site, "kind": "medpoint", "suitability": suitability, "rank": 1,
            "vikor_q": q, "reasons": ["screened"], "evidence": ["EO"], "nodes": [],
            "drone_rank": 99, "visibility": "public", "source": "test", "label": "REPLAY",
        },
    }


def frame(site="C-001", **fields):
    return {"site": site, "frame_id": "F-1", "verdict": "CLEAR", "osnma": True,
            "ts": ts(0), "label": "REPLAY", **fields}


def reading(site="C-001", **fields):
    return {"node": "N-12", "type": "shelter_env", "auth": "ok", "rx_ts": ts(1),
            "deployed_by": "drone", "site": site, "deployed_ts": ts(0), "co_ppm": 29, **fields}


def solve(features, frames=(), events=(), requests=(), now=ts(10)):
    sites = {"type": "FeatureCollection", "features": features}
    result = evaluate(sites, frames, events, requests, now)
    return {f["properties"]["id"]: f["properties"] for f in result["features"]}


def check(status, reason, **inputs):
    props = solve([candidate()], **inputs)["C-001"]
    assert props["suitability"] == status, props
    assert reason in props["reasons"], props
    return props


def test_statuses():
    check("RANKED", "awaiting drone sortie")
    check("RANKED", "awaiting drone sortie", frames=[frame(ts=ts(11))], events=[reading()])
    check("RANKED", "awaiting drone sortie", frames=[frame()], events=[reading(deployed_by="human")])
    check("RANKED", "awaiting drone sortie", frames=[frame()], events=[reading(auth="failed")])
    check("REJECTED", "drone frame blocked", frames=[frame(verdict="BLOCKED", osnma=False)])
    check("RANKED", "drone fix not authenticated", frames=[frame(osnma=False)], events=[reading()])
    check("RANKED", "awaiting drone sensor (1 min left)", frames=[frame()], events=[reading()], now=ts(9, 59))
    check("RANKED", "awaiting drone sensor (9 min left)", frames=[frame()], events=[reading()], now=ts(1))
    props = check("VERIFIED", "drone recon clear and sensor settled", frames=[frame()], events=[reading(auth="gateway")])
    assert props["evidence"] == ["EO", "DRONE", "NODE"], props
    assert props["nodes"] == ["N-12"] and props["drone_rank"] is None, props


def test_hazards():
    for fields, reason in (
        ({"co_ppm": 30}, "CO 30 ppm at N-12"),
        ({"co_ppm": 42}, "CO 42 ppm at N-12"),
        ({"gas_alarm": True}, "gas alarm at N-12"),
        ({"smoke": True}, "smoke at N-12"),
        ({"type": "gnss_interference"}, "GNSS interference at N-12"),
    ):
        check("REJECTED", reason, frames=[frame()], events=[reading(**fields)], now=ts(1))

    hazard = {"node": "N-12", "type": "shelter_env", "auth": "ok", "rx_ts": ts(10), "co_ppm": 42}
    check("REJECTED", "CO 42 ppm at N-12", frames=[frame()], events=[hazard, reading()])
    check("REJECTED", "CO 42 ppm at N-12", frames=[frame()],
          events=[reading(), {**hazard, "rx_ts": ts(11)}], now=ts(11))
    check("VERIFIED", "drone recon clear and sensor settled", frames=[frame()], events=[
        reading(), reading(co_ppm=42, rx_ts=ts(11)), reading(co_ppm=42, auth="failed"),
        reading(co_ppm=42, rx_ts="2026-11-29T09:59:59Z"),
        reading(site="C-002", node="N-13", co_ppm=42),
    ])


def test_liveness():
    silent = {"node": "N-12", "type": "node_silent", "auth": "gateway", "rx_ts": ts(5)}
    back = {**silent, "type": "node_back", "rx_ts": ts(8)}
    check("RANKED", "drone sensor silent", frames=[frame()], events=[reading(), silent])
    check("RANKED", "drone sensor silent", frames=[frame()], events=[reading(), silent], now=ts(5))
    check("RANKED", "drone sensor silent", frames=[frame()], events=[reading(type="node_back")])
    check("VERIFIED", "drone recon clear and sensor settled", frames=[frame()], events=[back, reading(), silent])


def test_queue():
    features = [candidate(site, q) for site, q in (
        ("C-001", 0.8), ("C-002", 0.3), ("C-003", 0.1), ("C-005", 0.05), ("C-006", 0.01),
    )]
    features.append(candidate("C-004", 0.0, "EXCLUDED"))
    requests = [
        {"id": rid, "ts": ts(1), "site_id": site, "node": "R7", "event_type": "node_silent",
         "severity": 3, "reasons": ["missed heartbeats"], "label": "REPLAY"}
        for rid, site in (("R1", "C-001"), ("R1", "C-002"), ("R2", "C-004"),
                          ("R3", "C-005"), ("R4", "C-001"))
    ]
    result = solve(features, [frame("C-004"), frame("C-005"), frame("C-006")],
                   [reading("C-004", node="N-4"), reading("C-005", node="N-5", co_ppm=42),
                    reading("C-006", node="N-6")], requests, now=ts(5))
    assert {site: props["drone_rank"] for site, props in result.items()} == {
        "C-001": 1, "C-002": 4, "C-003": 3, "C-004": None, "C-005": 2, "C-006": None,
    }, result
    assert result["C-004"]["suitability"] == "EXCLUDED" and result["C-004"]["evidence"] == ["EO"], result


def test_repeated_evaluation():
    out = solve([candidate()], [frame()], [reading()], now=ts(9))["C-001"]
    feature = candidate()
    feature["properties"] = out
    out = solve([feature], [frame(verdict="BLOCKED", ts=ts(9)), frame()], [reading()])["C-001"]
    assert out["suitability"] == "REJECTED", out
    assert out["reasons"] == ["screened", "drone frame blocked"], out
    assert out["evidence"] == ["EO", "DRONE", "NODE"] and out["nodes"] == ["N-12"], out


def test_input_rejections_stay_out_of_queue():
    gas_rejection = candidate("C-001", 0.01, "REJECTED")
    gas_rejection["properties"]["reasons"] = ["gas alarm at S1", "CO 61 ppm at S1", "screened"]
    drone_rejection = candidate("C-006", 0.02, "REJECTED")
    drone_rejection["properties"]["reasons"] = ["screened", "drone inspection rejected site"]
    result = solve(
        [gas_rejection, drone_rejection, candidate("C-002")],
        frames=[frame("C-001")], events=[reading("C-001")],
        requests=[{"id": "R1", "ts": ts(1), "site_id": "C-001"}],
    )
    for feature in (gas_rejection, drone_rejection):
        original = feature["properties"]
        props = result[original["id"]]
        assert props == {**original, "drone_rank": None}, props
    assert result["C-002"]["drone_rank"] == 1, result


def test_retains_input_reasons_in_order():
    feature = candidate()
    reasons = ["CO 35 ppm at S1", "screened", "smoke at S2", "GNSS interference at S3", "screened"]
    feature["properties"]["reasons"] = reasons.copy()
    props = solve([feature])["C-001"]
    assert props["reasons"] == [*reasons, "awaiting drone sortie"], props
    assert feature["properties"]["reasons"] == reasons, feature


def test_replaces_drone_status_reasons_when_sensor_outcome_is_known():
    feature = candidate("C-005")
    pending = "drone frame clear; awaiting drone sensor"
    feature["properties"]["reasons"] = ["not sensed", pending, "screened", "awaiting drone sensor (1 min left)"]
    frames = [frame("C-005")]
    clean = reading("C-005", node="D5")
    waiting = solve([feature], frames, [clean], now=ts(9))["C-005"]
    assert pending in waiting["reasons"], waiting
    silent = {"node": "D5", "type": "node_silent", "auth": "gateway", "rx_ts": ts(5)}
    for events, status, reason in (
        ([reading("C-005", node="D5", co_ppm=45)], "REJECTED", "CO 45 ppm at D5"),
        ([clean], "VERIFIED", "drone recon clear and sensor settled"),
        ([clean, silent], "RANKED", "drone sensor silent"),
    ):
        props = solve([feature], frames, events)["C-005"]
        assert props["suitability"] == status, props
        assert props["reasons"] == ["not sensed", "screened", reason], props


if __name__ == "__main__":
    test_statuses()
    test_hazards()
    test_liveness()
    test_queue()
    test_repeated_evaluation()
    test_input_rejections_stay_out_of_queue()
    test_retains_input_reasons_in_order()
    test_replaces_drone_status_reasons_when_sensor_outcome_is_known()
    print("SITE-2 recon tests passed")
