"""WEATHER-1 acceptance checks. Run: python engine/test_weather.py or pytest engine/test_weather.py"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import corridors  # noqa: E402
import engine  # noqa: E402

REPLAY_WEATHER = os.path.join(ROOT, "data", "weather_galati.replay.json")
SAMPLE_EVENTS = os.path.join(ROOT, "data", "node_events.sample.jsonl")
SAMPLE_DIR = os.path.join(ROOT, "data", "out", "sample")
SAMPLE_ASSIGNMENT = os.path.join(SAMPLE_DIR, "assignment.json")
SAMPLE_CORRIDORS = os.path.join(SAMPLE_DIR, "corridors.geojson")
SAMPLE_PLACES = os.path.join(SAMPLE_DIR, "places.geojson")
SAMPLE_ROUTES = os.path.join(SAMPLE_DIR, "routes.geojson")


def test_replay_weather_record_valid():
    assert os.path.isfile(REPLAY_WEATHER), REPLAY_WEATHER
    with open(REPLAY_WEATHER, encoding="utf-8") as fh:
        raw_text = fh.read()
        raw = json.loads(raw_text)
    assert "safe" not in raw_text.lower()
    for key in ("ts", "t_c", "rh", "rain", "precip_mm", "lat", "lon", "source"):
        assert key in raw, (key, raw)
    assert isinstance(raw["t_c"], (int, float))
    assert isinstance(raw["rh"], (int, float)) and 0 <= raw["rh"] <= 100
    assert isinstance(raw["rain"], bool)
    assert isinstance(raw["ts"], str) and raw["ts"].endswith("Z")
    assert isinstance(raw["source"], str) and "REPLAY" in raw["source"]
    assert "safe" not in raw["source"].lower()

    loaded = engine.load_weather(REPLAY_WEATHER)
    assert loaded == {
        "t_c": raw["t_c"],
        "rh": raw["rh"],
        "rain": raw["rain"],
        "source": raw["source"],
        "ts": raw["ts"],
    }


def test_sample_outputs_have_weather_and_flags():
    expected = engine.load_weather(REPLAY_WEATHER)
    with open(SAMPLE_ASSIGNMENT, encoding="utf-8") as fh:
        assignment = json.load(fh)
    assert assignment.get("weather") == expected, assignment.get("weather")
    routed = [fl for fl in assignment["flows"] if fl["place"] is not None]
    assert routed
    for fl in routed:
        cond = fl["conditions"]
        assert cond is not None, fl
        wflags = [f for f in cond["flags"] if f["code"] in ("ice", "wet")]
        assert wflags, cond["flags"]
        assert all("REPLAY" in f["source"] and "safe" not in f["text"].lower() for f in wflags), wflags

    with open(SAMPLE_CORRIDORS, encoding="utf-8") as fh:
        corr = json.load(fh)
    assert corr.get("weather") == expected, corr.get("weather")
    opened = [f for f in corr["features"] if f["properties"]["status"] == "OPEN"]
    assert opened
    for feat in opened:
        cond = feat["properties"]["conditions"]
        assert cond is not None, feat
        wflags = [f for f in cond["flags"] if f["code"] in ("ice", "wet")]
        assert wflags, cond["flags"]
        assert all("REPLAY" in f["source"] and "safe" not in f["text"].lower() for f in wflags), wflags


def test_engine_and_corridors_wire_weather():
    expected = engine.load_weather(REPLAY_WEATHER)
    with tempfile.TemporaryDirectory() as d:
        engine.run_once(SAMPLE_EVENTS, engine.DEFAULT_SCENARIO, d)
        with open(os.path.join(d, "assignment.json"), encoding="utf-8") as fh:
            assignment = json.load(fh)
        assert assignment["weather"] == expected
        routed = [fl for fl in assignment["flows"] if fl["place"] is not None]
        assert routed
        for fl in routed:
            wflags = [f for f in fl["conditions"]["flags"] if f["code"] in ("ice", "wet")]
            assert wflags and "REPLAY" in wflags[0]["source"], fl["conditions"]["flags"]

        corr_out = os.path.join(d, "corridors.geojson")
        corr = corridors.run(SAMPLE_PLACES, SAMPLE_ROUTES, out_path=corr_out)
        assert corr["weather"] == expected
        opened = [f for f in corr["features"] if f["properties"]["status"] == "OPEN"]
        assert opened
        for feat in opened:
            wflags = [f for f in feat["properties"]["conditions"]["flags"] if f["code"] in ("ice", "wet")]
            assert wflags and "REPLAY" in wflags[0]["source"], feat["properties"]["conditions"]["flags"]


def test_missing_weather_degrades_cleanly_and_ignores_shelter_air():
    with tempfile.TemporaryDirectory() as d:
        missing = os.path.join(d, "does_not_exist.json")
        assert engine.load_weather(missing) is None
        assert engine.load_weather(None) is None

        # Shelter-air temp_c=-15 in node events must never leak into street weather.
        ev_path = os.path.join(d, "events.jsonl")
        events = [
            {"v": 1, "node": "S1", "type": "shelter_status", "rx_ts": "2026-11-29T10:00:00Z",
             "auth": "ok", "space_left": 90, "capacity": 120},
            {"v": 1, "node": "S1", "type": "shelter_env", "rx_ts": "2026-11-29T10:00:10Z",
             "auth": "ok", "temp_c": -15.0, "rh": 98},
        ]
        with open(ev_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(json.dumps(e) for e in events) + "\n")

        engine.run_once(ev_path, engine.DEFAULT_SCENARIO, d, weather_path=missing)
        with open(os.path.join(d, "assignment.json"), encoding="utf-8") as fh:
            assignment = json.load(fh)
        assert assignment["weather"] is None
        for fl in assignment["flows"]:
            if fl["conditions"]:
                assert not [f for f in fl["conditions"]["flags"] if f["code"] in ("ice", "wet")], fl["conditions"]

        corr = corridors.run(SAMPLE_PLACES, SAMPLE_ROUTES, weather_path=missing)
        assert corr["weather"] is None
        for feat in corr["features"]:
            cond = feat["properties"].get("conditions")
            if cond:
                assert not [f for f in cond["flags"] if f["code"] in ("ice", "wet")], cond


if __name__ == "__main__":
    test_replay_weather_record_valid()
    test_sample_outputs_have_weather_and_flags()
    test_engine_and_corridors_wire_weather()
    test_missing_weather_degrades_cleanly_and_ignores_shelter_air()
    print("all WEATHER-1 checks passed")
