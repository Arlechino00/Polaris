"""SITE-2-NODES: SIMULATED drone-placed ground sensor flow through the real gateway.

Demonstrates a drone emplacing a quiet-profile (frame v2, 47 B) sensor node at a
candidate medical-tent or shelter site (e.g. C-001) before staff move in. Every frame is
sealed with ChaCha20-Poly1305 (v2 pseudonym) and verified by the real Gateway + replay
guard, producing IFACE-2 events with `deployed_by: "drone"` and `site: <site_id>`, plus
a `site_recon_requests.jsonl` entry if a hazard is detected.

SIMULATED only: no physical drone hardware exists at the hackathon.
"""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "nodes" / "gateway"))

from assess import Assessor  # noqa: E402
from frame import seal_v2  # noqa: E402
from gateway import Gateway, Registry, utc_now  # noqa: E402
from recon import SiteReconTrigger  # noqa: E402


def simulate_drone_drop(
    site_id: str = "C-001",
    lon: float = 28.045,
    lat: float = 45.438,
    hazard: bool = False,
    out_dir: Path | None = None,
) -> dict:
    """Run a SIMULATED drone-emplaced node drop through the real v2 gateway path."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        build = out_dir if out_dir is not None else (root / "build")
        build.mkdir(parents=True, exist_ok=True)
        keys = root / "keys"
        keys.mkdir()
        key = secrets.token_bytes(32)
        node_id, key_id = 91, 9
        (keys / f"node{node_id}_k{key_id}.key").write_text(key.hex())

        deployed_ts = utc_now()
        nodes_path = root / "nodes.json"
        nodes_path.write_text(json.dumps({
            "nodes": [{
                "node_id": node_id,
                "name": f"D-{site_id}",
                "kind": "medpoint",
                "heartbeat_s": 30,
                "deployed_by": "drone",
                "deployed_ts": deployed_ts,
                "site": site_id,
                "lon": lon,
                "lat": lat,
            }]
        }))
        gw = Gateway(
            Registry(nodes_path, keys, root / "none.json"),
            build,
            assessor=Assessor.trained(seed=7),
            recon=SiteReconTrigger(build),
        )

        frames = [
            seal_v2(key, node_id, key_id, 1, "heartbeat", {"uptime_s": 12, "reset_reason": 1, "sensor_ok": 0x1F}),
            seal_v2(key, node_id, key_id, 2, "shelter_env", {
                "co_ppm": 65 if hazard else 3,
                "gas": hazard,
                "gas_rel": 82 if hazard else 4,
                "gas_alarm": hazard,
                "pm25": 18,
                "temp_c": 11.0,
                "rh": 68,
            }),
        ]
        events = [gw.handle(f, "sim") for f in frames]
        recon_path = build / "site_recon_requests.jsonl"
        recons = [json.loads(x) for x in recon_path.read_text().splitlines()] if recon_path.exists() else []
        return {
            "label": "SIMULATED",
            "site_id": site_id,
            "frame_bytes": [len(f) for f in frames],
            "events": events,
            "recon_requests": recons,
        }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="C-001")
    ap.add_argument("--lon", type=float, default=28.045)
    ap.add_argument("--lat", type=float, default=45.438)
    ap.add_argument("--hazard", action="store_true", help="simulate a gas/CO hazard at the dropped site")
    a = ap.parse_args()
    print(json.dumps(simulate_drone_drop(a.site, a.lon, a.lat, a.hazard), indent=2))


if __name__ == "__main__":
    main()
