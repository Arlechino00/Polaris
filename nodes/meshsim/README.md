# Polaris mesh simulator (#16), SIMULATED

A discrete-event simulator for the shelter / route / relay / medical-point LoRa mesh at EU868. It answers four questions:
- Do messages reach the coordination gateway?
- At what airtime cost?
- Do they stay inside the legal duty cycle?
- How fast is a node that went silent noticed?

It compares our **quiet** scheme against **Meshtastic-style managed flooding**:
- **Quiet:** only rooftop relays repeat. Medical points never repeat and send sparse status, with no heartbeat.
- **Flood:** every node repeats, hop limit 3, and a repeat is cancelled on hearing another node repeat it.

The official Meshtasticator isn't used because it doesn't enforce duty cycle (DN-RES-6).

```sh
nodes/gateway/.venv/bin/python nodes/meshsim/meshsim.py                    # 6 h, quiet vs flood
nodes/gateway/.venv/bin/python nodes/meshsim/meshsim.py --ew-noise-db 15   # under EW noise
nodes/gateway/.venv/bin/python nodes/meshsim/meshsim.py --events out.jsonl # delivered messages through the real gateway
nodes/gateway/.venv/bin/python -m pytest -q nodes/meshsim/tests
```

## Model (all SCENARIO assumptions)

- **Airtime:** the Semtech LoRa formula. SF9/125 kHz, CR 4/5, 8-symbol preamble. A 32 B frame takes 246.8 ms, matching the board's hand calculation.
- **Links:** log-distance path loss at 868 MHz. Ground-to-ground is n = 3.5 (128 dB at 1 km). A link with a rooftop end is n = 2.7 (120 dB at 1 km).
  - per-link shadowing σ = 6 dB, plus per-packet fading σ = 3 dB;
  - SX1262 sensitivity;
  - an **EW noise rise** worsens sensitivity dB for dB.
- **Collisions:** overlapping receptions collide unless one is ≥ 6 dB stronger.
- **Duty cycle:** a rolling-hour airtime budget per node, enforced. The default is 25 mW at 1% (CEPT h1.5, 868.0–868.6 MHz).
- **Traffic:**

  | Source | Rate |
  |---|---|
  | Heartbeats (relay, route, shelter) | every 300 s ± 20% |
  | Shelter environment | every 600 s |
  | Route events | about 1 per hour per node |
  | Medical-point status | every 2,400 s |

  The mesh header adds 4 B (quiet) or 16 B (flood, Meshtastic's header size) to each NODES-1 frame.
- **Layout:** `Scenario.galati()` places a gateway, 3 rooftop relays, 4 route nodes, 2 shelters and 1 medical point. **They aren't real sites.** Route node R2 is killed halfway through.
- **Liveness:** a node is silent after 3 missed heartbeats, checked every 10 s, as in the gateway.

## Results (seed 1, SIMULATED)

**6 h, quiet vs flood, without and with 15 dB EW noise:**

| | Quiet | Flood | Quiet, EW +15 dB | Flood, EW +15 dB |
|---|---|---|---|---|
| Delivery ratio | 0.989 | 0.994 | 0.791 | 0.842 |
| Latency p50 / p95 | 0.27 / 0.31 s | 0.31 / 1.07 s | 0.86 / 1.91 s | 0.99 / 2.32 s |
| Transmissions per message | 3.6 | 5.4 | 2.1 | 4.8 |
| Airtime per message | 986 ms | 1,691 ms | 574 ms | 1,500 ms |
| Peak duty-cycle use (worst node) | 0.99% | 0.82% | 0.64% | 0.87% |
| Dead node detected after | 650 s | 770 s | 720 s | 840 s |
| False-silence rate | 0 | 0 | 2.5% | 1.0% |

**Medical point vs a beacon:**

| | Transmissions per hour | Airtime per hour | Repeats others' traffic |
|---|---|---|---|
| Medical point M1 (quiet) | 1.5–1.7 | 0.4 s | never |
| Reference node beaconing every 15 min (ASSUMED) | 4.0 | about 1.5 s | in flood mode, on top |

**Heartbeat interval vs duty cycle** (quiet, 3 h):

| Heartbeat | 1% sub-band: delivery | 1% sub-band: frames dropped | 10% sub-band (869.4–869.65): delivery | 10% sub-band: dropped |
|---|---|---|---|---|
| 300 s | 1.000 | 0 | | |
| 120 s | 0.802 | 888 | 0.979 | 0 |
| 30 s | 0.634 | 5,502 | 0.930 | 0 |

The 10% runs keep transmit power at 25 mW, which is conservative; that sub-band allows 500 mW.

## What this means for the design

1. **The quiet mesh carries the same traffic for about 40% less airtime than flooding,** with equal delivery in clean conditions. Fewer emissions also mean fewer bearings for direction finding.
2. **Under EW noise, flooding's redundancy delivers more** (84% vs 79%). A real deployment should add relays or fall back to flooding for alarms only. This is a trade-off, not a win.
3. **Rooftop relays are the duty-cycle bottleneck.** On the 1% sub-band, heartbeats must stay at about 5 minutes. The 30 s heartbeat used in the BLE demo **does not fit on LoRa**. Relays belong on the 10% sub-band (869.4–869.65 MHz, 500 mW).
4. **A dead node is noticed in about 11–14 minutes at 5-minute heartbeats.** Faster detection costs airtime.
5. **A medical point emits about 2.5× less than a 15-minute beacon,** and never relays.

## Limits

- A simple propagation model: no terrain, buildings or antenna patterns. The 868 MHz path-loss constants are assumptions.
- The baseline beacon is an assumption, not a measured Meshtastic default (DN-RES-7 refuted the claimed telemetry default).
- Radio collisions are modelled at the packet level only, with no channel-activity detection or LBT.
- `--events` pushes delivered messages through the real gateway (seal → verify → events) with throwaway keys and `link: meshsim`. Its readings are placeholders.
