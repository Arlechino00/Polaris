"""#16 mesh simulator: LoRa airtime, EU868 duty cycle, flooding vs quiet mesh, liveness."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meshsim import DutyCycle, Scenario, airtime_ms, run  # noqa: E402


def test_airtime_matches_semtech_formula():
    # 32 B, SF9/125 kHz, CR4/5, 8-symbol preamble, explicit header, CRC: 246.8 ms
    # (computed independently by both teams on the board).
    assert airtime_ms(32, sf=9) == pytest.approx(246.8, abs=0.1)
    assert airtime_ms(51, sf=12) > airtime_ms(51, sf=9) > airtime_ms(51, sf=7)


def test_duty_cycle_rolling_hour():
    dc = DutyCycle(limit=0.01)  # 1%: 36 s of airtime per rolling hour
    t = 0.0
    sent = 0
    while dc.allow(t, 247.0):
        dc.record(t, 247.0)
        sent += 1
        t += 1.0
    assert sent == 145  # 36,000 ms / 247 ms
    assert not dc.allow(t, 247.0)
    assert dc.allow(t + 3600.0, 247.0)  # budget frees up as the hour rolls


@pytest.fixture(scope="module")
def results():
    return {m: run(Scenario.galati(mode=m, hours=3, seed=3)) for m in ("quiet", "flood")}


def test_report_has_required_metrics(results):
    r = results["quiet"]
    for k in ("delivery_ratio", "latency_p50_s", "latency_p95_s", "tx_per_message", "airtime_ms_per_message",
              "duty_cycle_peak", "silence_detect_s", "false_silence_rate", "medpoint", "baseline_beacon"):
        assert k in r
    assert 0 <= r["delivery_ratio"] <= 1 and r["latency_p95_s"] >= r["latency_p50_s"]
    assert all(0 <= v <= 1 for v in r["duty_cycle_peak"].values())


def test_quiet_mesh_costs_less_airtime_than_flooding(results):
    assert results["quiet"]["airtime_ms_per_message"] < results["flood"]["airtime_ms_per_message"]
    assert results["quiet"]["delivery_ratio"] >= 0.9


def test_no_node_exceeds_its_duty_cycle(results):
    for m in results.values():
        for node, peak in m["duty_cycle_peak"].items():
            assert peak <= m["duty_limit"][node] + 1e-9


def test_dead_node_detected_and_alive_nodes_rarely_flagged(results):
    r = results["quiet"]
    assert r["silence_detect_s"] is not None and r["silence_detect_s"] <= 4 * r["heartbeat_s"]["route"]
    assert r["false_silence_rate"] < 0.05


def test_medpoint_emits_far_less_than_a_beacon(results):
    r = results["quiet"]
    assert r["medpoint"]["tx_per_hour"] < r["baseline_beacon"]["tx_per_hour"]
    assert r["medpoint"]["relays"] == 0  # in quiet mode a medical point never repeats others' traffic
    assert results["flood"]["medpoint"]["relays"] > 0  # in flood mode everyone repeats, exposing M1


def test_ew_noise_hurts_delivery():
    clean = run(Scenario.galati(mode="quiet", hours=2, seed=5))
    noisy = run(Scenario.galati(mode="quiet", hours=2, seed=5, ew_noise_db=15))
    assert noisy["delivery_ratio"] < clean["delivery_ratio"]


def test_feeds_gateway(tmp_path):
    out = tmp_path / "events.jsonl"
    run(Scenario.galati(mode="quiet", hours=1, seed=3), gateway_events=out)
    events = [json.loads(x) for x in out.read_text().splitlines()]
    assert events and all(e.get("link") == "meshsim" for e in events if e["auth"] == "ok")
    assert {"heartbeat", "shelter_env"} <= {e["type"] for e in events}
