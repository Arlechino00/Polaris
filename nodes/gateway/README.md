# Polaris gateway (NODES-1)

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

.venv/bin/python provision.py --node-id 1 --key-id 9     # replay key -> $CASSINI_KEYS (default ~/.config/cassini/keys)
.venv/bin/python gateway.py --link sim                   # terminal 1
.venv/bin/python sim_node.py --node-id 1 scenario        # terminal 2: shelter fills up, gas alarm, full
.venv/bin/python sim_node.py send shelter_env gas_alarm=true co_ppm=42

.venv/bin/python gateway.py --link serial --port /dev/ttyACM0   # real node over USB (lines "F1:<hex>")
.venv/bin/python gateway.py --link ble                          # real node over BLE notify
```

Keys never live in the repo. Set `CASSINI_KEYS` to move them. Bump `--key-id` on every re-provision. **The simulator uses its own key id (default 9), and `sim_node.py` refuses any key recorded in `flashed.txt`.** A board's key reused by the simulator would restart its counter and reuse nonces.

## Frame

**Version 2 (NODES-2, the default)** keeps the node's identity and counter off the air, and every frame is the same length. Details, trade-offs and limits: [../QUIET.md](../QUIET.md).

| Part | Bytes | Notes |
|---|---|---|
| `ver` | 1 | `2` |
| `pid` | 6 | rolling pseudonym: BLAKE2b of the counter, keyed by the node key |
| ciphertext | 24 | `msg_type` + TLV fields, zero-padded |
| tag | 16 | ChaCha20-Poly1305 (RFC 8439), over `ver | pid` |

Every frame is 47 B. `pseudonyms.py` finds the node and counter from the pseudonym.

**Version 1 (legacy)** is still accepted, with a warning, so a board flashed before NODES-2 keeps working:

| Part | Bytes | Notes |
|---|---|---|
| `ver` | 1 | `1` |
| `node_id` | 2 | big-endian |
| `key_id` | 1 | which provisioned key sealed it |
| `seq` | 4 | per-node counter, persisted on the node |
| ciphertext | n | `msg_type` (1 B) + TLV fields, see `frame.py` |
| tag | 16 | ChaCha20-Poly1305 (RFC 8439), over the 8-byte header |

Both versions:
- The nonce is derived and never sent: `node_id | key_id | 0x00 | 0x00000000 | seq`.
- Replay protection is a 64-frame window per node and key. It's saved after every frame and rebuilt from the event log if the state file is lost.
- Frames carry no coordinates. A route node sends a segment number (`edge_ref`), and `edge_map.json` maps it to the street stretch it watches, stored as walk-graph vertices.
- The IFACE-2 event is the same whichever version carried it.

## Events (IFACE-2)

Sample: [`data/node_events.sample.jsonl`](../../data/node_events.sample.jsonl), regenerated through the real gateway path by `make_sample.py`. It's `SCENARIO` data:
- **S1 shelter node:** it fills up, CO and gas rise, the certified detector trips, and it ends full.
- **R7 route node:** it reports a blocked segment (`road_blocked`), GNSS interference and a confirmed passage, then goes silent (`node_silent`) and comes back (`node_back`).

Route segments map to real walk-graph stretches (#18): `map_edges.py set R7:1 --from LON,LAT --to LON,LAT --name ...` writes them, and `map_edges.py check` confirms they still lie on the current `data/build/walk_galati.pkl`. The engine closes a reported segment only when it matches the graph vertex for vertex. Otherwise it lists the report under `manifest.json` → `node_closures.rejected` with a reason and never guesses. Placements are `SCENARIO` until a node is installed. `gnss_interference` carries no edge: it applies to the reporting node's segments (`R7:*` in `edge_map.json`).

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

## Assessment (`assess`, #13)

With assessment on (the default; `--no-assess` turns it off), every event line gets an `assess` object:

```json
"assess": {"label": "real_event", "severity": 5, "conf": 1.0, "escalate": true, "source": "local",
           "model": "rf50-d8-s7-n4000+guards-v2",
           "reasons": ["signals: CO, MQ-5, certified detector", "certified gas detector tripped"]}
```

- **`label`:** `normal` | `real_event` | `sensor_fault` | `unknown`. **`severity`:** 1–5, a rule on the readings, never learned. **`conf`:** 0–1. **`reasons`:** short, human-readable.
- **`escalate: true` means the officer decides.** That happens for `unknown`, for confidence < 0.6, and for any real event at severity ≥ 4. Nothing high-risk is acted on automatically. Avoiding a road is low-risk, so `road_blocked` is severity 3 and routing acts on it straight away.
- **Shelter environment frames:** a small random forest (scikit-learn, 50 trees), trained at gateway start in about 1 s on **synthetic SCENARIO events**, followed by guard rules the model can't override:
  - a lone MQ-5 rise is a `sensor_fault` until a second signal agrees (GO-1);
  - the certified detector is a real event on its own;
  - a CO jump over 150 ppm/min with nothing else is a fault.
- **Other event types use plain rules:** route reports, GNSS interference, shelter status, liveness.
- **Accuracy:** 1.000 held-out accuracy on synthetic data. The classes are separable by construction, so **this is not a real-world accuracy figure**. No real incident data exists. The #15 learning loop retrains on officer-labelled cases (`train(extra=...)`).
- **Thresholds are placeholders, not medical guidance.** Assessment runs locally, offline, and the readings never leave the laptop.

## Officer escalation and learning loop (#15)

```
gateway ──escalate──▶ data/build/escalations.jsonl ──▶ officer (UI or officer.py) ──▶ data/build/officer_decisions.jsonl
   ▲                                                                                         │
   └──────────────── retrains on every recorded decision at the next gateway start ◀─────────┘
