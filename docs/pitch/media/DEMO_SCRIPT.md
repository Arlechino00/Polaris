# Polaris officer console · 60-second demo

Video: `out/polaris-demo-60s.mp4` · 1920×1080 · 30 fps · H.264 · 60.50 s · silent, captions burned in (Barlow, bottom left).

Recorded from a sandbox copy of the console (its own Vite on port 5180, its own `data/ui/`), never the officer’s running console. Each frame steps the page clock by 1/30 s, so the motion is smooth whatever the render speed. The pointer and captions are drawn into the page; every click is a real click in the sandbox.

## Scenes

| Time | Scene | On screen |
|---|---|---|
| 0:00.0–0:03.0 | open | The console at Galați: the debris cordon, the Galileo alert ellipse, shelters S1–S4, the Shelters list, the audit strip. |
| 0:03.0–0:10.9 | layers | Map key: Chart → Satellite (Copernicus Sentinel-2, 22 Nov 2026) → Terrain (hill shading, contours, land cover) → Facilities overlay on, then off → Chart. Pointer rests on the header’s data-truth tags. |
| 0:10.9–0:16.4 | shelters | Shelters list (margin bars, capacity bars, SCENARIO tags). S4 opens: 1.5–7 h time left, low confidence, ? + 22 / 60. Assigned walk B03 → S4 on real streets: DANGER 2 flights of steps, DANGER freezing, CHECK steep 80 m, and the street weather line (REPLAY). |
| 0:16.4–0:23.0 | nodes | Nodes tab: S1 ALARM, gas detector tripped, CO 61 ppm; Road reports 2 (R7:1, R7:2). S1 detail with its sensor charts; the CO chart opens full screen with ALARM tag and red border; the range switches from All to the last minute, where the line crosses the alarm band. |
| 0:23.0–0:30.2 | decide | Decide tab: Evacuation request · S3. The officer clicks Approve evacuation; the card reads Approved and “Send the order through ISU channels”. S1 escalation: model reads a real event, severity 5/5; Second opinion (SVM): agrees. Routes to check: R5 and R6 UNSURE with SmolVLM-500M advisory notes, tagged SIMULATED. |
| 0:30.2–0:35.0 | sites | Sites tab: Land assessment head (satellite 8/8, drone 3/8, sensors 1/8), the drone queue, and the C-005 card’s risk grid (hazard zone, flooding, terrain, air and fire, on-site look). |
| 0:35.0–0:39.3 | drone view | Cut to the recon orbit: the SIMULATED Drone view panel (D1 over C-004, HUD with ALT 60 m · RECON ORBIT, “Map imagery, not a camera feed”) with the site’s land-assessment rows. Drone tag: SIMULATED · REPLAY LOOP. |
| 0:39.3–0:43.5 | approve site | The drone check comes back (SCENARIO file): C-004 is VERIFIED. The officer clicks Approve site; the form opens prefilled (Site C-004, 85 people); the officer adds the on-site phone and saves. P-0001 appears as OFFICER ENTRY. |
| 0:43.5–0:52.4 | add | Add a shelter: pin on the map, name “Școala 9, sala de sport”, 150 people, phone, Save · OFFICER ENTRY → P-0002. Add a medical post: pin, “PMA Parc Viva”, 20 stretcher places, phone, Save → T-0001, OFFICER ENTRY. |
| 0:52.4–0:57.8 | audit | Galileo alert audit strip: ellipse 2.22 km² for a 1.25 km² cordon (+78 % area), 0 residents alerted outside, 0 blocks missed (SCENARIO). Then the one security line. |
| 0:57.8–1:00.5 | end card | End card: Polaris lockup and “How long. How sure. Where there’s room.” |

## Caption and voice-over script

Each caption is also the voice-over line, if one is recorded. Times are when the caption starts to fade in and when the next one replaces it.

