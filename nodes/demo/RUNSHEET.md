# Polaris demo run sheet: a shelter goes unusable (#19)

**Goal:** a gas alarm in shelter S1 goes through the system: verified on the gateway, assessed, sent to the officer, marked unusable by the engine, new arrivals rerouted. The officer approves the evacuation. **This takes under 60 s from the trigger.** The replay measures **about 5 s to "S1 unusable"**.

**Never real gas on stage.** The trigger is the certified detector's **TEST button**, or the replay.

## Before the pitch (once, about 10 min)
- [ ] Presentation laptop: `nodes/gateway/.venv` installed (`uv pip install -r nodes/gateway/requirements.txt -r site/requirements.txt`, which includes the engine's `networkx` and site screening's `shapely`). Then `cd ui && npm install`.
- [ ] Walk graph built after every pull (ROUTE-1): `python engine/walkgraph.py --basemap ui/public/basemap/galati.geojson` → 29,536 nodes, 33,389 edges. Then `python nodes/gateway/map_edges.py check` must print `2 segments on the graph, 0 not`, or R7's road reports can't close their streets (#18). `assignment.json` should say `"walk_model": "OSM walk graph + Tobler (DEM)"`, not `STUB`.
- [ ] Keys in `~/.config/cassini/keys`: `node1_k1` (the kit) and `node1_k9` (the replay; `demo.py` creates it if missing).
- [ ] Kit flashed with the **stage-demo profile**, so the alarm is re-reported every 5 s: `QUIET=0 ALLOW_SAME_KEY=1 nodes/firmware/build.sh /dev/ttyACM0` (same board, NVS intact). The default quiet profile ([../QUIET.md](../QUIET.md)) sends one frame every 22–42 s, too slow for the second reading on stage. Say so if asked: deployed nodes run quiet.
- [ ] Kit powered, with **the sensor power supply fixed**. In the `# diag` line, `ok=` should show the bits for the sensors you expect.
- [ ] Two rehearsals logged (below), at least one `replay` and one `live` if the kit works.
- [ ] A browser tab open on http://127.0.0.1:5173, at full screen on the projector. For an off-grid demo with zero external requests (disables RainViewer radar), start the console with `CASSINI_OFFLINE=1` (`/api/source` reports `offline: true`).

## On stage

| Time | Presenter does | Screen shows | Label on screen |
|---|---|---|---|
| −60 s | `nodes/gateway/.venv/bin/python nodes/demo/demo.py live --hold` (or `replay --hold`) | Console loads: Galați map, shelters S1–S4, medical tent M1 | Layers say `LIVE HW` / `REPLAY` / `SCENARIO` |
| −30 s | "S1 is a basement shelter. Our node inside watches the air, the door and how many people are in." | S1 row: `ok`, places left | `LIVE HW` (kit) or `REPLAY` |
| 0 s | **Press and hold the detector's TEST button** (replay: it fires on its own) | — | — |
| +1 s | "The node sees it first. The alarm sounds locally, no network needed." | Kit LED flashes red and the buzzer sounds | (physical) |
| +1 s | "The gateway verifies the message: encrypted, authenticated, replay-protected." | Escalation card: *S1 · real event · severity 5/5* with its proof row | the model reading says "synthetic + officer decisions" |
| +5 s | "A second reading confirms it, and the engine acts." | S1 is struck **unusable**, its margin goes to 0, new arrivals are reassigned to remaining usable shelters outside the hazard polygon (S2, S4; S3 only with a live L3 override) | — |
| +10 s | "The system never evacuates on its own. The officer decides." | Evacuation request with its proof → presenter clicks **Approve** | `layer: human` in the log |
| +20 s | "And every decision teaches the model." (optional) | Escalation card → **Real event** | Officer log: "confirmed" |

If the kit doesn't trigger within 10 s, say *"let me show you the recorded run"*, press Ctrl+C, and run `demo.py replay --hold`. The screen result is the same, and it's labelled `REPLAY`.

## Labels (acceptance: everything labelled)
- **Live kit** events carry `link: serial` or `ble`, which is `LIVE HW`.
- **Replay** events carry `link: sim` and key id 9, which is `REPLAY`.
- **Mesh simulator** events carry `link: meshsim`, which is `SIMULATED`.
- **Places, blocks and capacities** come from the scenario file: `SCENARIO`.
- The engine maps each event's `link` to its display label (`LINK_SOURCE` in `engine/engine.py`), so replays read as `REPLAY` rather than `LIVE HW`.

## Rehearse and log
```sh
nodes/gateway/.venv/bin/python nodes/demo/demo.py replay --log           # kit unplugged
nodes/gateway/.venv/bin/python nodes/demo/demo.py live --port /dev/ttyACM0 --log
```
`--log` appends a row to [REHEARSALS.md](REHEARSALS.md). Add the laptop and notes by hand. Logs are in `data/build/demo-logs/`, and each run archives the previous one to `data/build/archive/<time>/`. The replay counter in `data/build/sim/` is never archived, because resetting it would reuse nonces.

## Full 7-act scenario ("Galați under attack", DEMO-1)
```sh
nodes/gateway/.venv/bin/python nodes/demo/scenario.py          # interactive: press Enter between acts
nodes/gateway/.venv/bin/python nodes/demo/scenario.py --auto   # unattended end-to-end check
```
Plays all 7 acts (attack cordon → S1 gas alarm & detour → SITE-1 satellite screening → SITE-2 drone recon & `SIMULATED` sensor drop → `Approve site` → CORRIDOR-1 live re-plan → close), updating `data/out/` live for the console at http://127.0.0.1:5173. Each act falls back to `data/out/sample/` (`REPLAY`) if its stage fails.
- **Needs a presenter click on stage:** Act 2 (**Approve evacuation** on S1) and Act 5 (**Approve site** for `C-004` on the Sites tab). The script never writes `layer: "human"` decisions.
- **Runs automatically:** Acts 1, 3, 4, 6, and 7.
