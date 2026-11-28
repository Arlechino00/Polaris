"""NODES-2 quiet profile, gateway side: version-2 frames hide the node and its counter,
all have one length, and the gateway still finds, verifies and replay-checks them."""
import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pseudonyms  # noqa: E402
from frame import (FRAME_V2, PLAIN_V2, FrameError, Header, encode_payload, nonce_for,  # noqa: E402
                   open_v2, pid_key, pseudonym, seal)
from gateway import Gateway, Registry  # noqa: E402

KEY = bytes(range(32))
KEY2 = bytes(range(32, 64))


@pytest.fixture
def env(tmp_path):
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "node1_k1.key").write_text(KEY.hex())
    (tmp_path / "keys" / "node2_k1.key").write_text(KEY2.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30},
                                           {"node_id": 2, "name": "S2", "kind": "shelter", "heartbeat_s": 30}]}))
    t = [0.0]

    def make():
        return Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path, clock=lambda: t[0])

    return tmp_path, make, t


def rejects(d: Path):
    p = d / "node_rejects.log"
    return [json.loads(x)["reason"] for x in p.read_text().splitlines()] if p.exists() else []


FULL_ENV = {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
            "temp_c": 11.4, "rh": 75, "presence": "still", "door": "open", "power": "ok"}


def test_every_frame_has_one_length():
    sizes = {len(seal(KEY, 1, 1, 1, "heartbeat", {})),
             len(seal(KEY, 1, 1, 2, "shelter_status", {"space_left": 3, "capacity": 120})),
             len(seal(KEY, 1, 1, 3, "shelter_env", FULL_ENV)),
             len(seal(KEY, 1, 1, 4, "heartbeat", {"uptime_s": 1, "reset_reason": 1, "sensor_ok": 31, "batt_mv": 3700, "batt_pct": 80}))}
    assert sizes == {FRAME_V2} == {47}


def test_nothing_in_clear_identifies_node_or_counter():
    a = seal(KEY, 1, 1, 0x01020304, "heartbeat", {})
    b = seal(KEY, 1, 1, 0x01020305, "heartbeat", {})
    assert a[0] == b[0] == 2
    assert a[1:7] != b[1:7]  # consecutive frames: unrelated-looking pseudonyms
    for f in (a, b):
        assert bytes.fromhex("01020304") not in f and bytes.fromhex("0001") not in f[:7]
    # two nodes with the same seq: different pseudonyms
    assert seal(KEY2, 2, 1, 7, "heartbeat", {})[1:7] != seal(KEY, 1, 1, 7, "heartbeat", {})[1:7]


def test_trailing_zero_value_is_not_padding():
    f = seal(KEY, 1, 1, 9, "shelter_env", {"co_ppm": 3, "gas": False})  # last value byte is 0x00
    assert open_v2(KEY, 1, 1, 9, f)[2] == {"co_ppm": 3, "gas": False}


def test_nonzero_padding_rejected():
    plain = encode_payload("heartbeat", {}) + b"\x00\x01" + bytes(PLAIN_V2 - 3)
    aad = bytes([2]) + pseudonym(pid_key(KEY), 5)
    f = aad + ChaCha20Poly1305(KEY).encrypt(nonce_for(Header(2, 1, 1, 5)), plain, aad)
    with pytest.raises(FrameError) as e:
        open_v2(KEY, 1, 1, 5, f)
    assert e.value.reason == "bad_padding"


def test_gateway_finds_node_and_rejects_replay(env):
    d, make, _ = env
    gw = make()
    f1 = seal(KEY, 1, 1, 1, "shelter_env", {"gas_alarm": True})
    f2 = seal(KEY2, 2, 1, 1, "heartbeat", {})
    e1, e2 = gw.handle(f1, "sim"), gw.handle(f2, "sim")
    assert (e1["node"], e1["seq"], e1["gas_alarm"]) == ("S1", 1, True)
    assert (e2["node"], e2["seq"]) == ("S2", 1)
    assert gw.handle(f1, "sim") is None
    assert make().handle(f1, "sim") is None  # after a restart too
    assert rejects(d) == ["replay", "replay"]


