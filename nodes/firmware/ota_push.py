"""Build the shelter node with OTA=1 and push it over Wi-Fi (NODES-OTA-1).

The device must already run firmware with the canary-style OTA endpoint (POST /api/ota,
"Authorization: Bearer <token>"): the canary air-sensor firmware, or this node built with OTA=1.

    python3 nodes/firmware/ota_push.py --host canary-white.local --board kit-a [--token-file F] [--quiet 0|1]

--board names the physical board (any stable label you choose, written on the kit). Nonce safety:
an OTA update keeps NVS, so the frame counter carries on and the SAME key may be pushed to the SAME
board again. The same key on a different board would restart its counter and reuse nonces, so a key
already recorded in flashed.txt for another board (or for a USB flash, whose board is unknown) is
refused: provision a new --key-id. ALLOW_SAME_KEY=1 overrides, as in build.sh.

The token is read from --token-file (a file holding just the token, mode 600), else OTA_TOKEN in
~/.config/cassini/ota_secrets.h. The first push onto a canary board needs that board's own API token,
so pass it with --token-file. Nothing here prints the token.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRETS_DIR = Path(os.environ.get("CASSINI_SECRETS_DIR", Path.home() / ".config" / "cassini"))
LEDGER = SECRETS_DIR / "flashed.txt"


def define(path: Path, name: str) -> str | None:
    m = re.search(rf'^#define {name} +(?:"([^"]*)"|(\d+))', path.read_text(encoding="utf-8"), re.M)
    return None if not m else (m.group(1) if m.group(1) is not None else m.group(2))


def private(path: Path) -> Path:
    if path.stat().st_mode & 0o077:
        sys.exit(f"{path} is readable by others: chmod 600 {path}")
    return path


def ledger_check(entry: str, board: str) -> None:
    if not LEDGER.exists():
        return
    hits = [line for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.startswith(entry + " ")]
    other = [h for h in hits if f"board={board}" not in h.split()]
    if other and os.environ.get("ALLOW_SAME_KEY") != "1":
        sys.exit(f"refusing: {entry} was already flashed elsewhere ({other[-1]}). The same key on another board, "
                 f"or after an erase, reuses nonces. Provision a new --key-id (nodes/gateway/provision.py).")


def multipart(field: str, filename: str, data: bytes) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    head = (f"--{b}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    return head + data + f"\r\n--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}"


def wait_up(status_url: str, seconds: int = 90) -> None:
    """After a failed upload the node reboots (at most ~60 s); wait until it answers again."""
    end = time.time() + seconds
    time.sleep(3)
    while time.time() < end:
        try:
            urllib.request.urlopen(status_url, timeout=3).read()
            time.sleep(2)  # let BLE and Wi-Fi settle after boot
            return
        except Exception:  # noqa: BLE001 - not up yet
            time.sleep(2)
    sys.exit(f"{status_url} did not come back within {seconds} s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True, help="device address, e.g. canary-white.local or 10.0.0.5")
    ap.add_argument("--board", required=True, help="stable label of the physical board, e.g. kit-a")
    ap.add_argument("--token-file", type=Path, help="file holding the device's current API token")
    ap.add_argument("--quiet", choices=["0", "1"], default="0", help="QUIET profile of the new image (default 0, stage demo)")
    ap.add_argument("--bin", type=Path, help="push this already-built image instead of building")
    a = ap.parse_args()

    secrets = SECRETS_DIR / "node_secrets.h"
    ota_secrets = SECRETS_DIR / "ota_secrets.h"
    for p in (secrets, ota_secrets):
        if not p.exists():
            sys.exit(f"missing {p} (see nodes/firmware/README.md)")
        private(p)
    entry = f"node={define(secrets, 'NODE_ID')} key={define(secrets, 'NODE_KEY_ID')}"
    ledger_check(entry, a.board)

    token = private(a.token_file).read_text(encoding="utf-8").strip() if a.token_file else define(ota_secrets, "OTA_TOKEN")
    if not token or not 12 <= len(token) <= 64:
        sys.exit("the API token must be 12-64 characters")

    build = Path(os.environ.get("BUILD_PATH", Path.home() / ".cache" / "cassini-ota-build"))
    image = a.bin
    if image is None:
        env = {**os.environ, "OTA": "1", "QUIET": a.quiet, "BUILD_PATH": str(build)}
        subprocess.run(["sh", str(HERE / "build.sh")], env=env, check=True)  # compile only: no port
        image = build / "shelter_node.ino.bin"
    data = image.read_bytes()
    print(f"pushing {image.name} ({len(data)} B, QUIET={a.quiet}) as {entry} to {a.host} (board {a.board})")

    status = f"http://{a.host}/api/status"
    try:
        before = json.load(urllib.request.urlopen(status, timeout=10))
        print(f"device now runs {before.get('device', {}).get('name')} {before.get('device', {}).get('firmware')}")
    except Exception as e:  # noqa: BLE001 - a status read is only informative
        print(f"(status read failed: {e})")

    body, ctype = multipart("firmware", "shelter_node.bin", data)
    auth = {"Authorization": f"Bearer {token}"}
    attempts = 5
    for attempt in range(1, attempts + 1):
        # This firmware pauses BLE before the transfer (POST /api/ota/prepare) so Wi-Fi runs without
        # modem sleep; the canary firmware has no such endpoint (404) and needs none.
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://{a.host}/api/ota/prepare", data=b"", method="POST",
                                                          headers=auth), timeout=15).read()
            print("prepared: BLE paused on the node until it reboots")
            time.sleep(1.5)
        except urllib.error.HTTPError as e:
            if e.code != 404:
                sys.exit(f"prepare: HTTP {e.code}: {e.read().decode('utf-8', 'replace').strip()[:300]}")
        except (urllib.error.URLError, OSError) as e:
            sys.exit(f"prepare on {a.host} failed: {getattr(e, 'reason', e)}")
        req = urllib.request.Request(f"http://{a.host}/api/ota", data=body, method="POST",
                                     headers={**auth, "Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                print(f"HTTP {r.status}: {r.read().decode('utf-8', 'replace').strip()}")
            break
        except (urllib.error.URLError, OSError) as e:  # nothing recorded: the board may still run its old image
            # Retryable: a reset connection, or 500 ota_failed (the bootloader check rejected a damaged
            # transfer; the node reboots on its old image). 401 and other errors stop at once.
            text = e.read().decode("utf-8", "replace").strip()[:300] if isinstance(e, urllib.error.HTTPError) else str(getattr(e, "reason", e))
            if isinstance(e, urllib.error.HTTPError) and e.code != 500:
                sys.exit(f"HTTP {e.code}: {text}")
            if attempt == attempts:
                sys.exit(f"upload to {a.host} failed {attempts} times: {text}. Check /api/status.")
            print(f"attempt {attempt} failed ({text}); waiting for the node, then retry {attempt + 1}/{attempts}")
            wait_up(status)

    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(f"{entry} {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} ota={a.host} board={a.board}\n")
    print(f"recorded {entry} board={a.board} in {LEDGER}")


if __name__ == "__main__":
    main()
