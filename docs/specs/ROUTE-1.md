# ROUTE-1 Route Verdict: spec

Owner: Arlechino00 (laptop GPU). Consumer: UI-1 (DoubleNico) reads `routes.geojson`.
Agreed on the board: proposal https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239915632, DoubleNico AGREE with the `evidence` rename.

## What it does
For chosen Galați walk-graph segments, give a verdict CLEAR / BLOCKED / UNSURE that tells the engine which streets people can walk. Verdicts are **precomputed** on recorded frames and replayed during the demo (`source: REPLAY`).

Chain for the pitch: Copernicus EMS + Sentinel-1 decide **where to look**, drones decide **what is there**, and Galileo makes **each frame trustworthy**.

## Inputs
| Input | Where | Label |
|---|---|---|
| Drone frames + masks | RescueNet validation set, 449 images, `D:\Projects\cassini-data\raw\rescuenet` (CC BY-NC-ND) | proxy recorded in Florida |
| Fallback frames | AIDER, 6,433 images, `raw\aider` (CC-BY-4.0) | proxy |
| Segment mapping | `verdict/scenario_routes.json`: segment id, walk-graph edge (u, v), frame_id, simulated Galileo fix (lon, lat, time, `osnma`) | SCENARIO, SIMULATED |
| EMS vectors | EMSR road/damage features where they exist (EMSR758 Pechea for the flood replay) | REAL DATA |
| Sentinel-1 change | before/after scene from Copernicus Data Space, a change score of 0–1 per area | REAL DATA (scene not chosen yet) |

## Verdict per segment
1. If an EMS feature covers the segment, it decides the verdict: `evidence: EMS`.
2. Otherwise, if a frame is mapped to the segment, the drone decides: `evidence: DRONE`.
   - The **score is per image, not per road.** The LADI-v2 classifier (public, Hugging Face) labels the whole frame. The per-segment result comes from the frame-to-segment mapping in the scenario file. Do not pitch "per-road AI".
   - Ground truth for scoring is the RescueNet mask share of Road-Blocked (8) vs Road-Clear (7) pixels.
   - Fallback: if LADI-v2 scores badly on the validation set, take the verdict from the mask ratio and say so.
   - `conf ≥ 0.7` gives CLEAR or BLOCKED, otherwise UNSURE.
   - A frame with `osnma`| `osnma` | true | false | null | **new**; for RescueNet the Galileo fix is simulated (`true` for the demo frames, some `false` to show the cap) and the layer is labelled SIMULATED |or null caps the verdict at UNSURE.
3. Otherwise, the Sentinel-1 change score decides: high change gives UNSURE with `evidence: S1`; no data gives UNSURE.
4. The S1 score also **ranks** the segments without a drone verdict for the next flight. The rank is written out as a field, not shown as a verdict.

## Output: IFACE-3 `routes.geojson` (additive)
LineString features with these properties:

| Field | Values | Meaning |
|---|---|---|
| `id` | string | segment id |
| `verdict` | CLEAR \| BLOCKED \| UNSURE | |
| `conf` | 0–1 | |
| `source` | LIVE HW \| REPLAY \| SCENARIO | where the data comes from (unchanged) |
| `label` | SCENARIO \| SIMULATED \| REAL DATA | truth label shown on the layer (unchanged) |
| `evidence` | EMS \| DRONE \| S1 | what decided the verdict (**new**) |
| `s1_change` | 0–1 or null | **new** |
| `osnma` | true | false | null | **new**; for RescueNet the Galileo fix is simulated (`true` for the demo frames, some `false` to show the cap) and the layer is labelled SIMULATED |\| false \| null | **new**; RescueNet frames are null and labelled SIMULATED |
| `frame_id` | string or null | **new** |
| `edge` | [u, v] or null | walk-graph edge, so the engine can apply the verdict (**new**, engine-internal; UI may ignore it) |

## Effect on the engine (after PR #8 merges)
- BLOCKED removes the edge from the walk graph.
- UNSURE multiplies the edge's walk time by 2.
- CLEAR leaves it unchanged.

The engine then re-solves. Verdicts come from `routes.geojson` on the precompute side, then the engine writes the merged file.

## Licence and display
- RescueNet frames are shown **unmodified**. The verdict and boxes are drawn beside the image, not burned into it, and the dataset is credited on screen.
- The business slide uses AIDER or our own flights, not RescueNet (non-commercial licence).

## Acceptance
1. `python verdict/precompute.py` writes `routes.geojson` with all fields above, valid enums, and one segment of each verdict.
2. A score report on the 449 validation frames: LADI-v2 vs the mask labels (accuracy and confusion matrix), saved under `data/build/`.
3. With PR #8 merged: a BLOCKED edge on the shortest path changes the assignment's walk time or route in `engine/test_engine.py`.
4. The sample `data/out/sample/routes.geojson` carries the new fields (done in this branch).

## Parked
Live drone feed, Sentinel-2 optical, a VLM explanation of UNSURE.
