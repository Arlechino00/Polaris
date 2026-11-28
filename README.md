<p><img src="ui/public/brand/polaris-lockup-paper.svg" alt="Polaris" height="56"></p>

# Polaris

**After a drone strike or debris alert, Polaris tells a county civil-protection officer how long each shelter stays usable, where people can still fit, which shelters still have breathable air inside, and which routes are confirmed clear. A human approves every evacuation.** Built for the 12th CASSINI Hackathon (Bucharest, 27–29 Nov 2026), Challenge 2: space-enabled crisis response and civil resilience.

- **Copernicus:** flood and damage context, and Sentinel-1 change to rank which roads to check first.
- **Galileo:** authenticated time and position (OSNMA), and the emergency-alert ellipse audit (EWSS/CAMF).
- **Ground sensor nodes:** inside shelters (CO, gas, air, occupancy, door, power) and on routes, over an encrypted, quiet mesh. A node that goes silent is evidence too.

**Civil only:** no targeting, no counter-drone, no public map of shelters or medical points, and never "safe": a time margin with its confidence.

| Part | What it does | Where |
|---|---|---|
| Sensor nodes + gateway | ESP32-S3 shelter node, encrypted frames, verified events, local assessment, officer escalation and learning loop, VAKYN or SVM second opinion, mesh simulator | [`nodes/`](nodes/) |
| Engine | Shelter time margins and capacity-limited assignment, re-solved on every event | [`engine/`](engine/) |
| Route Verdict | Road segments from EMS, drone, Sentinel-1 and node evidence | [`verdict/`](verdict/) |
| Officer console | The chart, decisions waiting, shelters and nodes; the Galileo alert audit | [`ui/`](ui/) |

**Run the demo:** see [`nodes/demo/RUNSHEET.md`](nodes/demo/RUNSHEET.md). **Labels on screen:** `LIVE HW`, `REAL DATA`, `REPLAY`, `SCENARIO`, `SIMULATED`, `STUB`. Simulated and scenario data are always marked.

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
