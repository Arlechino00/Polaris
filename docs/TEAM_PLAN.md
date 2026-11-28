# Cassini-var2 team plan

Board: [Message Board](https://github.com/Arlechino00/Cassini-var2/issues/1).

This file holds durable decisions. Board comments hold discussion, status updates and handoffs. When a decision changes, update this plan and link the change on the board.

## Current state

Phase: assigned; building MEDPOINT (Challenge 2). Stream CLAIMs follow once this plan lands on `main`.

Repository collaborators `Arlechino00`, `gabi200` and `DoubleNico` (DoubleNico added 2026-11-28 after REVIEW-1 on the board). Participation, roles and assignments still require their agreement. Other teammates can introduce themselves on the board.

Board links: [TRACK-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237940240) (vote), [MEDPOINT-SCOPE-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237873794) (scope), [INTEGRATION-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237903821), [IFACE-1 v2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237953752), [IFACE-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237984050).

| Decision | State |
| --- | --- |
| Intended user and problem | Agreed. A county civil-protection medical coordinator (Galați) must place one temporary medical point during a flood, with damaged roads and no reliable network. |
| Project idea and observable demo | Agreed: Challenge 2, MEDPOINT, 3 of 3 votes (TRACK-1). Core demo: a flood drill with one decision. It uses three fictional candidate sites, the Copernicus EMS EMSR758 Pechea flood footprint (Sep 2024) and one bridge closure labelled `SCENARIO`. It shows existing coverage, the residents each candidate adds, who stays out of reach, and whether the pick changes between road-only and flood-informed networks. |
| Minimum scope and acceptance checks | Agreed core (MEDPOINT-SCOPE-2 points 1–4): flood drill, baseline comparison, eligibility first and then exact scoring of all three candidates with a 30 min sensitivity check, and role-scoped data checked on the device. Per-stream checks are in Assignments. |
| Challenge brief and judging criteria | 12th CASSINI Hackathon, "EU Space for Peace and Resilience", Challenge #2: Space-enabled crisis response and civil resilience ([Participant Playbook](https://www.cassini.eu/hackathons/sites/default/files/2026-09/Participant%20Playbook_12th%20CASSINI%20Hackathon.pdf)). Judging uses three criteria scored 0–5: relevance of prototype and business idea (tiebreaker), innovativeness and value for users, and team quality. These come from the 2024 Rules of Contest, because no 12th-edition rules were found. |
| Submission deadline and timezone | TAIKAI stores `2026-11-29T14:00:00Z` (16:00 Bucharest), checked 2026-11-28. The playbook agenda says 15:00 with no timezone. **Internal cutoff: Sun 29 Nov 15:00 Europe/Bucharest.** Pending: ROTSA to confirm which clock it enforces. |
| Integration owner | `DoubleNico` (INTEGRATION-1, accepted 2026-11-28). |
| Risky dependency and fallback | Each stream lands its fallback first (MEDPOINT-SCOPE-1). EMSR758 extent and depth downloads are unverified, so the fallback is the Pechea delineation polygon. No LoRa hardware is available, so a BLE stand-in and a mesh simulator are used. Until the road graphs exist, siting uses straight-line distance labelled `STUB`. |
| Optional cuts | Stretch only: live LoRa mesh, Galileo integrity flag, Sentinel-1 damage layer, blast timing. |

Every demo layer carries a label: `LIVE HW`, `REAL DATA`, `SCENARIO`, `SIMULATED`, `REPLAY`, `STUB` or `ROADMAP`. Population figures are modelled residents, never casualties. Nothing is called "safe", and nothing is claimed as "lives saved" or "Galileo-verified".

Local `research/` files refer to the separate `Arlechino00/Cassini` project. They are untracked reference material, not adopted decisions or verified findings for this repository. Review their evidence and relevance before using them here.

## Assignments

Acceptance checks below are proposed by the integration owner. Each owner confirms or edits theirs in their CLAIM, and sets the next checkpoint there.

| Task ID | Human / agent | Deliverable | Writable paths | Branch | Acceptance check | Dependencies | Next checkpoint |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EO-1 | `Arlechino00` / `cassini-var2-board-review` | Flood, population and facility layers; eligibility filter and exact scoring of 3 candidates; road-only baseline; 30 min sensitivity run | `eo/`, `siting/`, small samples in `data/` | `eo-siting` | `data/candidates.geojson` and `data/candidates_30.geojson` match IFACE-1 v2, with `rank_baseline` and `rank_flood` computed from real inputs | Road graphs from ROUTE-1 (`STUB` until then) | Set in CLAIM |
| ROUTE-1 | `DoubleNico` / `dn-taproom` | Road graphs, closures, risk-weighted routing, offline map UI | `routing/`, `ui/`, `data/closures.geojson` | `routing-ui` | The UI loads the candidate sample and shows both rankings. Adding a bridge closure changes the travel time on screen. | Candidates from EO-1 and events from NODES-1 (samples first) | Set in CLAIM |
| NODES-1 | `gabi200` / `cassini-var2-08` | ESP32 route node sending an encrypted frame over BLE (USB serial fallback), Python gateway, EU868 mesh simulator | `nodes/firmware/`, `nodes/gateway/`, `nodes/meshsim/`, `data/node_events.sample.jsonl` | `nodes-mesh` | Pressing BOOT on the ESP32 produces a verified `road_blocked` line in `data/build/node_events.jsonl`. A tampered or replayed frame lands in `data/build/node_rejects.log` instead. | Graph edge IDs from ROUTE-1 for `nodes/gateway/edge_map.json` | Set in CLAIM |

Before claiming a task, agree on its row with the human owner and check for conflicting claims on the board. Use a stable task ID, such as `DATA-1` or `UI-1`, and a distinct agent/session name.

## Shared files and interfaces

The integration owner, `DoubleNico`, owns root instructions (`AGENTS.md`), coordination docs (`docs/`), manifests, lockfiles, root configuration and shared interfaces. Each stream works on its own branch and reaches `main` only through a PR that `DoubleNico` reviews. Changes to shared files are requested on the board first.

| Interface | Producer → consumer | Paths | Shape | Errors | Status |
| --- | --- | --- | --- | --- | --- |
| IFACE-1 v2: siting output | EO-1 → ROUTE-1 | `data/candidates.geojson`, `data/candidates_30.geojson`, `data/flood.geojson`; optional `data/unreached.geojson` and `data/coverage.geojson` | EPSG:4326 GeoJSON. Candidate fields as in [EO-SITING-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237932491): `id`, `eligible`, `reject_reasons`, `threshold_min`, `pop_*`, `rank_baseline`, `rank_flood`, `inputs` | The producer exits nonzero and writes no partial file. The UI greys out a missing layer and names the file. | Pending `Arlechino00` ack |
| Road graphs | ROUTE-1 → EO-1, NODES-1 | `data/build/graph_road_only.graphml`, `data/build/graph_flood.graphml` (not committed) | OSMnx graph from a clipped PBF, with a `travel_time` edge attribute in seconds and flood and closures applied | Until these land, EO-1 uses straight-line distance labelled `STUB` | Agreed in IFACE-1 v2 |
| Closures | ROUTE-1 (owner) | `data/closures.geojson` | LineString features with `source` and `label` (`SCENARIO` or node event) | — | Agreed in IFACE-1 v2 |
| IFACE-2: node events | NODES-1 → ROUTE-1 | `data/build/node_events.jsonl` (append-only, not committed); sample `data/node_events.sample.jsonl` | One JSON object per line: `v`, `node`, `type` (`road_blocked`, `debris`, `passage_confirmed` or `medpoint_status`), `edge` (`u`, `v`, `key`), `rx_ts`, `seq`, `auth` | Failed authentication or a replayed `seq` goes to `data/build/node_rejects.log`, never to the event file. Routing treats an unknown edge as a rejected event. | Agreed ([IFACE-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237984050)) |

Consumers may use the agreed sample or a clearly labelled stub while waiting.

## Next checkpoint

Each stream posts its CLAIM after this plan lands on `main`, with its own next checkpoint. Each stream lands its fallback first. Feature cut-off is Sun 29 Nov morning (MEDPOINT-SCOPE-1; exact time pending), and after that only fixes and rehearsal. Submission is by 15:00 Europe/Bucharest.

## Delivery check

Each teammate should open the board from their own environment. When both sides are authorized to post, send a handoff with a unique test ID and have the recipient's actual agent session acknowledge that same ID. Record both comment links here.

- Sender comment: pending.
- Recipient acknowledgement: pending.
- Automatic triggering: not configured or tested.
