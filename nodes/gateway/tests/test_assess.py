"""#13: every verified node event gets an `assess` object (IFACE-2 addition)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assess import Assessor, holdout_accuracy  # noqa: E402

BASE = {"v": 1, "node": "S1", "node_id": 1, "key_id": 1, "auth": "ok", "link": "sim"}


def env(t, **fields):
    return {**BASE, "type": "shelter_env", "rx_ts": f"2026-11-29T10:{t // 60:02d}:{t % 60:02d}.000Z", **fields}


QUIET = dict(co_ppm=4, gas=False, gas_rel=3, gas_alarm=False, pm25=12, temp_c=10.0, rh=70, presence="moving")


@pytest.fixture(scope="module")
def trained():
    return Assessor.trained(seed=7)


def fresh(trained):
    return trained.fresh()


def test_shape(trained):
    a = fresh(trained).assess(env(0, **QUIET))
    assert set(a) == {"label", "severity", "conf", "escalate", "source", "model", "reasons"}
    assert a["label"] in ("normal", "real_event", "sensor_fault", "unknown")
    assert 1 <= a["severity"] <= 5 and 0 <= a["conf"] <= 1 and a["source"] == "local"


def test_quiet_shelter_is_normal(trained):
    a = fresh(trained).assess(env(0, **QUIET))
    assert a["label"] == "normal" and not a["escalate"]


def test_lone_mq5_rise_is_suspected_fault(trained):
    s = fresh(trained)
    s.assess(env(0, **QUIET))
    a = s.assess(env(20, **{**QUIET, "gas": True, "gas_rel": 80}))
    assert a["label"] == "sensor_fault"
    assert any("second signal" in r for r in a["reasons"])


def test_mq5_plus_certified_detector_is_real_and_escalated(trained):
    s = fresh(trained)
    s.assess(env(0, **QUIET))
    a = s.assess(env(20, **{**QUIET, "gas": True, "gas_rel": 80, "gas_alarm": True}))
    assert a["label"] == "real_event" and a["severity"] == 5 and a["escalate"]


def test_mq5_plus_high_co_is_real_and_escalated(trained):
    s = fresh(trained)
    for t, co in ((0, 4), (60, 25), (120, 45)):
        s.assess(env(t, **{**QUIET, "co_ppm": co}))
    a = s.assess(env(180, **{**QUIET, "co_ppm": 62, "gas": True, "gas_rel": 70}))
    assert a["label"] == "real_event" and a["severity"] >= 4 and a["escalate"]


def test_impossible_co_jump_is_fault(trained):
    s = fresh(trained)
    s.assess(env(0, **QUIET))
    a = s.assess(env(20, **{**QUIET, "co_ppm": 800}))
    assert a["label"] == "sensor_fault"


def test_gradual_co_rise_is_real_moderate(trained):
    s = fresh(trained)
    for i, co in enumerate((4, 12, 20, 28, 36)):
        a = s.assess(env(60 * i, **{**QUIET, "co_ppm": co}))
    assert a["label"] == "real_event" and a["severity"] == 3


def test_route_reports(trained):
    s = fresh(trained)
    blocked = s.assess({**BASE, "node": "R7", "node_id": 7, "type": "road_blocked", "edge_ref": 1,
                        "rx_ts": "2026-11-29T10:01:00.000Z"})
    assert blocked["label"] == "real_event" and blocked["severity"] == 3 and not blocked["escalate"]
    ok = s.assess({**BASE, "node": "R7", "node_id": 7, "type": "passage_confirmed", "edge_ref": 2,
                   "rx_ts": "2026-11-29T10:02:00.000Z"})
    assert ok["label"] == "real_event" and ok["severity"] == 1 and not ok["escalate"]


def test_silent_shelter_escalates(trained):
    s = fresh(trained)
    a = s.assess({**BASE, "type": "node_silent", "auth": "gateway", "silent_s": 95, "rx_ts": "2026-11-29T10:05:00.000Z"},
                 kind="shelter")
    assert a["label"] == "unknown" and a["escalate"]


def test_low_confidence_escalates(trained):
    s = fresh(trained)
    a = s.assess(env(0, co_ppm=29, gas=True, gas_rel=49, pm25=140, temp_c=30.0, rh=40, presence="still"))
    assert a["escalate"] == (a["conf"] < Assessor.ESCALATE_BELOW or a["severity"] >= 4 or a["label"] == "unknown")


def test_holdout_accuracy_on_synthetic():
    assert holdout_accuracy(seed=11) >= 0.9


def test_gateway_attaches_assess(tmp_path):
    from frame import seal
    from gateway import Gateway, Registry

    key = bytes(range(32))
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "node1_k1.key").write_text(key.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30}]}))
    gw = Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path,
                 assessor=Assessor.trained(seed=7))
    ev = gw.handle(seal(key, 1, 1, 1, "shelter_env", {"gas": True, "gas_rel": 90, "gas_alarm": True}), "sim")
    assert ev["assess"]["label"] == "real_event"
    line = json.loads((tmp_path / "node_events.jsonl").read_text().splitlines()[0])
    assert line["assess"] == ev["assess"]