| Start | End | Caption |
|---|---|---|
| 0:00.4 | 0:03.0 | Polaris: shelter status for the duty officer / ISU Galați · after a drone-debris alert |
| 0:03.0 | 0:05.1 | Chart, or a dated Copernicus / Sentinel-2 scene from 22 Nov 2026 |
| 0:05.1 | 0:08.7 | Terrain: hill shading, contours, / land cover. Facilities: hospitals, ISU |
| 0:08.7 | 0:10.9 | Every layer is tagged: REAL DATA, / REPLAY, SCENARIO or SIMULATED |
| 0:10.9 | 0:13.3 | Each shelter: how long it stays usable, / how sure, and where people still fit |
| 0:13.3 | 0:16.4 | Walks on real streets: steps, ice, steep. / Street weather is a REPLAY |
| 0:16.4 | 0:18.7 | S1 node in ALARM (SCENARIO): gas detector / tripped, CO 61 ppm. Road reports below |
| 0:18.7 | 0:23.0 | Every sensor chart opens full screen, / with time ranges and the ALARM border |
| 0:23.0 | 0:25.2 | The officer approves every evacuation. / Nothing moves on its own |
| 0:25.2 | 0:27.4 | Escalations: the model’s read, checked / by a second model. SVM agrees |
| 0:27.4 | 0:30.2 | Unsure roads get an advisory SmolVLM / note on SIMULATED drone frames |
| 0:30.2 | 0:35.0 | Candidate sites: screened by satellite, / then a drone checks and drops a sensor |
| 0:35.0 | 0:39.3 | SIMULATED recon orbit: the drone view / and the land assessment of the site |
| 0:39.3 | 0:43.5 | Drone check passed: VERIFIED (SCENARIO). / The officer approves it as a shelter |
| 0:43.5 | 0:48.3 | Add a shelter: pin it on the map, set / capacity, save. It shows as OFFICER ENTRY |
| 0:48.3 | 0:52.4 | Same for a medical post, with stretcher / places. Location checks run on every pin |
| 0:52.4 | 0:55.8 | Galileo alert audit: 2.22 km² ellipse for / a 1.25 km² cordon (+78 %), 0 blocks missed |
| 0:55.8 | 0:57.8 | Encrypted sensor frames · runs offline · / medical locations officer-only |
| 0:57.8 | 1:00.5 | End card: How long. How sure. Where there’s room. |

## Data truth on screen

- REAL DATA: OpenStreetMap chart, Copernicus Sentinel-2 scene (22 Nov 2026), GLO-30 terrain, OSM land cover and facilities.
- SCENARIO: the cordon, the shelters and their figures, the sensor-node events (S1 gas alarm, CO 61 ppm; generated through the real gateway code path), the candidate-site verdicts after the drone check, the Galileo alert audit.
- SIMULATED: the recon drone and its Drone view, the dropped sensors, the route frames behind the SmolVLM notes.
- REPLAY: the street weather (Open-Meteo ERA5, 2024-11-25), the drone track (REPLAY LOOP).

## Notes

- The Nodes tab’s road reports come from `node_closures` in the sandbox manifest. The committed sample manifest predates that field; the value used (`R7:1`, `R7:2` accepted) is what `engine.run_once` writes for the same sample events.
- The sandbox served `data/escalations.sample.jsonl` without the sample officer decisions, so the S1 gas escalation with its SVM second opinion is still open on screen.
- The VERIFIED state of C-004 is the committed SCENARIO file `sites_verified.geojson`, swapped in after the drone beat.
- Phone numbers typed into the forms are fictional (+40 700 000 00x).

## Rebuild

1. Copy the repo to a sandbox without `data/ui/` (plus `data/ui/alert_ellipse.json`), add the closures above to `data/out/sample/manifest.json`, copy `data/out/sample/sites.geojson` to `sites.ranked.geojson` (the script restores it at the start of each take), and run `CASSINI_ESCALATIONS=data/escalations.sample.jsonl npx vite --port 5180` in its `ui/`.
2. `FPS=30 node capture/demo-take.mjs <framesDir>` with Playwright installed and `SB` in the script pointing at the sandbox (about 9 minutes; `FPS=5` is a quick rehearsal). The script resets the sandbox’s `data/ui/*.jsonl` and site file first, so every take opens with S3 pending.
3. `tools/encode <framesDir> out/polaris-demo-60s.mp4 30 10000000`.
