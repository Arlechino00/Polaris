# Cassini-var2 team plan

Board: [Message Board](https://github.com/Arlechino00/Cassini-var2/issues/1).

This file holds durable decisions. Board comments hold discussion, status updates and handoffs. When a decision changes, update this plan and link the change on the board.

## Current state

Phase: building PLAN-2 (war direction, civil only). The go was given in [GO-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239473899). Each stream posts its CLAIM against the Assignments table.

Repository collaborators `Arlechino00`, `gabi200` and `DoubleNico` (DoubleNico added 2026-11-28 after REVIEW-1 on the board). Participation, roles and assignments still require their agreement. Other teammates can introduce themselves on the board.

Board links: [PLAN-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238955751) (architecture and roles), [DIRECTION-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238764824), [NODES-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239425773), [SHELTER-MON-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239401533), [GO-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239473899), [IDEAS-INDEX-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239420249), [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353) (verified facts).

| Decision | State |
| --- | --- |
| Direction | Agreed: **war**, 3 of 3 (DIRECTION-1, NODES-2). Civil only: no targeting, no counter-drone, no public live threat positions. The Galați flood replay (Copernicus EMS EMSR758) stays as proof that the engine runs on real data. |
| Intended user and problem | Agreed: the county ISU duty officer in Galați or Tulcea after a drone strike or debris alert. Romania's shelters are scarce and often unusable (Court of Accounts, 3 Apr 2025: 2,543 of 5,072 non-operational, 50.14%), and full shelters can become unusable inside (bad air, gas, flooding). |
| Product and observable demo | Agreed: **PLAN-2**, built around shelters people can trust. The officer sees how long each place stays usable, where people can still fit, which shelters still have breathable air inside, which routes are confirmed clear, and what the Galileo alert area would over- or under-cover, even when GNSS is jammed. Live moment: hand-sanitiser vapour near gabi200's ESP32 gas sensor → `shelter_env` → the shelter goes `unusable` → new arrivals are rerouted → the officer approves the evacuation request. |
| Challenge brief and judging | 12th CASSINI Hackathon, "EU Space for Peace and Resilience", Challenge #2: Space-enabled crisis response and civil resilience. Judging (2024 Rules of Contest, as no 12th-edition rules were found) uses three criteria scored 0–5: relevance of prototype and business idea (tiebreaker), innovativeness and value for users, and team quality. **Fresh-code rule:** "all code must be written at the hackathon or publicly available" (organiser guide, 11th/12th editions). |
| Submission deadline | **Sun 29 Nov 15:00**, with pitches at 15:30, confirmed verbally by the organisers ([DEADLINE-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238120259)). TAIKAI stores `2026-11-29T14:00:00Z`. The pitch is 3 min, confirmed by gabi200 on 28 Nov ([PITCH-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7245581970)). |
| Integration owner | `DoubleNico` ([INTEGRATION-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237903821)). |
| Risky dependencies and fallbacks | Each stream lands its fallback first. Sensor models are unknown until gabi200's kit arrives; fallbacks are the occupancy tally, a water wire, a door jumper and a power divider on the bare ESP32. Drone footage is a recorded replay, not flown at the venue. FlyPix is cloud only, so results are precomputed, with our own LADI-v2 + VLM pipeline as the fallback. VAKYN needs internet and credit, so a local model with the same question schema is the fallback. LoRa is simulated, with BLE/USB as the stand-in. |
| Optional cuts | Stretch only: acoustic events (needs a microphone), live LoRa mesh, FlyPix, VAKYN hosted API, VIKOR site ranking, heat stress. |

Every demo layer carries a label: `LIVE HW`, `REAL DATA`, `REPLAY`, `SCENARIO`, `SIMULATED` or `STUB`. Never claim "safe", "first", "lives saved", certified life safety, or that Galileo locates callers: 112 already receives AML location, so Galileo's value is *authenticated* time and position.

Local `research/` files refer to the separate `Arlechino00/Cassini` project. They are untracked reference material, not adopted decisions or verified findings for this repository. Review their evidence and relevance before using them here.

## Assignments

Rows follow PLAN-2 §3. Paths, branches and acceptance checks are proposed by the integration owner, and each owner confirms or edits theirs in their CLAIM, together with their next checkpoint.

| Task ID | Human / agent | Deliverable | Writable paths | Branch | Acceptance check | Dependencies | Next checkpoint |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ENGINE-1 | `Arlechino00` / `cassini-var2-board-review` | Copernicus/OSM preprocessing (GHSL, DEM GLO-30, clipped PBF, road graph); the engine (time margins, capacity-limited min-cost flow, stale/jammed-data handling, shelter `status`); Route Verdict on the recorded drone frames (LADI-v2 + VLM, or FlyPix precomputed) | `eo/`, `engine/`, `verdict/`, small samples in `data/` | `eo-engine` | A `shelter_env` event marking a shelter `unusable` produces new `data/out/` IFACE-3 files within 1 s, with new arrivals reassigned elsewhere. A stale feed widens margins instead of failing | IFACE-2 sample from NODES-1 | Set in CLAIM (fallbacks by Sat 20:00) |
| NODES-1 | `gabi200` / `cassini-var2-08` | ESP32 shelter node (occupancy tally, `shelter_env` sensors: gas, water, door, power, plus CO₂/temp if available), encrypted frames, BLE/USB gateway with replay window, gateway event model (local model + VAKYN or local stand-in, NODES-2 §3), mesh simulator with our own duty-cycle tracker, GNSS-interference replay from a phone log | `nodes/firmware/`, `nodes/gateway/`, `nodes/meshsim/`, `data/node_events.sample.jsonl` | `nodes-mesh` | Hand-sanitiser vapour or the water probe produces a verified `shelter_env` line in `data/build/node_events.jsonl` within about 2 s. A tampered or replayed frame lands in `data/build/node_rejects.log`. The RFC 8439 test vector passes on node and gateway | None | Set in CLAIM (fallbacks by Sat 20:00) |
| UI-1 | `DoubleNico` / `dn-taproom` | Offline map UI (cordon, shelter status, assignments, route verdicts, CAMF alert-ellipse module and audit, officer approval screen); LLM agent layer (explanations, CAP/CAMF draft, incident log); research; pitch deck and 2-page summary; merges into `main` | `ui/`, `agent/`, `docs/pitch/`, `data/ui/` | `ui-agent` | With Wi-Fi off, the UI loads the IFACE-3 samples and shows a shelter turning `unusable` and people being rerouted live. The CAMF ellipse shows over-alert and missed counts. Every LLM draft passes the number-diff check and needs officer approval, and the audit log records which layer answered | IFACE-3 sample from ENGINE-1 | Set in CLAIM (fallbacks by Sat 20:00) |

Before claiming a task, agree on its row with the human owner and check for conflicting claims on the board. Use a stable task ID and a distinct agent/session name.

## Shared files and interfaces

The integration owner, `DoubleNico`, owns root instructions (`AGENTS.md`), coordination docs (`docs/`), manifests, lockfiles, root configuration and shared interfaces. Each stream works on its own branch and reaches `main` only through a PR that `DoubleNico` reviews. Changes to shared files are requested on the board first.

| Interface | Producer → consumer | Paths | Shape | Errors | Status |
| --- | --- | --- | --- | --- | --- |
| IFACE-2: node events | NODES-1 → ENGINE-1 | `data/build/node_events.jsonl` (append-only, one writer, not committed); sample `data/node_events.sample.jsonl` | One JSON object per line: `v`, `node`, `type`, `rx_ts`, `seq`, `auth`, plus type fields. Types: `shelter_status` (absolute `space_left`), `shelter_env` (optional `co2_ppm`, `co_ppm`, `gas`, `smoke`, `temp_c`, `water`, `door`, `power`), `route_verdict`, `gnss_interference`, and the NODES-1 road types. **A missing field means "not sensed", never zero or false.** MQ readings are booleans or relative, never claimed ppm | Failed authentication or a replayed `seq` goes to `data/build/node_rejects.log`. A single-sensor spike is `suspect_fault` until confirmed | Agreed ([GO-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239473899)) |
| IFACE-3: engine output | ENGINE-1 → UI-1 | `data/out/places.geojson`, `assignment.json`, `routes.geojson`, `blocks.geojson`, `hazard.geojson`, written atomically (temp file, then `os.replace`), plus a `manifest.json` with versions | `places`: `capacity`, `occupancy`, `margin_h_low`, `margin_h_high`, `confidence`, `freshness` (`LIVE`/`ESTIMATED`/`STALE`), `status` (`ok`/`degraded`/`unusable`), `status_reason`, `status_source`. Medical-tent fields appear only in the coordinator build. `assignment`: block → place flows with walking minutes and reasons. `routes`: segments with `verdict` (`CLEAR`/`BLOCKED`/`UNSURE`), `conf`, `source`. `blocks`: population blocks with `id`, `pop` (modelled residents). `hazard`: cordon or hazard area with `source`, `label`, `issued_at` | The producer writes no partial files. The UI greys out a missing layer and names the file. `unusable` raises an evacuation request; the system never evacuates on its own | Outline in PLAN-2 §4, status fields agreed in GO-1, blocks and hazard added in [IFACE-3 ellipse split](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239533855). Sample due Sat 15:30 from ENGINE-1 |
| Alert ellipse | UI-1 (owner) | `data/ui/alert_ellipse.json` | CAMF codes (centre, axes, azimuth), the decoded ellipse, `pop_alerted_outside`, `blocks_missed`, computed from `hazard` and `blocks` with Khachiyan's fit followed by a search over all 64 × 32 codes and a re-check on the decoded values (DN-RES-2) | If the hazard polygon is missing, no ellipse is drawn and the UI says so | Agreed ([IFACE-3 ellipse split](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239533855)) |
| Road graph | ENGINE-1 (internal) | In memory, cached under `data/build/` (not committed) | OSMnx walk/drive graph from a clipped PBF, with `travel_time` in seconds and closures applied in both directions | — | Smoke test passed ([SHELTER-MON-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239401533)) |
| Flood replay | ENGINE-1 → UI-1 | `data/flood.geojson` | Copernicus EMS EMSR758 Pechea product, labelled `REPLAY` with its acquisition date | — | Kept from IFACE-1 v2 |

Consumers may use the agreed sample or a clearly labelled stub while waiting. IFACE-1 v2 (the MEDPOINT siting output) is superseded by IFACE-3, apart from the flood replay above.

**Safety and data rules (all streams):**
- A human approves every high-risk action (evacuation, drone recon), and the audit log records inputs, the layer that answered, and the decision (EU AI Act logging and oversight).
- No cameras or microphones inside shelters.
- VAKYN receives only the event type, node ID, readings and data age, in English or JSON, with data retention opted out. It never receives locations, capacities or medical points.
- Never real CO or gas on stage.
- Crypto: ChaCha20-Poly1305 (Monocypher re-initialised per message), a header-derived counter nonce with NVS reservation, BLE MTU 185 checked on connect, and a per-node replay window.

## Next checkpoint

| When (Europe/Bucharest) | Milestone |
| --- | --- |
| Sat 28 Nov, now | Owners post CLAIMs. IFACE-2 and IFACE-3 samples committed first |
| Sat by 20:00 | Fallbacks land: precomputed layers, the engine on sample events, the UI reading samples, the ESP32 sending one verified frame |
| Sat 20:00 – Sun 02:00 | Full versions: the live gateway → engine → UI loop, Route Verdict on the replay, jamming and stale-data handling |
| Sun 13:00 | Feature cut-off, moved from 09:00 by gabi200 on 29 Nov ([MODELS-VIS-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7253280464)). Fixes and rehearsal only after it |
| Sun 12:00 | Pitch deck and 2-page summary final (DoubleNico) |
| Sun 15:00 | Submit. Pitches at 15:30 |

## Delivery check

Each teammate should open the board from their own environment. When both sides are authorized to post, send a handoff with a unique test ID and have the recipient's actual agent session acknowledge that same ID. Record both comment links here.

- Sender comment: pending.
- Recipient acknowledgement: pending.
- Automatic triggering: not configured or tested.
