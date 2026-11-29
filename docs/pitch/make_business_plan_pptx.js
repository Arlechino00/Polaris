// Build docs/pitch/Polaris-business-plan.pptx from the current business plan.
// Run: node docs/pitch/make_business_plan_pptx.js <path-to-pptx-skill>/scripts/apply_theme.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.argv[2]);

const OUT = path.join(__dirname, "Polaris-business-plan.pptx");
const THEME = {
  name: "Polaris", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "14213D", lt1: "FFFFFF", dk2: "2B3A55", lt2: "EEF1F5",
    accent1: "C8553D", accent2: "2A7F62", accent3: "E0A458", accent4: "5C6370",
    accent5: "8DA9C4", accent6: "B23A48", hlink: "2A7F62", folHlink: "5C6370" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Polaris business plan";
const C = pres.SchemeColor;

pres.defineSlideMaster({ title: "DARK", background: { color: C.text1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.4, fontSize: 48, bold: true, color: C.background1, fontFace: THEME.headFontFace }, text: "" } },
            { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.8, w: 11.7, h: 1.6, fontSize: 20, color: C.accent5 }, text: "" } }] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: C.background1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontSize: 36, bold: true, color: C.text1, fontFace: THEME.headFontFace }, text: "" } },
            { text: { text: "Polaris · business plan · draft 29 Nov 2026", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent4 } } }],
  slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent4 } });

const T = (s, t) => s.addText(t, { placeholder: "title" });
const box = (s, x, y, w, h, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill } });
const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, fontSize: 15, color: C.text1, valign: "top", margin: 8 }, o));
const card = (s, x, y, w, h, head, body, fill = C.background2, hc = C.accent1) => {
  box(s, x, y, w, h, fill);
  txt(s, [{ text: head, options: { bold: true, fontSize: 20, color: hc, breakLine: true, paraSpaceAfter: 6 } }, { text: body, options: { fontSize: 17 } }], { x, y, w, h, margin: 14 });
};
const bullets = (items) => items.map((t, i) => ({ text: t, options: { bullet: true, paraSpaceAfter: 6, breakLine: i < items.length - 1 } }));
const table = (s, rows, x, y, w, colW) => s.addTable(rows.map((r, i) => r.map(c => ({ text: c, options: {
  bold: i === 0, color: i === 0 ? C.background1 : C.text1, fill: { color: i === 0 ? C.text1 : (i % 2 ? C.background1 : C.background2) } } }))),
  { x, y, w, colW, fontSize: 16, rowH: 0.55, valign: "middle", fontFace: THEME.bodyFontFace, border: { type: "solid", pt: 0.5, color: "C9CED6" }, margin: 6 });

