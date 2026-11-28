# NODES-1 gateway

Receives encrypted frames from shelter and route nodes, verifies them, and writes IFACE-2 events for routing and the engine.

```
node (ESP32 | sim_node.py) --BLE / USB serial / UDP sim--> gateway.py
    verified  -> data/build/node_events.jsonl   (append-only, one JSON object per line)
    rejected  -> data/build/node_rejects.log    (bad tag, replay, unknown node/key, malformed)
    liveness  -> node_silent / node_back events in node_events.jsonl
```

## Run

Python 3.12+.

```sh
cd nodes/gateway
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
.venv/bin/python -m pytest -q tests                       # RFC 8439 vector, tamper, replay, liveness

.venv/bin/python provision.py --node-id 1 --key-id 1     # key -> $CASSINI_KEYS (default ~/.config/cassini/keys)
.venv/bin/python gateway.py --link sim                   # terminal 1
.venv/bin/python sim_node.py --node-id 1 scenario        # terminal 2: shelter fills up, gas alarm, full
.venv/bin/python sim_node.py send shelter_env gas_alarm=true co_ppm=42

.venv/bin/python gateway.py --link serial --port /dev/ttyACM0   # real node over USB (lines "F1:<hex>")
.venv/bin/python gateway.py --link ble                          # real node over BLE notify
```

Keys never live in the repo. Set `CASSINI_KEYS` to move them. Bump `--key-id` on every re-provision.

## Frame (sized for one LoRa EU868 payload, <= 51 B)

| Part | Bytes | Notes |
|---|---|---|
| `ver` | 1 | `1` |
| `node_id` | 2 | big-endian |
| `key_id` | 1 | which provisioned key sealed it |
| `seq` | 4 | per-node counter, persisted on the node |
| ciphertext | n | `msg_type` (1 B) + TLV fields, see `frame.py` |
| tag | 16 | ChaCha20-Poly1305 (RFC 8439) |

- The header (first 8 B) is the AAD.
- The nonce is derived and never sent: `node_id | key_id | 0x00 | 0x00000000 | seq`.
- Replay protection is a 64-frame window per node and key. It's saved after every frame and rebuilt from the event log if the state file is lost.
- Frames carry no coordinates. A route node sends a segment number (`edge_ref`), and `edge_map.json` maps it to an OSM edge.

Measured sizes: `shelter_status` 31 B, full `shelter_env` 42 B, `heartbeat` 28–32 B.

## Events (IFACE-2)

Sample: [`data/node_events.sample.jsonl`](../../data/node_events.sample.jsonl), regenerated through the real gateway path by `make_sample.py`. It's `SCENARIO` data:
- **S1 shelter node:** it fills up, CO and gas rise, the certified detector trips, and it ends full.
- **R7 route node:** it reports a blocked segment (`road_blocked`), GNSS interference and a confirmed passage, then goes silent (`node_silent`) and comes back (`node_back`).

Route segments map to **placeholder** OSM edges (`u`/`v` 9000xx) until ROUTE-1's graph exists (#18). `gnss_interference` carries no edge: it applies to the reporting node's segments (`R7:*` in `edge_map.json`).

```json
{"v":1,"node":"S1","node_id":1,"key_id":1,"type":"shelter_env","co_ppm":61,"gas":true,"gas_rel":88,"gas_alarm":true,
 "pm25":22,"temp_c":11.4,"rh":75,"rx_ts":"2026-11-29T10:02:00.000Z","seq":6,"auth":"ok","link":"sim"}
{"v":1,"node":"S1","node_id":1,"type":"node_silent","last_rx_ts":"2026-11-29T10:03:00.000Z","silent_s":95.0,
 "rx_ts":"2026-11-29T10:04:35.000Z","auth":"gateway"}
```

- **Types:** `heartbeat`, `shelter_status` (`space_left` is absolute, `capacity`), `shelter_env`, `road_blocked`, `debris`, `passage_confirmed`, `medpoint_status`, `route_verdict` (`verdict`, `conf`), `gnss_interference`, plus the gateway's own `node_silent` and `node_back`.
- **`shelter_env` fields, all optional:** `co_ppm`, `co2_ppm`, `gas`, `gas_rel`, `gas_alarm`, `smoke`, `pm25`, `temp_c`, `rh`, `water`, `door` (`open`/`locked`), `power` (`ok`/`lost`), `presence` (`none`/`moving`/`still`/`moving_still`).
- **A missing field means not sensed, never zero or false.**
- **MQ readings are `gas` / `gas_rel` only, never ppm.** `co_ppm` comes from the electrochemical ZE03-CO.
- `heartbeat` carries `uptime_s`, `reset_reason` (esp_reset_reason_t) and `sensor_ok` (bitmask, see `nodes/firmware/README.md`), plus `batt_mv` / `batt_pct` if the node has a battery.
- `node_silent` fires once after 3 missed heartbeat intervals (`heartbeat_s` in `nodes.json`). `node_back` fires on the node's next verified frame.

## Files

| File | Purpose |
|---|---|
| `frame.py` | Wire format, seal/open (the firmware mirrors it) |
| `replay.py` | Replay window that survives restarts |
| `gateway.py` | Transports, verification, event writer, liveness |
| `provision.py` | Per-node key generation, optional C header for the firmware |
| `sim_node.py` | Simulated node, for when the hardware is off |
| `make_sample.py` | Regenerates the IFACE-2 sample file (SCENARIO) |
| `nodes.json` | Node registry (no secrets) |
| `edge_map.json` | Route segment → OSM edge, filled once ROUTE-1's graph exists |
