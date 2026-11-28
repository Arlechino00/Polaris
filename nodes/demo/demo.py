"""#19: run the Polaris "shelter goes unusable" demo, live from the kit or as a labelled replay.

    nodes/gateway/.venv/bin/python nodes/demo/demo.py live --port /dev/ttyACM0
    nodes/gateway/.venv/bin/python nodes/demo/demo.py replay          # kit unplugged: same on-screen result
    nodes/gateway/.venv/bin/python nodes/demo/demo.py replay --log    # also append a row to REHEARSALS.md

What it does:
  1. archives the previous run's event, escalation, decision and engine files (data/build/archive/<ts>);
     the simulator's counter (data/build/sim/) is kept, because resetting it would reuse nonces;
  2. starts the gateway (serial for the kit, UDP for the replay), the engine in --watch mode and,
     unless --no-ui, the officer console (ui/, http://127.0.0.1:5173);
  3. live: tells you when to press the detector's TEST button. replay: sends the scripted S1
     timeline with the replay key (node 1, key id 9, link "sim" = REPLAY), never the board's key;
  4. times trigger -> verified event -> escalation -> engine "S1 unusable", and prints the cues.
The officer then approves the evacuation in the console. Nothing here sends anything off the laptop.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
GW = REPO / "nodes" / "gateway"
BUILD = REPO / "data" / "build"
OUT = REPO / "data" / "out"
UI = REPO / "ui"
PY = sys.executable
REPLAY_KEY_ID = 9
SHELTER = "S1"

RUN_FILES = ["node_events.jsonl", "node_rejects.log", "escalations.jsonl", "officer_decisions.jsonl",
             "second_opinions.jsonl", "gateway_state.json"]
UI_RUN_FILES = ["decisions.jsonl", "escalation_decisions.jsonl"]

# Replay timeline (seconds after the trigger cue). Mirrors what the kit sends when the
# detector's TEST button is held: an alarm, then the 5 s alarm re-report that confirms it.
REPLAY = [
    (-6, "heartbeat", {"uptime_s": 600, "reset_reason": 1, "sensor_ok": 0x1F}),
    (-5, "shelter_status", {"space_left": 12, "capacity": 120}),
    (-4, "shelter_env", {"co_ppm": 4, "gas": False, "gas_rel": 3, "gas_alarm": False, "pm25": 12,
                         "temp_c": 10.5, "rh": 70, "presence": "moving"}),
    (0, "shelter_env", {"co_ppm": 6, "gas": True, "gas_rel": 74, "gas_alarm": True, "pm25": 14,
                        "temp_c": 10.6, "rh": 70, "presence": "still"}),
    (5, "shelter_env", {"co_ppm": 9, "gas": True, "gas_rel": 86, "gas_alarm": True, "pm25": 15,
                        "temp_c": 10.6, "rh": 71, "presence": "still"}),
]


def say(t0: float | None, msg: str) -> None:
    stamp = f"t+{time.monotonic() - t0:5.1f}s" if t0 is not None else "  setup "
    print(f"[demo {stamp}] {msg}", flush=True)


def archive(build: Path = BUILD, out: Path = OUT, ui_dir: Path = REPO / "data" / "ui") -> Path | None:
    """Move the last run's runtime files aside. Only plain files directly inside data/out and
    allow-listed run files in data/ui move: data/out/sample/ and persistent UI files
    (alert_ellipse.json, registry*.jsonl, overrides.jsonl) are never touched."""
    moves = [(build / f, "") for f in RUN_FILES if (build / f).exists()]
    if out.exists():
        moves += [(f, "out") for f in out.iterdir() if f.is_file()]
    moves += [(ui_dir / f, "ui") for f in UI_RUN_FILES if (ui_dir / f).exists()]
    if not moves:
        return None
    dest = build / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for f, sub in moves:
        (dest / sub).mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), dest / sub / f.name)
    return dest


def keys_dir() -> Path:
    return Path(os.environ.get("CASSINI_KEYS", Path.home() / ".config" / "cassini" / "keys"))


def ensure_replay_key() -> None:
    if not (keys_dir() / f"node1_k{REPLAY_KEY_ID}.key").exists():
        subprocess.run([PY, str(GW / "provision.py"), "--node-id", "1", "--key-id", str(REPLAY_KEY_ID)], check=True)


def start(cmd: list[str], log: Path, cwd: Path = REPO) -> subprocess.Popen:
    f = open(log, "w")
    env = dict(os.environ, PYTHONUNBUFFERED="1")  # logs readable while the demo runs
    return subprocess.Popen(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=env,
                            start_new_session=True)


def ts(e: dict) -> float:
    return datetime.fromisoformat(e["rx_ts"].replace("Z", "+00:00")).timestamp()


def read_events() -> list[dict]:
    p = BUILD / "node_events.jsonl"
    out = []
    if p.exists():
        for line in p.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def shelter_status() -> str | None:
    try:
        fc = json.loads((OUT / "places.geojson").read_text())
    except (OSError, json.JSONDecodeError):
        return None
    for f in fc.get("features", []):
        if f["properties"].get("id") == SHELTER:
            return f["properties"].get("status")
    return None


def wait_for(pred, timeout: float, every: float = 0.2):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = pred()
        if v:
            return v
        time.sleep(every)
    return None


def run(a) -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    old = archive() if not a.keep else None
    say(None, f"previous run archived to {old}" if old else "clean start")
    procs: list[subprocess.Popen] = []
    logs = BUILD / "demo-logs"
    logs.mkdir(exist_ok=True)
    try:
        if a.mode == "replay":
            ensure_replay_key()
            gw_cmd = [PY, str(GW / "gateway.py"), "--link", "sim"]
        else:
            gw_cmd = [PY, str(GW / "gateway.py"), "--link", "serial", "--port", a.port]
        procs.append(start(gw_cmd, logs / "gateway.log"))
        procs.append(start([PY, str(REPO / "engine" / "engine.py"), "--events", str(BUILD / "node_events.jsonl"),
                            "--out", str(OUT), "--watch"], logs / "engine.log"))
        if not a.no_ui and (UI / "node_modules").exists():
            procs.append(start(["npx", "vite", "--host", "127.0.0.1", "--port", "5173"], logs / "ui.log", cwd=UI))
            say(None, "officer console: http://127.0.0.1:5173")
        elif not a.no_ui:
            say(None, "officer console not started: run `cd ui && npm install` once (UI-1)")
        ready = wait_for(lambda: "gateway:" in (logs / "gateway.log").read_text() and "listening" in
                         (logs / "gateway.log").read_text() or "reading" in (logs / "gateway.log").read_text(), 30)
        if not ready:
            raise SystemExit(f"gateway did not start, see {logs / 'gateway.log'}")
        say(None, "gateway up (" + ("REPLAY over UDP" if a.mode == "replay" else f"LIVE HW on {a.port}") + ")")

        t0 = time.monotonic()
        if a.mode == "replay":
            sys.path.insert(0, str(GW))
            from sim_node import SimNode

            node = SimNode(1, REPLAY_KEY_ID, BUILD, keys_dir(), "127.0.0.1", 47110)
            # Pre-trigger frames go out immediately; the trigger is the first gas alarm.
            for at, mt, f in REPLAY:
                if at < 0:
                    node.send(mt, **f)
            time.sleep(1.0)
            t0, wall0 = time.monotonic(), time.time()
            say(t0, "TRIGGER (replay): S1 certified detector alarm")
            for at, mt, f in REPLAY:
                if at >= 0:
                    delay = t0 + at - time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
                    node.send(mt, **f)
        else:
            say(None, ">>> press and hold the gas detector's TEST button on the kit <<<")
            ev = wait_for(lambda: next((e for e in read_events() if e.get("gas_alarm")), None), a.timeout)
            if not ev:
                raise SystemExit("no gas alarm from the kit; switch to: demo.py replay")
            t0, wall0 = time.monotonic(), ts(ev)  # the trigger is the alarm frame itself
            say(t0, "TRIGGER (live): S1 certified detector alarm received")

        first = wait_for(lambda: next((e for e in read_events() if e.get("gas_alarm")), None), a.timeout)
        t_event = ts(first) - wall0 if first else None  # from the gateway's own receive time
        if first:
            s = first.get("assess", {})
            say(t0, f"verified event seq {first.get('seq')} via {first.get('link')}: {s.get('label')} "
                    f"sev {s.get('severity')}, {'; '.join(s.get('reasons', []))}")
            if first.get("esc_id"):
                say(t0, f"escalated to the officer: {first['esc_id']} (console: Decision waiting)")
        status = wait_for(lambda: shelter_status() == "unusable" and "unusable", a.timeout)
        t_unusable = time.monotonic() - t0
        if status:
            say(t0, f"engine: {SHELTER} UNUSABLE, new arrivals rerouted; evacuation request waits for Approve")
        else:
            say(t0, f"engine did not mark {SHELTER} unusable within {a.timeout}s; status {shelter_status()}")
        result = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": a.mode,
                  "event_s": round(max(t_event, 0.0), 2) if first else None,
                  "unusable_s": round(t_unusable, 1) if status else None, "ok": bool(first and status)}
        say(t0, f"result: {result}")
        if a.hold and result["ok"]:
            say(t0, "running; approve the evacuation in the console. Ctrl+C to stop.")
            signal.pause()
        return result
    except KeyboardInterrupt:
        return {"ok": False, "mode": a.mode, "interrupted": True}
    finally:
        for p in procs:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["live", "replay"])
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--no-ui", action="store_true")
    ap.add_argument("--keep", action="store_true", help="don't archive the previous run's files")
    ap.add_argument("--hold", action="store_true", help="keep everything running after the result")
    ap.add_argument("--log", action="store_true", help="append the result to nodes/demo/REHEARSALS.md")
    a = ap.parse_args()
    r = run(a)
    if a.log and r.get("ok") is not None:
        with open(HERE / "REHEARSALS.md", "a") as f:
            f.write(f"| {r.get('ts', '-')} | {r['mode']} | {r.get('event_s')} | {r.get('unusable_s')} | "
                    f"{'✅' if r.get('ok') else '❌'} | |\n")
    sys.exit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