def test_out_of_order_within_window(env):
    _, make, _ = env
    gw = make()
    assert gw.handle(seal(KEY, 1, 1, 10, "heartbeat", {}), "sim")
    assert gw.handle(seal(KEY, 1, 1, 8, "heartbeat", {}), "sim")
    assert gw.handle(seal(KEY, 1, 1, 8, "heartbeat", {}), "sim") is None


def test_long_run_keeps_finding_frames(env):
    _, make, _ = env
    gw = make()
    for seq in range(1, 2000, 3):
        assert gw.handle(seal(KEY, 1, 1, seq, "heartbeat", {}), "sim"), seq


def test_reboot_jump_and_deep_scan(env):
    d, make, t = env
    gw = make()
    assert gw.handle(seal(KEY, 1, 1, 1, "heartbeat", {}), "sim")
    assert gw.handle(seal(KEY, 1, 1, 1 + 256, "heartbeat", {}), "sim")  # one reboot: inside the table
    assert gw.handle(seal(KEY, 1, 1, 9000, "heartbeat", {}), "sim")      # far jump: found by the deep scan
    assert gw.handle(seal(KEY, 1, 1, 9001, "heartbeat", {}), "sim")      # and the table follows
    assert gw.handle(bytes([2]) + bytes(46), "sim") is None             # garbage: deep scan rate-limited...
    t[0] += 1
    assert gw.handle(bytes([2]) + b"\x11" * 46, "sim") is None
    assert rejects(d) == ["unknown_pseudonym", "unknown_pseudonym"]


def test_tampered_or_wrong_key_rejected(env):
    d, make, t = env
    gw = make()
    f = bytearray(seal(KEY, 1, 1, 3, "heartbeat", {}))
    f[3] ^= 1  # pseudonym bit
    assert gw.handle(bytes(f), "sim") is None
    t[0] += pseudonyms.SCAN_EVERY_S
    f = bytearray(seal(KEY, 1, 1, 4, "heartbeat", {}))
    f[-1] ^= 1  # tag bit: pseudonym found, AEAD refuses
    assert gw.handle(bytes(f), "sim") is None
    t[0] += pseudonyms.SCAN_EVERY_S
    assert gw.handle(seal(bytes(32), 1, 1, 5, "heartbeat", {}), "sim") is None
    assert rejects(d) == ["unknown_pseudonym", "bad_tag", "unknown_pseudonym"]


def test_key_added_after_start(env):
    d, make, _ = env
    gw = make()
    k9 = bytes([9]) * 32
    (d / "keys" / "node1_k9.key").write_text(k9.hex())
    ev = gw.handle(seal(k9, 1, 9, 1, "heartbeat", {}), "sim")
    assert ev and ev["key_id"] == 9


def test_legacy_v1_still_accepted(env, capsys):
    _, make, _ = env
    gw = make()
    assert gw.handle(seal(KEY, 1, 1, 1, "heartbeat", {}, version=1), "sim")
    assert gw.handle(seal(KEY, 1, 1, 2, "heartbeat", {}, version=1), "sim")
    assert capsys.readouterr().err.count("version-1 frames") == 1


def test_event_fields_unchanged_between_versions(env):
    """IFACE-2 consumers see the same event whichever frame version carried it."""
    _, make, _ = env
    v1 = make().handle(seal(KEY, 1, 1, 50, "shelter_env", FULL_ENV, version=1), "sim")
    v2 = make().handle(seal(KEY, 1, 1, 51, "shelter_env", FULL_ENV), "sim")
    strip = lambda e: {k: v for k, v in e.items() if k not in ("seq", "rx_ts", "assess", "esc_id")}  # noqa: E731
    assert strip(v1) == strip(v2)
