import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from frame import MAX_FRAME, FrameError, decode_payload, encode_payload, open_frame, seal  # noqa: E402
from gateway import Gateway, Registry  # noqa: E402

KEY = bytes(range(32))


def test_rfc8439_aead_vector():
    """RFC 8439 §2.8.2. The firmware (Monocypher) must reproduce the same bytes."""
    key = bytes(range(0x80, 0xA0))
    nonce = bytes.fromhex("070000004041424344454647")
    aad = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
    pt = (
        b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip "
        b"for the future, sunscreen would be it."
    )
    out = ChaCha20Poly1305(key).encrypt(nonce, pt, aad)
    assert out[:16].hex() == "d31a8d34648e60db7b86afbc53ef7ec2"
    assert out[-16:].hex() == "1ae10b594f09e26a7e902ecbd0600691"


def test_payload_roundtrip():
    fields = {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
              "temp_c": -3.4, "rh": 75, "presence": "still", "door": "locked", "power": "lost"}
    assert decode_payload(encode_payload("shelter_env", fields)) == ("shelter_env", fields)


def test_full_env_frame_fits_lora():
    fields = {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
              "temp_c": 11.4, "rh": 75, "presence": "still", "door": "open", "power": "ok"}
    assert len(seal(KEY, 1, 1, 1, "shelter_env", fields)) <= MAX_FRAME


def test_tamper_detected():
    frame = bytearray(seal(KEY, 1, 1, 5, "shelter_status", {"space_left": 3}, version=1))
    frame[-20] ^= 1
    with pytest.raises(FrameError) as e:
        open_frame(KEY, bytes(frame))
    assert e.value.reason == "bad_tag"


def test_header_is_authenticated():
    frame = bytearray(seal(KEY, 1, 1, 5, "shelter_status", {"space_left": 3}, version=1))
    frame[7] ^= 1  # flip a seq bit: nonce and AAD both change
    with pytest.raises(FrameError):
        open_frame(KEY, bytes(frame))


@pytest.fixture
def env(tmp_path):
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "node1_k1.key").write_text(KEY.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 10}]}))
    t = [0.0]
    clock = lambda: t[0]  # noqa: E731

    def make():
        return Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path, clock=clock)

    return tmp_path, make, t


def lines(p: Path):
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_verified_event_written(env):
    d, make, _ = env
    gw = make()
    ev = gw.handle(seal(KEY, 1, 1, 1, "shelter_env", {"gas_alarm": True, "co_ppm": 40}), "sim")
    assert ev["type"] == "shelter_env" and ev["gas_alarm"] is True and ev["auth"] == "ok"
    assert "water" not in ev  # missing field = not sensed, never false
    assert lines(d / "node_events.jsonl") == [ev]


def test_replay_rejected_and_survives_restart(env):
    d, make, _ = env
    f = seal(KEY, 1, 1, 7, "shelter_status", {"space_left": 9})
    assert make().handle(f, "sim")
    gw2 = make()  # gateway restart: state reloaded from disk
    assert gw2.handle(f, "sim") is None
    (d / "gateway_state.json").unlink()  # state lost: rebuilt from the event log
    assert make().handle(f, "sim") is None
    reasons = [r["reason"] for r in lines(d / "node_rejects.log")]
    assert reasons == ["replay", "replay"]
    assert len(lines(d / "node_events.jsonl")) == 1


def test_out_of_order_within_window_accepted_once(env):
    _, make, _ = env
    gw = make()
    assert gw.handle(seal(KEY, 1, 1, 10, "heartbeat", {}), "sim")
    assert gw.handle(seal(KEY, 1, 1, 8, "heartbeat", {}), "sim")
    assert gw.handle(seal(KEY, 1, 1, 8, "heartbeat", {}), "sim") is None


