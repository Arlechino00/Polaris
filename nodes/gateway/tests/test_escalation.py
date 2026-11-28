"""#15: escalation queue, officer decisions, and retraining on them."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assess import Assessor  # noqa: E402
from escalation import DECISIONS, EscalationQueue  # noqa: E402
from frame import seal  # noqa: E402
from gateway import Gateway, Registry  # noqa: E402
from learn import report  # noqa: E402

KEY = bytes(range(32))


@pytest.fixture
def gw(tmp_path):
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "node1_k1.key").write_text(KEY.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30}]}))
    q = EscalationQueue(tmp_path, ui_decisions=None)
    g = Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path,
                assessor=Assessor.trained(seed=7), escalations=q)
    return g, q, tmp_path


def send(g, seq, **fields):
    return g.handle(seal(KEY, 1, 1, seq, "shelter_env", fields), "sim")


def test_only_escalated_events_are_queued(gw):
    g, q, _ = gw
    send(g, 1, co_ppm=4, gas=False, gas_rel=3, pm25=10, temp_c=10.0, rh=60)            # normal
    ev = send(g, 2, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True, pm25=10, temp_c=10.0, rh=60)
    pending = q.pending()
    assert [p["id"] for p in pending] == ["S1-k1-2"] and ev["assess"]["escalate"]
    assert pending[0]["event"]["assess"]["label"] == "real_event"
    assert ev["esc_id"] == "S1-k1-2"  # consumers can tell the event awaits a decision


def test_decision_logged_with_time_and_overruled_assessment(gw):
    g, q, d = gw
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True, pm25=10, temp_c=10.0, rh=60)
    rec = q.decide("S1-k1-1", "fault", officer="ISU duty officer", note="detector tested by staff")
    assert rec["decision"] == "fault" and rec["final_label"] == "sensor_fault"
    assert rec["assess"]["label"] == "real_event" and rec["overruled"] is True
    assert rec["ts"].endswith("Z") and rec["officer"] == "ISU duty officer"
    assert q.pending() == []
    line = json.loads((d / "officer_decisions.jsonl").read_text().splitlines()[0])
    assert line == rec


def test_decisions_are_validated(gw):
    g, q, _ = gw
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    with pytest.raises(KeyError):
        q.decide("nope", "confirm", officer="x")
    with pytest.raises(ValueError):
        q.decide("S1-k1-1", "evacuate", officer="x")
    q.decide("S1-k1-1", "confirm", officer="x")
    with pytest.raises(ValueError):
        q.decide("S1-k1-1", "dismiss", officer="x")  # one decision per escalation
    assert set(DECISIONS) == {"confirm", "fault", "dismiss"}


def test_queue_survives_restart(gw):
    g, q, d = gw
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    assert [p["id"] for p in EscalationQueue(d, ui_decisions=None).pending()] == ["S1-k1-1"]


def test_retraining_on_officer_decisions_improves_held_out_pattern(tmp_path):
    r = report(n_officer=12, seed=7)
    # Damp basement: the PM sensor over-reads in humidity. The base model never saw it.
    assert r["pattern_before"] < 0.5 and r["pattern_after"] >= 0.9
    assert r["synthetic_after"] >= r["synthetic_before"] - 0.02  # no regression elsewhere


def test_gateway_trains_on_recorded_decisions(gw):
    g, q, d = gw
    a0 = Assessor.trained(seed=7)
    humid = dict(co_ppm=3, gas=False, gas_rel=4, pm25=260, temp_c=9.0, rh=96, presence="still")
    assert a0.fresh().assess({"type": "shelter_env", "node": "S1", "node_id": 1,
                              "rx_ts": "2026-11-29T10:00:00.000Z", **humid})["label"] != "sensor_fault"
    for seq in range(1, 9):
        send(g, seq, **{**humid, "pm25": 250 + 10 * seq, "rh": 90 + seq % 9})
    for p in q.pending():
        q.decide(p["id"], "fault", officer="ISU duty officer", note="steam, not smoke")
    a1 = Assessor.trained(seed=7, extra=q.training_data())
    assert "+officer-" in a1.version
    out = a1.fresh().assess({"type": "shelter_env", "node": "S1", "node_id": 1,
                             "rx_ts": "2026-11-29T11:00:00.000Z", **humid})
    assert out["label"] == "sensor_fault"


def test_officer_cli_round_trip(gw):
    import subprocess

    g, q, d = gw
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    cli = [sys.executable, str(Path(__file__).resolve().parent.parent / "officer.py"), "--build", str(d)]
    out = subprocess.run(cli + ["pending"], capture_output=True, text=True, check=True).stdout
    assert "S1-k1-1" in out and "real_event" in out
    subprocess.run(cli + ["decide", "S1-k1-1", "confirm", "--officer", "ISU duty officer"], check=True,
                   capture_output=True)
    assert "no pending" in subprocess.run(cli + ["pending"], capture_output=True, text=True).stdout


def test_ui_decisions_file_counts_and_blocks_double_decision(gw):
    """UI-1 writes its own file (one writer per file); both count as decided."""
    g, q, d = gw
    ui = EscalationQueue(d, ui_decisions=d / "ui" / "escalation_decisions.jsonl")
    g.escalations = ui
    ui.ui_decisions.parent.mkdir()
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    rec = {"id": "S1-k1-1", "decision": "confirm", "final_label": "real_event", "overruled": False,
           "assess": {}, "officer": "ISU duty officer", "note": "", "ts": "2026-11-29T10:05:00.000Z"}
    ui.ui_decisions.write_text(json.dumps(rec) + "\n")
    send(g, 2, co_ppm=70, gas=True, gas_rel=95, gas_alarm=True)  # decided in the UI: a new escalation
    assert [p["id"] for p in ui.pending()] == ["S1-k1-2"]
    with pytest.raises(ValueError):
        ui.decide("S1-k1-1", "fault", officer="CLI")  # already decided in the UI's file
    assert "S1-k1-1" in ui.decided() and ui.training_data()[1] == ["real_event"]


def test_half_written_line_is_skipped(gw):
    g, q, d = gw
    send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    with open(d / "escalations.jsonl", "a") as f:
        f.write('{"id": "trunc')  # a crash mid-write
    assert [p["id"] for p in q.pending()] == ["S1-k1-1"]


def test_assessor_crash_never_loses_the_event(gw):
    g, q, d = gw

    class Boom:
        last_features = None

        def assess(self, *a, **k):
            raise RuntimeError("sklearn edge case")

    g.assessor = Boom()
    ev = send(g, 1, co_ppm=4)
    assert ev["assess"]["label"] == "unknown" and ev["assess"]["escalate"] and ev["assess"]["source"] == "error"
    assert "RuntimeError" in ev["assess"]["reasons"][0]
    assert json.loads((d / "node_events.jsonl").read_text().splitlines()[-1])["seq"] == 1
    assert [p["id"] for p in q.pending()] == ["S1-k1-1"]  # a broken classifier costs an officer question


def test_repeat_alarm_updates_the_open_escalation(gw):
    """A second alarm from the same node, while the first is undecided, updates that card instead of adding one."""
    g, q, d = gw
    a = send(g, 1, co_ppm=60, gas=True, gas_rel=90, gas_alarm=True)
    b = send(g, 2, co_ppm=80, gas=True, gas_rel=95, gas_alarm=True)
    assert a["esc_id"] == b["esc_id"] == "S1-k1-1"
    (only,) = q.pending()
    assert only["event"]["seq"] == 2 and only["event"]["co_ppm"] == 80  # latest evidence
    q.decide("S1-k1-1", "confirm", officer="ISU duty officer")
    c = send(g, 3, co_ppm=90, gas=True, gas_rel=95, gas_alarm=True)
    assert c["esc_id"] == "S1-k1-3"  # decided: a new alarm opens a new escalation


def test_reasons_do_not_repeat_the_deciding_signal():
    from assess import Assessor

    a = Assessor.trained(seed=7).fresh()
    out = a.assess({"type": "shelter_env", "node": "S1", "node_id": 1, "rx_ts": "2026-11-29T10:00:00.000Z",
                    "co_ppm": 4, "gas": True, "gas_rel": 80, "gas_alarm": True})
    assert out["reasons"][0] == "certified gas detector tripped"
    assert " ".join(out["reasons"]).count("certified") == 1
    assert "also MQ-5" in out["reasons"]
