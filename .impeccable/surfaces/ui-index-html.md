---
version: 1
slug: "ui-index-html"
primary_target: "ui/index.html"
related_targets: []
---

## Scope

Surface: the ISU officer console, `ui/index.html` (one screen). Mode: Operate.
Audience: the county ISU duty officer in Galați during a drone-strike or debris alert; shown to the jury on a projector.
Job: decide where people can still go, and approve or hold evacuation requests, with partial and stale data.
Proof/content: IFACE-3 files from the engine (`data/out/`), IFACE-2 node events for maintenance, `data/ui/alert_ellipse.json` for the Galileo audit.
Constraints: offline on one laptop; legible from the back of a room; never the word "safe"; every layer carries its truth label; status never by colour alone; medical tents only in the coordinator build; the console never sends a public alert.

## Direction contract

THESIS: The officer reads Galați the way a pilot reads the lower-Danube chart: how much water is left under the keel, and how sure the reading is. It refuses the category default of a dark HUD with KPI tiles, red-alert chrome and a map squeezed between cards.

OWN-WORLD: Chart paper (#F3F6F5) with land (#ECE8DE) and Danube water tint (#CFE5EE), hairline 1 km fairway ticks along the Danube, unnumbered (OSM has no river-km source here; agreed with the user), the lettered water name, and navy ink (#12324A) for all type and linework. Magenta overprint (#B0257D) is reserved for notices: the debris cordon and the Galileo alert ellipse. Amber (#D9A400) means degraded, red (#C8102E) means unusable, green (#1E7B48) means ok. Barlow is used for reading and Barlow Condensed for chart labels and figures, with tabular numerals. Margins sit on hydrometric gauge staffs with ink/white hour graduations. State is carried by line form: solid for live, dashed for estimated, hatched half-height for stale, struck for unusable.

STORY: Within seconds the officer sees what waits for their decision, with the proof beside it; which shelters still have time and room; who is still unassigned; and which layers are live, replay or scenario. They approve or hold, the decision is logged, and nothing evacuates on its own.

FIRST VIEWPORT:
- A 56px header: incident title on the left, then the data-truth tags, offline status and the clock on the right.
- The chart map fills two thirds of the width, with the Galileo alert-audit strip (52px) along its foot. The line-form key is overlaid top right, and the scenario label top left.
- A 480px right rail holds, in order:
  1. "Decision waiting", with a proof row and the primary "Approve evacuation" button (the largest target), plus Hold.
  2. The shelter rows, each with a gauge staff, a status, a hard capacity-budget bar and its assignments.
  3. An explicit "Unassigned" row.
  4. Maintenance, pinned to the bottom.
- Selecting a shelter lifts it on both the map and the list while everything else steps back one tone. This is the signature interaction.

FORM: Danube Pilot Chart (lower-Danube navigation chart world), position 4 on the ordered list, assigned by the roll. seed:992cee2a5f9395a6

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Open decisions

- The offline basemap source: an OSM GeoJSON extract now, PMTiles later if time allows.
- How decisions are logged: a local append-only file written by the local server.
