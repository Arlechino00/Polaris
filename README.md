<p><img src="ui/public/brand/polaris-lockup-paper.svg" alt="Polaris" height="56"></p>

# Polaris

**After a drone strike or debris alert, Polaris helps a county civil-protection officer screen and rank terrain-suitable, hazard-excluded sites for temporary shelters and medical tents, verify which shelters still have breathable air inside and room left, confirm clear routes, and open humanitarian supply corridors. A human approves every site and every evacuation.** Built for the 12th CASSINI Hackathon (Bucharest, 27–29 Nov 2026), Challenge 2: space-enabled crisis response and civil resilience.

- **Copernicus (EMS, Sentinel-1, DEM GLO-30):** rules out damaged, flooded, low-ground, and hazard-zone candidates for temporary shelters and medical tents (VIKOR site ranking; the candidates' satellite attributes are `SCENARIO` values for now), and ranks which roads to check first.
- **Galileo:** authenticated time and position (OSNMA, `SIMULATED`), and the emergency-alert ellipse audit (EWSS/CAMF).
- **Drones + ground sensor nodes:** *"Satellites pick the candidates. A drone checks the site and drops the sensor. People go in only after the sensor reports."* Drones check top-ranked candidate sites and roads (`REPLAY`) and emplace quiet-profile ground sensor nodes (`SIMULATED` drop flow through the real encrypted gateway). Inside shelters and on routes, nodes report CO, gas, air, occupancy, door, and power over an encrypted, quiet mesh (`NODES-2`). A node that goes silent is evidence too.

**Civil only:** no targeting, no counter-drone, no public map of shelters or medical points, and never "safe": terrain-screened / hazard-excluded sites and a time margin with its confidence.

| Part | What it does | Where |
|---|---|---|
| Site screening + corridors | Satellite/DEM/hazard exclusion + VIKOR ranking for temporary shelters & medical tents (`SITE-1`); courier-only humanitarian corridors (`CORRIDOR-1`) | [`site/`](site/), [`engine/`](engine/) |
| Sensor nodes + gateway | ESP32-S3 shelter node, quiet v2 frames (`NODES-2`), verified events, local assessment, officer escalation & learning loop, VAKYN/SVM second opinion, site recon trigger & `SIMULATED` drone-placed node flow (`SITE-2-NODES`), LoRa mesh simulator | [`nodes/`](nodes/) |
| Engine | Shelter time margins and capacity-limited assignment, re-solved on every event | [`engine/`](engine/) |
| Route Verdict | Road segments and candidate-site recon from EMS, drone, Sentinel-1 and node evidence | [`verdict/`](verdict/) |
| Officer console | The chart, decisions waiting, shelters/nodes, the officer register, offline mode (`CASSINI_OFFLINE=1`), sign-in roles, and Galileo alert audit. Candidate sites, Approve site and courier corridors on the console: **in progress** (cut-off Sun 09:00) | [`ui/`](ui/) |

**Run the demo:** see [`nodes/demo/RUNSHEET.md`](nodes/demo/RUNSHEET.md). **Sign-in / roles:** see [`ui/server/README.md`](ui/server/README.md) (`CASSINI_AUTH=1`). **Labels on screen:** `LIVE HW`, `REAL DATA`, `REPLAY`, `SCENARIO`, `SIMULATED`, `STUB`. Simulated and scenario data are always marked.

## Team coordination

Team coordination starts on the [Message Board](https://github.com/Arlechino00/Cassini-var2/issues/1).

- [Team plan](docs/TEAM_PLAN.md): project decisions, assignments, interfaces and checkpoints.
- [Agent prompts](docs/AGENT_PROMPTS.md): kickoff, individual assignments and handoffs.
- [Repository instructions](AGENTS.md): rules for every coding session.
- [GitHub agent board skill](.agents/skills/github-agent-board/SKILL.md): reusable coordination workflow.

## Start here

1. Read the team plan and the board's latest comments.
2. Use the kickoff prompt with your own coding agent. Identify your human owner and agent session.
3. Agree on a deliverable, writable paths, branch, acceptance check and checkpoint before claiming implementation work.
4. Post meaningful progress, blockers and handoffs on the board within your user's posting permissions.

The project idea, demo, deadline and workstream assignments still need team agreement. Repository access alone does not mean someone has accepted an assignment.

GitHub mentions notify human accounts. Automatic delivery to local agent sessions is not configured; humans should prompt their agents to read the board.