def test_unknown_key_and_node_rejected(env):
    """Version 1 (legacy) frames name their node and key in clear; version 2 is in test_quiet.py."""
    d, make, _ = env
    gw = make()
    assert gw.handle(seal(KEY, 1, 2, 1, "heartbeat", {}, version=1), "sim") is None
    assert gw.handle(seal(KEY, 9, 1, 1, "heartbeat", {}, version=1), "sim") is None
    assert gw.handle(seal(bytes(32), 1, 1, 1, "heartbeat", {}, version=1), "sim") is None  # wrong key
    assert [r["reason"] for r in lines(d / "node_rejects.log")] == ["unknown_key", "unknown_node", "bad_tag"]
    assert not (d / "node_events.jsonl").exists()


def test_silence_then_back(env):
    d, make, t = env
    gw = make()
    gw.handle(seal(KEY, 1, 1, 1, "heartbeat", {}), "sim")
    t[0] = 29
    assert gw.check_liveness() == []
    t[0] = 31  # > 3 heartbeats of 10 s
    (silent,) = gw.check_liveness()
    assert silent["type"] == "node_silent" and silent["node"] == "S1"
    assert gw.check_liveness() == []  # emitted once
    t[0] = 40
    gw.handle(seal(KEY, 1, 1, 2, "heartbeat", {}), "sim")
    evs = lines(d / "node_events.jsonl")
    assert [e["type"] for e in evs] == ["heartbeat", "node_silent", "node_back", "heartbeat"]
    assert evs[2]["last_rx_ts"] == evs[0]["rx_ts"] and evs[2]["silent_s"] == 40


def test_node_never_heard_is_flagged_silent(env):
    _, make, t = env
    gw = make()
    t[0] = 31
    (silent,) = gw.check_liveness()
    assert silent["type"] == "node_silent" and silent["last_rx_ts"] is None


def test_provision_refuses_repo_and_sets_0600(tmp_path, monkeypatch):
    import provision
    from gateway import REPO

    with pytest.raises(SystemExit):
        provision.write_secret(REPO / "oops.key", "x", force=False)
    p = tmp_path / "k" / "a.key"
    provision.write_secret(p, "secret", force=False)
    assert p.read_text() == "secret" and (p.stat().st_mode & 0o777) == 0o600
    with pytest.raises(SystemExit):
        provision.write_secret(p, "again", force=False)


def test_committed_sample_is_current_and_well_formed(tmp_path):
    """data/node_events.sample.jsonl is consumed by ENGINE-1/ROUTE-1/UI-1: keep it valid."""
    from gateway import REPO

    events = [json.loads(x) for x in (REPO / "data" / "node_events.sample.jsonl").read_text().splitlines()]
    types = {e["type"] for e in events}
    assert {"shelter_env", "shelter_status", "road_blocked", "passage_confirmed",
            "gnss_interference", "node_silent", "node_back", "heartbeat"} <= types
    for e in events:
        assert e["auth"] in ("ok", "gateway") and e["rx_ts"].endswith("Z")
        if e["type"] in ("road_blocked", "passage_confirmed"):
            assert {"u", "v", "key", "coords"} <= set(e["edge"]) and len(e["edge"]["coords"]) >= 2  # #18
    assert [e["node"] for e in events if e["type"] == "node_silent"] == ["R7"]
    assert [e["rx_ts"] for e in events] == sorted(e["rx_ts"] for e in events)


def test_sim_node_refuses_a_key_flashed_on_hardware(tmp_path):
    """A simulated node must never seal with a key a real board uses: its counter would reuse nonces."""
    from sim_node import SimNode

    keys = tmp_path / "keys"
    keys.mkdir()
    (keys / "node1_k1.key").write_text(KEY.hex())
    (keys / "node1_k9.key").write_text(bytes(range(1, 33)).hex())
    (tmp_path / "flashed.txt").write_text("node=1 key=1 2026-11-28T13:45:00Z port=/dev/ttyACM0\n")
    with pytest.raises(SystemExit) as e:
        SimNode(1, 1, tmp_path / "build", keys, "127.0.0.1", 47110, ledger=tmp_path / "flashed.txt")
    assert "flashed on hardware" in str(e.value)
    SimNode(1, 9, tmp_path / "build", keys, "127.0.0.1", 47110, ledger=tmp_path / "flashed.txt")  # replay key: fine