```
- **Escalated events get an `esc_id`** in `node_events.jsonl` and one line in `escalations.jsonl` (the event plus model features). **Consumers must not act on an event with an `esc_id` until a decision with that `id` exists.**
- **Decisions come from two files, one writer each:** `officer.py` writes `data/build/officer_decisions.jsonl`, and UI-1 writes `data/ui/escalation_decisions.jsonl` (same record shape). An id decided in either file is decided, and the first decision recorded wins.
- **If the assessor ever raises, the event is still written,** as `assess.source: "error"`, `unknown` and `escalate: true`. A broken classifier costs an officer question, never an event.
- **The officer decides `confirm` (a real event), `fault` (a sensor artefact) or `dismiss` (nothing happening).** Each decision line records the decision, the final label, whether it `overruled` the assessment, the original `assess`, the officer, a note and the time. Decisions are append-only and final.
- **CLI:** `officer.py pending`, `officer.py decide <id> <decision> --officer "..."` and `officer.py learn`.
- **Learning:** on start, the gateway retrains on synthetic data plus every officer decision on a shelter-environment event. One decision counts as 25 synthetic rows. The model version gains `+officer-N`.
- **Measured** (`learn.py --demo`, SCENARIO) on the **damp-basement pattern**, where optical PM sensors over-read in humid air and the base model takes it for smoke. With 12 officer `fault` decisions:

  | Held-out set | Before | After |
  |---|---|---|
  | Damp-basement pattern | 0.000 | 0.993 |
  | General synthetic | 1.000 | 0.995 |

  This is synthetic data, not a real-world accuracy figure.
- **Safety note:** what the model learns only shifts the label. The guard rules (certified detector, trusted CO, lone MQ-5) still apply, and anything severe still escalates.
- Samples: `data/escalations.sample.jsonl` and `data/officer_decisions.sample.jsonl` (one SCENARIO decision).

## Second opinion (#14)

For each **escalated** event, a second opinion goes to `data/build/second_opinions.jsonl`, next to the local one (`local`, `second`, `agree`, `sent_state`).
- **Source:** VAKYN (`POST /v1/systemone`, the same typed questions) when `VAKYN_API_KEY` is set. Otherwise, or when VAKYN is unreachable or refuses, an **SVM stand-in**: RBF kernel with Platt-calibrated probabilities, under 1 ms. `fallback_reason` says which applied.
- **Data boundary:** only allow-listed fields are sent (type, node, readings, data age). Capacity and medical-point events are **never** sent. VAKYN retains data unless an owner opts out in its console, since there's no per-request flag. `sent_state` logs exactly what left the laptop.
- **How independent the answers are:**
  - The SVM learns from the same synthetic data, so its errors are partly correlated with the local model's.
  - SVM severity is the shared rule.
  - The non-sensor fallback is marked `independent: false`, with `agree: null`.
  - VAKYN is the genuinely independent opinion.
- **Turn it off with `--no-second-opinion`.** Sample: `data/second_opinions.sample.jsonl`.

## Candidate-site recon & drone-placed nodes (SITE-2-NODES)

- **Node → site recon trigger (`recon.py`):** when a verified hazard (`shelter_env` gas/CO ≥ 30/severity ≥ 3, `road_blocked`, `gnss_interference`, `node_silent`) hits a node bound to a candidate site (`site: "C-001"` in `nodes.json`) or within `300 m` (`SCENARIO`) of a candidate in `data/out/sites.geojson`, the gateway appends a deduped request to `data/build/site_recon_requests.jsonl` so the `SITE-2` drone queue prioritizes that site.
- **Drone-placed ground sensors (`SIMULATED`):** optional `deployed_by: "drone"`, `deployed_ts` (UTC ISO-8601, starts the SITE-2 settle window), and `site` (id only; `lon`/`lat` stay in `nodes.json` and are never copied into IFACE-2 events) pass through into `node_events.jsonl`. `nodes/demo/drone_drop.py` simulates a drone dropping a quiet-profile (47 B v2) node at a candidate medical-tent or shelter site and feeding its authenticated frames through the real `Gateway`. No physical drone hardware exists at the hackathon.

## Files

| File | Purpose |
|---|---|
| `frame.py` | Wire format, seal/open (the firmware mirrors it) |
| `replay.py` | Replay window that survives restarts |
| `gateway.py` | Transports, verification, event writer, liveness |
| `recon.py` | Candidate-site drone recon trigger (`site_recon_requests.jsonl`, SITE-2-NODES) |
| `provision.py` | Per-node key generation, optional C header for the firmware |
| `sim_node.py` | Simulated node, for when the hardware is off |
| `make_sample.py` | Regenerates the IFACE-2 sample file (SCENARIO) |
| `assess.py` | Local event assessment: model + guard rules (#13) |
| `escalation.py` | Escalation queue and officer decisions (#15) |
| `officer.py` | Officer CLI: pending, decide, learn (#15) |
| `second_opinion.py` | VAKYN / SVM second opinion with allow-listed data (#14) |
| `learn.py` | Before/after accuracy of retraining on officer decisions (#15) |
| `nodes.json` | Node registry (no secrets) |
| `edge_map.json` | Route segment → walk-graph stretch (`u`/`v`/`key` + `coords`), written by `map_edges.py` |
| `map_edges.py` | Map a route node's segment onto the walk graph; `check` before the demo |
