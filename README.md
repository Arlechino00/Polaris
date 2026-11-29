<p><img src="ui/public/brand/polaris-lockup-paper.svg" alt="Polaris" height="56"></p>

# Polaris

**After a drone strike or debris alert, Polaris helps a county civil-protection officer decide where people and medical teams can still go.** It shows how long each shelter stays usable and how sure we are, where people still fit, which roads are checked, and which candidate sites for temporary shelters and medical tents are terrain-screened and outside hazard zones. A human approves every evacuation and every new site.

Built in 48 hours for the 12th CASSINI Hackathon (Bucharest, 27–29 Nov 2026), Challenge 2: space-enabled crisis response and civil resilience. Demo area: Galați, Romania.

**Civil only.** No targeting, no counter-drone, no threat positions, and no public map of shelters or medical points. Polaris never calls a place "safe": it shows a time margin with its confidence.

## How it uses space data

- **Copernicus:**
  - Emergency Management Service maps, Sentinel-1 radar and the GLO-30 elevation model rule out flooded, damaged, low-ground and hazard-zone sites.
  - Route checks are ranked by the same evidence.
  - The console's satellite layer is a dated Sentinel-2 scene.
- **Galileo:**
  - The alert audit shows how far the emergency-alert ellipse (EWSS / CAMF) would over-alert or miss before anyone sends it.
  - Authenticated time and position (OSNMA) is part of the node design and is `SIMULATED` in the demo.
- **Drones and ground sensor nodes:** satellites pick the candidate sites, a drone checks the site and drops a sensor, and people go in only after the sensor reports. Nodes inside shelters report CO, gas, air quality, occupancy, door and power over an encrypted, quiet radio link. A node that goes silent is evidence too.

## What runs today

Every layer on screen carries a label, and simulated or scenario data is always marked:

| Label | Meaning |
|---|---|
| `LIVE HW` | Our real hardware |
| `REAL DATA` | Real public data |
| `REPLAY` | Recorded real data |
| `SCENARIO` | Made-up but plausible data |
| `SIMULATED` | Simulated behaviour |

| Part | What it does | Where |
|---|---|---|
| Sensor nodes and gateway | ESP32-S3 shelter node, encrypted and replay-protected frames, local assessment, officer escalation, a second-opinion model, a LoRa mesh simulator, and the `SIMULATED` drone-placed node flow | [`nodes/`](nodes/) |
| Engine | Shelter time margins, capacity-limited assignment of population blocks to shelters (re-solved on every event), walking routes on real streets with route conditions (steps, steep, freezing) | [`engine/`](engine/) |
| Site screening and corridors | Satellite, elevation and hazard exclusion, with VIKOR ranking of candidate sites; courier-only supply corridors | [`site/`](site/) |
| Route verdict | Road segments rated CLEAR / BLOCKED / UNSURE from EMS, drone, Sentinel-1 and node evidence | [`verdict/`](verdict/) |
| Officer console | Map with chart, satellite and terrain layers; shelters, nodes and sensor charts; decisions waiting for approval; the simulated drone view with land assessment; officer-added shelters and medical posts; the Galileo alert audit; sign-in with roles; offline mode | [`ui/`](ui/) |

## Run it

The console only needs Node.js and reads the committed sample data:

```sh
cd ui
npm install
npm run dev        # http://127.0.0.1:5173
```

- **Full demo** (node, gateway, engine and console, with a recorded fallback): see [`nodes/demo/RUNSHEET.md`](nodes/demo/RUNSHEET.md).
- **Sign-in and roles:** see [`ui/server/README.md`](ui/server/README.md).
- **Offline, with no external requests:** start the console with `CASSINI_OFFLINE=1`.
- **Keys:** node keys live in `~/.config/cassini/keys`, never in the repo.

The 60-second walkthrough of the console is [`docs/pitch/media/polaris-demo-60s.mp4`](docs/pitch/media/polaris-demo-60s.mp4). It was recorded on sample data, and the drone is `SIMULATED`.

## Pitch and business plan

- [Business plan (PDF)](docs/pitch/Polaris-business-plan.pdf), with numbered sources.
- [Stage deck (PowerPoint)](docs/pitch/Polaris-business-plan.pptx).
- [2-page summary](docs/pitch/Polaris-2-page-summary.pdf).
- [Research notes](docs/research/): verified competitors, market sizing, and evidence on attacks on medical teams.

## Data sources and attribution

| Source | Used for | Terms |
|---|---|---|
| OpenStreetMap | Base map, streets, footways and steps, facilities, land cover (`ui/public/basemap/`) | © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/) |
| Copernicus DEM GLO-30 | Terrain relief, contours and low ground (`ui/public/terrain/`), site screening | © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA |
| Copernicus Sentinel-1 and Sentinel-2 | Flood and damage evidence; the dated satellite layer (fetched locally, not committed) | Contains modified Copernicus Sentinel data 2024–2026 |
| Copernicus Emergency Management Service | Reference flood map EMSR758 (Pechea, 2024) | © European Union, Copernicus Emergency Management Service |
| ERA5 (Copernicus Climate Change Service) | Street weather replay (`data/weather_galati.replay.json`) | Contains modified Copernicus Climate Change Service information |
| RescueNet | Drone-frame route checks during development | CC BY-NC-ND; the images are **not** in this repo |

## Team

- **Voicu Delia**: Copernicus processing, the decision engine, site screening and routes.
- **Georgescu Gabriel**: shelter nodes, firmware, gateway, mesh simulator, market research.
- **Tomescu Vlad**: officer console, Galileo alert audit, integration and pitch.

We built Polaris with AI coding agents working alongside each of us. [`AGENTS.md`](AGENTS.md) holds the working rules they followed, and [`docs/TEAM_PLAN.md`](docs/TEAM_PLAN.md) the decisions and interfaces we agreed.

## Licence

The team has not chosen a licence for its own code yet. Until it does, all rights are reserved. Third-party data keeps its own terms, listed above.
