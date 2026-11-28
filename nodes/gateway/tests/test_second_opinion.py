"""#14: VAKYN as a second opinion on escalated events, an SVM stand-in when it's unavailable."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assess import Assessor, features  # noqa: E402
from second_opinion import ALLOWED_FIELDS, QUESTIONS, SecondOpinion, SvmStandIn, VakynClient, build_state  # noqa: E402

ENV = {"v": 1, "node": "S1", "node_id": 1, "key_id": 1, "type": "shelter_env", "rx_ts": "2026-11-29T10:02:00.000Z",
       "co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22, "temp_c": 11.4, "rh": 75,
       "presence": "still", "seq": 9, "auth": "ok", "link": "sim"}
FORBIDDEN = {"edge", "edge_ref", "space_left", "capacity", "lat", "lon", "x", "y", "position", "address", "esc_id",
             "node_id", "key_id", "seq"}


@pytest.fixture(scope="module")
def standin():
    return SvmStandIn.trained(seed=7)


def test_state_is_allow_listed():
    poisoned = {**ENV, "edge": {"u": 1, "v": 2, "key": 0}, "space_left": 3, "capacity": 120, "lat": 45.43,
                "lon": 28.04, "address": "Str. X 1", "assess": {"label": "real_event"}}
    state = build_state(poisoned)
    assert set(state) <= ALLOWED_FIELDS
    assert not (FORBIDDEN | {"assess"}) & set(state)
    assert state["type"] == "shelter_env" and state["co_ppm"] == 61


def test_capacity_and_medical_events_are_never_sent():
    assert build_state({**ENV, "type": "shelter_status", "space_left": 0, "capacity": 120}) is None
    assert build_state({**ENV, "type": "medpoint_status", "space_left": 3}) is None


def test_questions_use_vakyn_schema():
    assert QUESTIONS["event"]["type"] == "choice" and set(QUESTIONS["event"]["criteria"]) == {
        "real_event", "sensor_fault", "normal"}
    assert QUESTIONS["severity"]["type"] == "score" and len(QUESTIONS["severity"]["criteria"]) == 5
    assert QUESTIONS["needs_human"]["type"] == "noul"


class FakeVakyn(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeVakyn.seen.append((self.path, self.headers.get("Authorization"), body))
        resp = {"model": "vakyn-max", "usage": {"input_tokens": 120, "output_tokens": 0}, "answers": {
            "event": {"type": "choice", "choice": "real_event", "confidence": 0.91,
                      "probabilities": {"real_event": 0.93, "sensor_fault": 0.05, "normal": 0.02}, "stats": {}},
            "severity": {"type": "score", "score": 3.8, "confidence": 0.8, "legend": {}, "probabilities": {}, "stats": {}},
            "needs_human": {"type": "noul", "noul": 0.97, "stats": {}}}}
        data = json.dumps(resp).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("x-vakyn-request-id", "req_test_1")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


@pytest.fixture
def fake_vakyn():
    srv = HTTPServer(("127.0.0.1", 0), FakeVakyn)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    FakeVakyn.seen = []
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def local_view(ev):
    a = Assessor.trained(seed=7).fresh()
    out = a.assess(ev)
    return out, a.last_features


def test_vakyn_answer_logged_side_by_side(tmp_path, fake_vakyn, standin):
    so = SecondOpinion(tmp_path, vakyn=VakynClient("vk_test", base_url=fake_vakyn), standin=standin)
    local, feats = local_view(ENV)
    rec = so.ask({**ENV, "esc_id": "S1-k1-9", "assess": local}, feats)
    path, auth, body = FakeVakyn.seen[0]
    assert path == "/v1/systemone" and auth == "Bearer vk_test"
    assert set(body) == {"model", "state", "questions"} and set(body["state"]) <= ALLOWED_FIELDS
    assert rec["second"]["source"] == "vakyn" and rec["second"]["label"] == "real_event"
    assert rec["second"]["conf"] == 0.91 and rec["second"]["severity"] == 5 and rec["second"]["request_id"] == "req_test_1"
    assert rec["local"]["label"] == local["label"] and rec["agree"] is True and rec["sent_state"] == body["state"]
    assert rec["vakyn_ok"] is True
    assert json.loads((tmp_path / "second_opinions.jsonl").read_text()) == rec


def test_network_off_falls_back_to_svm_and_says_so(tmp_path, standin):
    so = SecondOpinion(tmp_path, vakyn=VakynClient("vk_test", base_url="http://127.0.0.1:9", timeout=1), standin=standin)
    local, feats = local_view(ENV)
    rec = so.ask({**ENV, "esc_id": "S1-k1-9", "assess": local}, feats)
    assert rec["second"]["source"] == "standin-svm" and "vakyn unreachable" in rec["second"]["fallback_reason"]
    assert rec["second"]["independent"] is False and rec["agree"] is None
    assert rec["sent_state"] == build_state(ENV)  # audit records the attempted payload even on failure
    assert rec["vakyn_ok"] is False and "vakyn unreachable" in rec["vakyn_error"]


def test_no_key_uses_svm(tmp_path, standin):
    so = SecondOpinion(tmp_path, vakyn=None, standin=standin)
    local, feats = local_view(ENV)
    rec = so.ask({**ENV, "esc_id": "S1-k1-9", "assess": local}, feats)
    assert rec["second"]["source"] == "standin-svm" and rec["second"]["fallback_reason"] == "no VAKYN_API_KEY"
    assert rec["second"]["severity_source"] == "rule"
    assert rec["second"]["independent"] is False and rec["agree"] is None
    assert rec["sent_state"] is None and "vakyn_ok" not in rec


def test_svm_is_a_different_model_with_calibrated_confidence(standin):
    from assess import synth

    X, y = synth(800, 1234)
    assert standin.model.score(X, y) >= 0.9
    p = standin.ask(features(ENV, None))
    assert p["label"] in ("real_event", "sensor_fault", "normal") and 0 <= p["conf"] <= 1


def test_gateway_asks_on_escalated_events_only(tmp_path, standin):
    from escalation import EscalationQueue
    from frame import seal
    from gateway import Gateway, Registry

    key = bytes(range(32))
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "node1_k1.key").write_text(key.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30}]}))
    so = SecondOpinion(tmp_path, vakyn=None, standin=standin, background=False)
    gw = Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path,
                 assessor=Assessor.trained(seed=7), escalations=EscalationQueue(tmp_path, ui_decisions=None), second_opinion=so)
    gw.handle(seal(key, 1, 1, 1, "heartbeat", {"uptime_s": 5}), "sim")
    gw.handle(seal(key, 1, 1, 2, "shelter_env", {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True}), "sim")
    recs = [json.loads(x) for x in (tmp_path / "second_opinions.jsonl").read_text().splitlines()]
    assert [r["id"] for r in recs] == ["S1-k1-2"]
