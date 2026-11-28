"""The firmware's C frame code (nodes/firmware/shelter_node/src) must produce frames this gateway opens."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from frame import open_frame, open_v2  # noqa: E402

HOSTTEST = Path(__file__).resolve().parents[2] / "firmware" / "hosttest"


@pytest.mark.skipif(shutil.which("cc") is None, reason="needs a C compiler")
def test_c_frames_open_in_python():
    subprocess.run([str(HOSTTEST / "build.sh")], check=True)
    out = subprocess.run([str(HOSTTEST / "hosttest")], check=True, capture_output=True, text=True).stdout.split()
    assert out[0] == "RFC8439" and out[1] == "OK"
    key = bytes(range(32))
    h, t, f = open_frame(key, bytes.fromhex(out[2]))
    assert (h.node_id, h.key_id, h.seq, t) == (1, 1, 0x01020304, "shelter_env")
    assert f == {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
                 "temp_c": -3.4, "rh": 75, "presence": "still"}
    h, t, f = open_frame(key, bytes.fromhex(out[3]))
    assert (h.seq, t, f) == (42, "heartbeat", {"uptime_s": 3600, "reset_reason": 1, "sensor_ok": 0x1F})
    h, t, f = open_frame(key, bytes.fromhex(out[4]))
    assert (t, f) == ("shelter_status", {"space_left": 0, "capacity": 120})
    assert out[5] == "overflow=0"


@pytest.mark.skipif(shutil.which("cc") is None, reason="needs a C compiler")
def test_c_v2_frames_open_in_python():
    """NODES-2: the C pseudonym (BLAKE2b, Monocypher) and padding match frame.py exactly."""
    subprocess.run([str(HOSTTEST / "build.sh")], check=True)
    out = subprocess.run([str(HOSTTEST / "hosttest")], check=True, capture_output=True, text=True).stdout.split()
    key = bytes(range(32))
    f = bytes.fromhex(out[6])
    assert len(f) == 47 and f[0] == 2
    h, t, fields = open_v2(key, 1, 1, 0x01020304, f)
    assert (t, fields) == ("shelter_env", {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
                                           "temp_c": -3.4, "rh": 75, "presence": "still"})
    from frame import seal
    assert f[:7] == seal(key, 1, 1, 0x01020304, "heartbeat", {})[:7]  # same pseudonym as Python's
    f = bytes.fromhex(out[7])
    assert len(f) == 47
    assert open_v2(key, 1, 1, 45, f)[1:] == ("shelter_status", {"capacity": 120, "gas": False})
    assert out[8] == "v2over=0"


@pytest.mark.skipif(shutil.which("cc") is None, reason="needs a C compiler")
def test_firmware_counter_never_reuses_or_sends_after_fault():
    """nodes/firmware/shelter_node/src/counter.c: reboots never reuse a seq; any NVS failure stops sending."""
    subprocess.run([str(HOSTTEST / "build.sh")], check=True)
    r = subprocess.run([str(HOSTTEST / "countertest")], capture_output=True, text=True, timeout=10)
    assert r.returncode == 0 and r.stdout.strip() == "COUNTER OK", r.stderr