let s;
pres.addSection({ title: "Intro" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Intro" });
T(s, "Polaris");
s.addText("Shelter readiness and capacity-aware evacuation for civil protection, and protection for medical teams in war and disaster zones", { placeholder: "body" });
s.addNotes("Business plan deck. Built from docs/pitch/make_business_plan_pdf.py content. Numbers marked ESTIMATE or OPEN are unvalidated.");

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Intro" });
T(s, "Data first, people second");
txt(s, "After a drone strike or debris alert, Polaris shows the duty officer whether a shelter or route can still be used, for how long, how sure we are, and where people still fit.", { x: 0.6, y: 1.5, w: 7.2, h: 1.6, fontSize: 20 });
txt(s, bullets(["Free EU space data: Copernicus, Sentinel, Galileo", "Sensor nodes inside shelters and medical points", "Drone route checks before people move", "Offline on one laptop; works with GNSS jammed", "The human approves every high-risk action"]), { x: 0.6, y: 3.2, w: 7.2, h: 3.4, fontSize: 19 });
box(s, 8.4, 1.5, 4.3, 5.1, C.text1);
txt(s, [{ text: "Never \"safe\"", options: { bold: true, fontSize: 26, color: C.accent3, breakLine: true } },
        { text: "We show how long, how sure, and where there is room.", options: { fontSize: 18, color: C.background1 } }], { x: 8.6, y: 2.4, w: 3.9, h: 3, align: "left" });

pres.addSection({ title: "Problem" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem" });
T(s, "Shelters fail silently");
[["50.14%", "of Romania's 5,072 civil-protection shelters non-operational (Court of Accounts, 3 Apr 2025)"],
 ["7 of 206", "shelters functional in Galati county (Puterea, 21 Jan 2026)"],
 ["3", "people died outside a locked shelter in Kyiv, 1 Jun 2023"]].forEach(([n, l], i) => {
  const x = 0.6 + i * 4.15;
  box(s, x, 1.6, 3.85, 2.9, C.background2);
  txt(s, n, { x, y: 1.8, w: 3.85, h: 1.1, fontSize: 54, bold: true, color: C.accent1, fontFace: THEME.headFontFace, margin: 14 });
  txt(s, l, { x, y: 2.95, w: 3.85, h: 1.5, fontSize: 14, margin: 14 });
});
txt(s, bullets(["A shelter can become a trap: CO, gas, smoke, flooding, power loss, overcrowding", "Everyone goes to the nearest shelter, which overflows while others stay empty", "Medical teams follow routes nobody has checked since the event", "GNSS jamming makes GPS-trusting tools silently wrong"]), { x: 0.6, y: 4.8, w: 12.1, h: 2, fontSize: 15 });

pres.addSection({ title: "Solution" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
T(s, "Six layers, one offline screen");
[["Shelter nodes", "CO, gas, smoke, CO2, temperature, door, power, occupancy. Flood sensor: roadmap"],
 ["Route nodes", "Blocked-road and GNSS-interference reports along key roads"],
 ["Space data", "Copernicus EMS, Sentinel-1/2, Galileo positioning and alert pre-check"],
 ["Drone route check", "CLEAR / BLOCKED / UNSURE for each route before people move"],
 ["Decision engine", "Time margins that widen with stale data; capacity-limited assignment"],
 ["Officer console", "Human approves every evacuation; every decision logged"]].forEach(([h, b], i) => {
  card(s, 0.6 + (i % 3) * 4.15, 1.55 + Math.floor(i / 3) * 2.75, 3.85, 2.45, h, b);
});

pres.addSection({ title: "Market" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
T(s, "Who pays: civil protection first");
table(s, [["Who", "Role", "Need"],
  ["County ISU duty officer", "Main user", "Decide where people go; approve evacuations"],
  ["City hall civil-protection office", "Payer (shelter keys, 2026 repair law)", "Proof repaired shelters work every day"],
  ["ISU / IGSU", "Payer, platform licence", "County-wide readiness, fewer inspection trips"],
  ["Shelter staff, maintainers", "Secondary users", "Tally, local alarms, fault list"]], 0.6, 1.5, 12.1, [3.4, 3.9, 4.8]);
txt(s, "Rollout: Galati pilot → Tulcea, Braila, Constanta → Poland, the Baltics, Finland (50,500 shelters) and Lithuania (6,513).", { x: 0.6, y: 5.0, w: 12.1, h: 1, fontSize: 16 });

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
T(s, "Second segment: protective and medical only");
txt(s, "Military medical services, CIMIC units and NATO/EU missions, INGOs and humanitarian medical teams. Same product rules: no targeting, no counter-drone, no threat positions; the coordinator decides. The pitch stays civil.", { x: 0.6, y: 1.4, w: 12.1, h: 1.2, fontSize: 16 });
[["Military medical", "Monitored medical shelters; route check before moving casualties and supplies"],
 ["CIMIC, NATO / EU missions", "Shared picture of civilian shelters, capacity and condition"],
 ["INGOs, UN, ICRC, WHO EMT", "Sensors before a team deploys; gas, flood, power alarms in clinics"],
 ["Partners: INSO, INCAS Consulting", "Channels to NGOs and donors. Not contacted; INCAS unverified"]].forEach(([h, b], i) => {
  card(s, 0.6 + i * 3.1, 2.9, 2.85, 3.6, h, b);
});

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
T(s, "Market size (estimate)");
s.addChart(pres.charts.BAR, [{ name: "EUR m / year", labels: ["SOM: Galati pilot", "SAM: Romania", "TAM: RO + FI + LT"], values: [0.05, 2.3, 7.5] }], {
  x: 0.6, y: 1.5, w: 7.4, h: 5.1, barDir: "bar", chartColors: [THEME.colors.accent1], showValue: true, dataLabelPosition: "outEnd",
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 14, dataLabelFormatCode: "0.0#", catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 14, valAxisHidden: true,
  catAxisLabelColor: THEME.colors.dk1, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  showTitle: true, title: "Upper estimate, EUR million per year", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: THEME.colors.accent4 });
txt(s, [{ text: "A niche, government-procured market", options: { bold: true, fontSize: 18, color: C.accent1, breakLine: true } },
  { text: "SAM ≈ €1.4–2.3 m. Poland excluded (no shelter count found). Defence and humanitarian kits are OPEN and likely larger. Upside: verification of the money spent on shelter repairs.", options: { fontSize: 15 } }], { x: 8.4, y: 1.8, w: 4.3, h: 4.4 });

pres.addSection({ title: "Offer" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Offer" });
T(s, "What only the combination gives");
table(s, [["Customer job", "Promise", "Feature"],
  ["Keep people alive in a shelter", "Failing shelter flagged in seconds", "Gas/CO/smoke/flood/power sensors, re-assignment"],
  ["Avoid overcrowding", "Nobody sent past capacity", "Assignment re-solved on every event"],
  ["Send teams only where they can work", "Data first, people second", "Route nodes, drone verdict, time margin"],
  ["Decide under jamming", "Uncertainty shown, never hidden", "Margins widen with data age"],
  ["Alert the right people", "Check before sending", "Galileo EWSS/CAMF ellipse pre-check"]], 0.6, 1.5, 12.1, [3.7, 3.6, 4.8]);
txt(s, "Pitched as the integration, never \"first\".", { x: 0.6, y: 5.9, w: 12.1, h: 0.6, fontSize: 15, italic: true, color: C.accent4 });

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Offer" });
T(s, "Competitors cover pieces, not the whole");
table(s, [["Competitor", "Gap Polaris fills"],
  ["Everbridge", "Alerts people; no live shelter sensing or capacity routing"],
  ["Genasys (Protect EVAC, LRAD)", "No in-shelter sensors; zones, not shelter capacity"],
  ["Juvare WebEOC", "Staff-entered data; no sensors or routing"],
  ["Esri Emergency Shelter Mgmt", "Occupancy typed in by staff; no hazard checks"],
  ["Airthings, Kaiterra", "Offices, not shelters; no evacuation logic"],
  ["VACAN (Japan)", "Crowd-reported; no hazard sensing, not offline"],
  ["Dryad Networks", "Wildfire only; proves EU money funds sensor meshes"]], 0.6, 1.45, 12.1, [4.2, 7.9]);
txt(s, "From market research; a verified table with sources is being prepared.", { x: 0.6, y: 6.3, w: 12.1, h: 0.5, fontSize: 12, italic: true, color: C.accent4 });

pres.addSection({ title: "Business" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
T(s, "Revenue model (estimate)");
[["≈ €250", "per shelter node, installed"], ["≈ €120", "per shelter per year, software"], ["€20–40k", "per county per year, platform"]].forEach(([n, l], i) => {
  const x = 0.6 + i * 4.15;
  box(s, x, 1.5, 3.85, 2.2, C.text1);
  txt(s, n, { x, y: 1.65, w: 3.85, h: 1.1, fontSize: 44, bold: true, color: C.accent3, fontFace: THEME.headFontFace, margin: 14 });
  txt(s, l, { x, y: 2.8, w: 3.85, h: 0.8, fontSize: 15, color: C.background1, margin: 14 });
});
s.addChart(pres.charts.BAR, [{ name: "Revenue, EUR k", labels: ["2027 pilot", "2028 Galati county", "2029 three counties"], values: [24, 102, 270] }], {
  x: 0.6, y: 4.0, w: 8.0, h: 2.8, barDir: "col", chartColors: [THEME.colors.accent2], showValue: true, dataLabelPosition: "outEnd",
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 14, dataLabelFormatCode: "0", catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 14, valAxisHidden: true,
  catAxisLabelColor: THEME.colors.dk1, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  showTitle: true, title: "Scenario, upper end, EUR thousand", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: THEME.colors.accent4 });
txt(s, "Not a forecast: no buyer has agreed, costs are OPEN, field-kit pricing is OPEN.", { x: 8.9, y: 4.4, w: 3.8, h: 2, fontSize: 15, italic: true, color: C.accent4 });

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
T(s, "Go-to-market");
[["Dec 2026", "2-page summary and replay video to ISU Galati and City Hall"], ["Jan–Mar 2027", "Five buyer conversations, one tabletop exercise, price test"],
 ["Spring 2027", "Pilot in 5–10 Galati shelters; publish test logs"], ["2028+", "Galati county, neighbouring counties, Poland and the Baltics"]].forEach(([d, b], i) => {
  const x = 0.6 + i * 3.1;
  s.addShape(pres.shapes.OVAL, { x: x + 0.1, y: 1.7, w: 0.7, h: 0.7, fill: { color: C.accent1 }, line: { color: C.accent1 } });
  txt(s, String(i + 1), { x: x + 0.1, y: 1.7, w: 0.7, h: 0.7, fontSize: 20, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0 });
  txt(s, [{ text: d, options: { bold: true, fontSize: 18, color: C.text1, breakLine: true } }, { text: b, options: { fontSize: 15 } }], { x, y: 2.6, w: 2.85, h: 2.4 });
});
txt(s, "Funding: CASSINI prizes and incubation, ESA BIC, UCPM and ERDF grants, city hall repair budgets.", { x: 0.6, y: 5.4, w: 12.1, h: 0.8, fontSize: 15 });

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
T(s, "Risks and how we handle them");
[["Locations leak", "Encrypted nodes, offline console, medical locations never public"], ["Liability", "Never claim safety; human approves; full decision log"],
 ["Drift toward targeting", "Written rule and contract clauses: protective and medical only"], ["Export control", "Legal check before any non-EU defence sale (OPEN)"],
 ["Slow procurement", "Pilot below tender threshold; grants fund the gap"], ["Not certified", "Pair with certified gas/CO alarms first"]].forEach(([h, b], i) => {
  card(s, 0.6 + (i % 3) * 4.15, 1.55 + Math.floor(i / 3) * 2.75, 3.85, 2.45, h, b, C.background2, C.accent6);
});

pres.addSection({ title: "Close" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Close" });
T(s, "Next steps");
s.addText(bullets(["Build and test the flood sensor", "Book the first five buyer conversations", "Price one installed node for real", "Replace competitors with the verified table",
  "Team: Voicu Delia, Georgescu Gabriel, Tomescu Vlad"]), { placeholder: "body" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log(OUT);
})();
