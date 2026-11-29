// Build docs/pitch/Polaris-business-plan.pptx: the business plan (v1 base, BIZPLAN-2) as a visual deck.
// BIZPLAN-5: the pitch deck's look (navy, magenta accent, sand cards, real console screenshots).
// Run: NODE_PATH=<dir with pptxgenjs, react, react-dom, react-icons, sharp> \
//        node docs/pitch/make_business_plan_pptx.js <path-to-pptx-skill>/scripts/apply_theme.js
// Images: docs/pitch/assets/bizplan/ (console screenshots on sample data, labelled SCENARIO on screen).
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const fa = require("react-icons/fa6");
const sharp = require("sharp");
const { applyTheme } = require(process.argv[2]);

const OUT = path.join(__dirname, "Polaris-business-plan.pptx");
const IMG = (f) => path.join(__dirname, "assets", "bizplan", f);
// Colours from DESIGN.md / the pitch deck: navy chart ink, magenta overprint, sand cards, paper.
const THEME = {
  name: "Polaris", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "12324A", lt1: "FFFFFF", dk2: "4A5F70", lt2: "F3F6F5",
    accent1: "B0257D", accent2: "1E7B48", accent3: "EFE8DC", accent4: "6B7C8A",
    accent5: "D9A400", accent6: "C8102E", hlink: "B0257D", folHlink: "6B7C8A" },
};
const HEX = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Polaris business plan";
pres.author = "Voicu Delia, Georgescu Gabriel, Tomescu Vlad";
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({ title: "DARK", background: { color: C.text1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 3.1, w: 8.2, h: 1.6, fontSize: 40, bold: true, color: C.background1, valign: "top", align: "left" }, text: "" } },
            { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.75, w: 8.2, h: 1.2, fontSize: 18, color: "C9D3DC", valign: "top", align: "left" }, text: "" } },
            { text: { text: "12TH CASSINI HACKATHON · GALAȚI · 29 NOV 2026", options: { x: 0.8, y: 6.85, w: 7, h: 0.3, fontSize: 9, bold: true, charSpacing: 1, color: "C9D3DC" } } }] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: C.background2 },
  objects: [{ placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.38, w: 9, h: 0.3, fontSize: 11, bold: true, charSpacing: 2, color: C.accent1, margin: 0, align: "left" }, text: "" } },
            { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.68, w: 12.1, h: 0.75, fontSize: 30, bold: true, color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
            { text: { text: "POLARIS · BUSINESS PLAN · 29 NOV 2026", options: { x: 0.6, y: 7.02, w: 6, h: 0.25, fontSize: 9, bold: true, charSpacing: 1, color: C.accent4, margin: 0 } } }],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 9, color: C.accent4, align: "right" } });

// ---------------------------------------------------------------- helpers
const head = (s, kicker, title) => { s.addText(kicker, { placeholder: "kicker" }); s.addText(title, { placeholder: "title" }); };
const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, fontSize: 15, color: C.text1, valign: "top", margin: 0 }, o));
const rect = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: name });
const shadowed = (s, x, y, w, h, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: C.background1 }, line: { color: "DDE3E7", width: 0.75 },
  shadow: { type: "outer", color: "12324A", opacity: 0.12, blur: 8, offset: 2, angle: 90 }, objectName: name });
const img = (s, file, x, y, w, h, alt, frame = true) => {
  if (frame) shadowed(s, x - 0.06, y - 0.06, w + 0.12, h + 0.12, `frame ${alt}`);
  s.addImage({ path: IMG(file), x, y, w, h, altText: alt, objectName: alt });
};
const caption = (s, t, x, y, w) => txt(s, t, { x, y, w, h: 0.4, fontSize: 10, italic: true, color: C.accent4 });
const bullets = (items, o = {}) => items.map((t, i) => ({ text: t, options: Object.assign({ bullet: { indent: 16 }, paraSpaceAfter: 8, breakLine: i < items.length - 1 }, o) }));

const iconCache = {};
async function icon(name, color = "FFFFFF") {
  const key = name + color;
  if (!iconCache[key]) {
    const Cmp = fa[name] || fa.FaCircle;
    const svg = renderToStaticMarkup(React.createElement(Cmp, { color: "#" + color, size: 256 }));
    iconCache[key] = "image/png;base64," + (await sharp(Buffer.from(svg)).png().toBuffer()).toString("base64");
  }
  return iconCache[key];
}
// The motif: an icon in a magenta circle.
async function badge(s, name, x, y, d = 0.62, fill = C.accent1, color = "FFFFFF") {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: `badge ${name}` });
  const p = d * 0.25;
  s.addImage({ data: await icon(name, color), x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, altText: name.replace(/^Fa/, "") + " icon" });
}
const stat = (s, n, label, src, x, y, w, h, numSize = 46) => {
  rect(s, x, y, w, h, C.accent3, `stat ${n}`);
  txt(s, n, { x: x + 0.3, y: y + 0.25, w: w - 0.6, h: numSize / 60, fontSize: numSize, bold: true, color: C.text1 });
  txt(s, label, { x: x + 0.3, y: y + 0.3 + numSize / 60, w: w - 0.6, h: h - 0.75 - numSize / 60, fontSize: 15, color: C.text1 });
  if (src) txt(s, src, { x: x + 0.3, y: y + h - 0.42, w: w - 0.6, h: 0.3, fontSize: 10, color: C.accent4 });
};
const table = (s, rows, x, y, w, colW, fontSize = 14, rowH = 0.5) => s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: {
  bold: i === 0 || j === 0, color: i === 0 ? C.background1 : C.text1, fill: { color: i === 0 ? C.text1 : (i % 2 ? C.background1 : C.accent3) } } }))),
  { x, y, w, colW, fontSize, rowH, valign: "middle", border: { type: "solid", pt: 0.5, color: "DDE3E7" }, margin: [4, 10, 4, 10] });

(async () => {
  let s;
  // ================================================================ 1. cover
  pres.addSection({ title: "Intro" });
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Intro" });
  s.addImage({ path: IMG("polaris-lockup-reverse.png"), x: 0.8, y: 0.9, w: 4.2, h: 4.2 * 514 / 1600, altText: "Polaris logo" });
  s.addText("Business plan", { placeholder: "title" });
  s.addText("Protected passage and shelter for medical teams and civilians in strike, war and disaster zones", { placeholder: "body" });
  img(s, "map-sentinel2.jpg", 9.3, 0.9, 3.4, 3.4 * 885 / 1058, "Console map on the Sentinel-2 scene of 22 Nov 2026", false);
  txt(s, "Console on sample data (SCENARIO) over Copernicus Sentinel-2, 22 Nov 2026", { x: 9.3, y: 0.95 + 3.4 * 885 / 1058, w: 3.4, h: 0.6, fontSize: 10, color: "C9D3DC" });
  s.addNotes("Business plan deck (BIZPLAN-5 redesign). Content follows docs/pitch/make_business_plan_pdf.py (v1 base, BIZPLAN-2). Numbers marked ESTIMATE or OPEN are unvalidated.");

  // ================================================================ 2. data first
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Intro" });
  head(s, "WHAT POLARIS DOES", "Data first, people second");
  txt(s, "Before anyone moves, Polaris shows a coordinator whether a route, shelter or site can still be used, for how long, and how sure we are.", { x: 0.6, y: 1.65, w: 5.4, h: 1.3, fontSize: 18 });
  const pts = [["FaSatellite", "Free EU space data: Copernicus, Sentinel, Galileo"], ["FaTowerBroadcast", "Forward nodes ahead of teams; nodes inside shelters"],
    ["FaRoute", "Drone route checks before people move"], ["FaWifi", "Offline on one laptop; works with GNSS jammed"], ["FaUserCheck", "The human approves every high-risk action"]];
  for (const [i, [ic, t]] of pts.entries()) {
    await badge(s, ic, 0.6, 3.05 + i * 0.68, 0.48);
    txt(s, t, { x: 1.25, y: 3.05 + i * 0.68, w: 4.8, h: 0.48, fontSize: 15, valign: "middle" });
  }
  img(s, "console.jpg", 6.5, 1.65, 6.2, 6.2 * 1000 / 1600, "Polaris officer console, Sites tab with the land assessment");
  rect(s, 6.5, 5.85, 6.2, 0.95, C.text1, "rule card");
  txt(s, [{ text: "Never \"safe\". ", options: { bold: true, color: HEX.accent5 } }, { text: "We show how long, how sure, and where there is room.", options: { color: C.background1 } }],
    { x: 6.75, y: 5.85, w: 5.8, h: 0.95, fontSize: 17, valign: "middle" });

  // ================================================================ 3. problem
  pres.addSection({ title: "Problem" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem" });
  head(s, "PROBLEM", "Shelters fail silently");
  stat(s, "50.14 %", "of Romania's 5,072 civil-protection shelters are non-operational", "Court of Accounts, 3 Apr 2025", 0.6, 1.65, 3.85, 2.55);
  stat(s, "7 of 206", "shelters functional in Galați county", "Puterea, 21 Jan 2026", 4.74, 1.65, 3.85, 2.55);
  stat(s, "3", "people died outside a locked shelter in Kyiv", "1 Jun 2023", 8.88, 1.65, 3.85, 2.55);
  const prob = [["FaSkullCrossbones", "A shelter can become a trap: CO, gas, smoke, flooding, power loss, overcrowding"], ["FaPeopleGroup", "Everyone goes to the nearest shelter, which overflows while others stay empty"],
    ["FaKitMedical", "Medical teams are sent blind along routes nobody has checked"], ["FaSatelliteDish", "GNSS jamming makes GPS-trusting tools silently wrong"]];
  for (const [i, [ic, t]] of prob.entries()) {
    const x = 0.6 + (i % 2) * 6.15, y = 4.65 + Math.floor(i / 2) * 1.05;
    await badge(s, ic, x, y, 0.55);
    txt(s, t, { x: x + 0.75, y, w: 5.2, h: 0.75, fontSize: 15, valign: "middle" });
  }

  // ================================================================ 4. solution
  pres.addSection({ title: "Solution" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  head(s, "SOLUTION", "Six layers, one offline screen");
  const layers = [["FaHouseSignal", "Shelter nodes", "CO, gas, smoke, CO2, temperature, door, power, occupancy. Flood sensor: roadmap"],
    ["FaTowerBroadcast", "Forward nodes", "Placed along routes and sites before teams move: blocked road, gas, smoke, GNSS interference"],
    ["FaSatellite", "Space data", "Copernicus EMS, Sentinel-1/2, Galileo positioning and alert pre-check"],
    ["FaHelicopter", "Drone route check", "CLEAR / BLOCKED / UNSURE for each route before people move"],
    ["FaGears", "Decision engine", "Time margins that widen with stale data; capacity-limited assignment"],
    ["FaUserShield", "Officer console", "Human approves every evacuation; every decision logged"]];
  for (const [i, [ic, h, b]] of layers.entries()) {
    const x = 0.6 + (i % 3) * 4.15, y = 1.75 + Math.floor(i / 3) * 2.5;
    shadowed(s, x, y, 3.85, 2.25, `layer ${h}`);
    await badge(s, ic, x + 0.3, y + 0.3, 0.62);
    txt(s, h, { x: x + 1.1, y: y + 0.3, w: 2.55, h: 0.62, fontSize: 19, bold: true, valign: "middle" });
    txt(s, b, { x: x + 0.3, y: y + 1.05, w: 3.3, h: 1.05, fontSize: 14, color: C.text2 });
  }

  // ================================================================ 5. product: land assessment
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  head(s, "PRODUCT", "Every site is checked by satellite, drone and sensors");
  img(s, "land-assessment.jpg", 0.75, 1.7, 3.0, 3.0 * 863 / 538, "Sites tab: land assessment of candidate sites");
  img(s, "map-sentinel2.jpg", 4.45, 1.7, 4.4, 4.4 * 885 / 1058, "Console map over the Sentinel-2 scene of 22 Nov 2026");
  caption(s, "Console on sample data (SCENARIO). Background: Copernicus Sentinel-2 L2A, 22 Nov 2026, 0 % cloud.", 4.45, 1.75 + 4.4 * 885 / 1058, 4.4);
  const src = [["FaSatellite", "Satellite", "Hazard zone, flooding (Copernicus EMS, Sentinel-1) and terrain (GLO-30)"],
    ["FaHelicopter", "Drone", "On-site look on a Galileo OSNMA-authenticated fix; drops a sensor"],
    ["FaHouseSignal", "Sensors", "Air and fire: gas, CO and smoke from shelter and dropped nodes"]];
  for (const [i, [ic, h, b]] of src.entries()) {
    const y = 1.75 + i * 1.6;
    await badge(s, ic, 9.25, y, 0.58);
    txt(s, [{ text: h, options: { bold: true, fontSize: 18, breakLine: true } }, { text: b, options: { fontSize: 14, color: C.text2 } }], { x: 10.0, y: y - 0.04, w: 2.75, h: 1.45 });
  }
  txt(s, "Each risk shows CLEAR, RISK, PENDING or NOT CHECKED, with its source. The coordinator approves the site.", { x: 9.25, y: 6.45, w: 3.5, h: 0.5, fontSize: 11, italic: true, color: C.accent4 });

  // ================================================================ 6. priority market
  pres.addSection({ title: "Market" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
  head(s, "MARKET · PRIORITY", "Protecting medical teams");
  const med = [["FaKitMedical", "Military medical", "Monitored medical shelters; route check before moving casualties and supplies"],
    ["FaHandshake", "CIMIC, NATO / EU missions", "Shared picture of civilian shelters, capacity and condition"],
    ["FaHandHoldingMedical", "INGOs, UN, ICRC, WHO EMT", "Sensors before a team deploys; gas, flood, power alarms in clinics"],
    ["FaLink", "Potential partners: INSO, INCAS", "Channels to NGOs and donors. Not contacted; INCAS unverified"]];
  for (const [i, [ic, h, b]] of med.entries()) {
    const x = 0.6 + i * 3.1;
    shadowed(s, x, 1.7, 2.85, 3.5, `segment ${h}`);
    await badge(s, ic, x + 0.3, 2.0, 0.7);
    txt(s, h, { x: x + 0.3, y: 2.9, w: 2.3, h: 0.75, fontSize: 17, bold: true });
    txt(s, b, { x: x + 0.3, y: 3.7, w: 2.3, h: 1.4, fontSize: 14, color: C.text2 });
  }
  rect(s, 0.6, 5.5, 12.1, 0.75, C.text1, "scope rule");
  await badge(s, "FaShieldHalved", 0.8, 5.6, 0.55, C.accent1);
  txt(s, "Protective and medical only: no targeting, no counter-drone, no threat positions. The coordinator decides. The pitch materials stay civil.", { x: 1.55, y: 5.5, w: 11, h: 0.75, fontSize: 15, color: C.background1, valign: "middle" });
  txt(s, "Budget routes to verify: defence procurement, EU SAFE, NATO DIANA, EDF, ECHO, UCPM / rescEU.", { x: 0.6, y: 6.45, w: 12.1, h: 0.35, fontSize: 12, italic: true, color: C.accent4 });

  // ================================================================ 7. civil and B2B
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
  head(s, "MARKET · CIVIL AND B2B", "Civil protection and land-risk reports");
  const buyers = [["FaBuildingShield", "County ISU, city halls, IGSU", "Shelter readiness, capacity-aware evacuation, alert pre-check. Pilot: ISU Galați + City Hall"],
    ["FaIndustry", "Security firms, infrastructure operators", "Site and staff shelter monitoring; route risk before moves"],
    ["FaHelmetSafety", "Construction and real-estate developers", "Land-risk report: flood history, ground motion, access (Copernicus)"],
    ["FaFileShield", "Insurers, post-conflict rebuilders", "Site-risk data feed, portfolio screening"]];
  for (const [i, [ic, h, b]] of buyers.entries()) {
    const y = 1.7 + i * 1.05;
    await badge(s, ic, 0.6, y + 0.1, 0.6);
    txt(s, h, { x: 1.4, y, w: 3.6, h: 0.8, fontSize: 16, bold: true, valign: "middle" });
    txt(s, b, { x: 5.1, y, w: 7.6, h: 0.8, fontSize: 15, color: C.text2, valign: "middle" });
  }
  rect(s, 0.6, 6.0, 12.1, 0.8, C.accent3, "rollout");
  await badge(s, "FaMapLocationDot", 0.8, 6.11, 0.58);
  txt(s, "Rollout: Galați → Tulcea, Brăila, Constanța → Poland, the Baltics, Finland. The land-risk report reuses our pipeline, so it can earn early while procurement runs.", { x: 1.6, y: 6.0, w: 11, h: 0.8, fontSize: 14, valign: "middle" });

  // ================================================================ 8. market size
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Market" });
  head(s, "MARKET SIZE · ESTIMATE", "A niche, government-procured market");
  s.addChart(pres.charts.BAR, [{ name: "EUR m / year", labels: ["SOM: Galați pilot", "SAM: Romania", "TAM: RO + FI + LT"], values: [0.05, 2.3, 7.5] }], {
    x: 0.6, y: 1.7, w: 7.4, h: 4.9, barDir: "bar", chartColors: [HEX.accent1], showValue: true, dataLabelPosition: "outEnd", barGapWidthPct: 60,
    dataLabelFontFace: "+mn-lt", dataLabelFontSize: 16, dataLabelFontBold: true, dataLabelColor: HEX.dk1, dataLabelFormatCode: "€0.0#\" m\"",
    catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 15, catAxisLabelColor: HEX.dk1, valAxisHidden: true, catAxisLineShow: false,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Upper estimate, EUR million per year", titleFontFace: "+mn-lt", titleFontSize: 13, titleColor: HEX.accent4 });
  stat(s, "€1.4–2.3 m", "SAM, Romania, per year", "ESTIMATE", 8.5, 1.7, 4.2, 2.1, 36);
  txt(s, bullets(["Poland excluded: no shelter count found", "Defence, humanitarian and B2B lines are OPEN and likely larger", "Upside: verifying the money spent on shelter repairs"]),
    { x: 8.5, y: 4.15, w: 4.2, h: 2.4, fontSize: 15 });

  // ================================================================ 9. offer
  pres.addSection({ title: "Offer" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Offer" });
  head(s, "OFFER", "What only the combination gives");
  table(s, [["Customer job", "Promise", "Feature"],
    ["Keep people alive in a shelter", "Failing shelter flagged in seconds", "Gas/CO/smoke/flood/power sensors, re-assignment"],
    ["Avoid overcrowding", "Nobody sent past capacity", "Assignment re-solved on every event"],
    ["Send teams only where they can work", "Data first, people second", "Route nodes, drone verdict, time margin"],
    ["Decide under jamming", "Uncertainty shown, never hidden", "Margins widen with data age"],
    ["Alert the right people", "Check before sending", "Galileo EWSS/CAMF ellipse pre-check"]], 0.6, 1.7, 8.1, [2.7, 2.5, 2.9], 13, 0.72);
  img(s, "decide.jpg", 9.2, 1.7, 3.45, 3.45 * 700 / 503, "Decide tab: evacuation request and second opinion");
  caption(s, "Decide tab (SCENARIO): the officer approves; the model and a second opinion are shown, never pre-selected.", 9.2, 1.75 + 3.45 * 700 / 503, 3.45);
  txt(s, "Pitched as the integration, never \"first\".", { x: 0.6, y: 6.2, w: 8.1, h: 0.4, fontSize: 15, italic: true, color: C.accent1, bold: true });

  // ================================================================ 10. competitors
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Offer" });
  head(s, "COMPETITION", "Competitors cover pieces, not the whole");
  table(s, [["Competitor", "Gap vs Polaris (not described on pages read)"],
    ["Shelter Capacity Manager (Pragmatic Works)", "In-shelter air/gas, confidence, route evidence, offline"],
    ["Veoci", "Assignment re-solve, sensors, route evidence, offline"],
    ["Gdzie się ukryć (Poland), DSU app (Romania)", "Citizen maps: no live occupancy, sensors or assignment"],
    ["RO-ALERT", "Sends alerts; no pre-send area check, shelter or route data"],
    ["Everbridge, Genasys, WebEOC, Esri", "Staff-entered data; no in-shelter sensing or capacity routing"],
    ["NATO ACT Medical Management MVP", "No shelters, air/gas, road clearance or offline"],
    ["HeRAMS (WHO)", "No live sensors, assignment or route evidence"]], 0.6, 1.7, 12.1, [4.8, 7.3], 14, 0.56);
  txt(s, "Verified 29 Nov 2026 (docs/research/competitors-verified.md). No verified B2B land-risk competitor found (OPEN).", { x: 0.6, y: 6.45, w: 12.1, h: 0.35, fontSize: 11, italic: true, color: C.accent4 });

  // ================================================================ 11. revenue
  pres.addSection({ title: "Business" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
  head(s, "REVENUE MODEL · ESTIMATE", "Paid per node, licensed per county or mission");
  stat(s, "€250", "per node, installed, + €120 / yr software", null, 0.6, 1.7, 3.85, 1.85, 40);
  stat(s, "€20–40k", "per county or mission per year, platform", null, 4.74, 1.7, 3.85, 1.85, 40);
  stat(s, "OPEN", "field kits (target €15–50k), land-risk reports", null, 8.88, 1.7, 3.85, 1.85, 40);
  s.addChart(pres.charts.BAR, [{ name: "Revenue, EUR k", labels: ["2027 pilot", "2028 Galați county", "2029 three counties"], values: [24, 102, 270] }], {
    x: 0.6, y: 3.85, w: 7.9, h: 3.0, barDir: "col", chartColors: [HEX.dk1], showValue: true, dataLabelPosition: "outEnd", barGapWidthPct: 70,
    dataLabelFontFace: "+mn-lt", dataLabelFontSize: 15, dataLabelFontBold: true, dataLabelColor: HEX.dk1, dataLabelFormatCode: "€0\"k\"",
    catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 14, catAxisLabelColor: HEX.dk1, valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Civil scenario, upper end, EUR thousand", titleFontFace: "+mn-lt", titleFontSize: 13, titleColor: HEX.accent4 });
  txt(s, "Civil scenario only, not a forecast: no buyer has agreed and costs are OPEN. Defence and B2B lines come on top once validated.", { x: 8.9, y: 4.4, w: 3.8, h: 2, fontSize: 15, italic: true, color: C.accent4 });

  // ================================================================ 12. go-to-market
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
  head(s, "GO-TO-MARKET", "From one Galați pilot to the eastern flank");
  const gtm = [["Now – Mar 2027", "Talks with ISU, a medical NGO, a military medical unit, two B2B firms"], ["2027", "Galați civil pilot; first land-risk reports; field exercise with a medical team"],
    ["2028", "Rugged field kit; NATO DIANA or EDF application"], ["2028+", "Poland and the Baltics; defence primes as partners"]];
  s.addShape(pres.shapes.LINE, { x: 1.0, y: 2.25, w: 11.2, h: 0, line: { color: HEX.accent1, width: 2, dashType: "dash" }, objectName: "timeline" });
  gtm.forEach(([d, b], i) => {
    const x = 0.6 + i * 3.1;
    s.addShape(pres.shapes.OVAL, { x: x + 0.1, y: 1.9, w: 0.7, h: 0.7, fill: { color: C.accent1 }, line: { color: C.background2, width: 3 }, objectName: `step ${i + 1}` });
    txt(s, String(i + 1), { x: x + 0.1, y: 1.9, w: 0.7, h: 0.7, fontSize: 20, bold: true, color: C.background1, align: "center", valign: "middle" });
    shadowed(s, x, 2.95, 2.85, 2.4, `stage ${d}`);
    txt(s, [{ text: d, options: { bold: true, fontSize: 18, breakLine: true, paraSpaceAfter: 6 } }, { text: b, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.25, y: 3.15, w: 2.4, h: 2.1 });
  });
  rect(s, 0.6, 5.75, 12.1, 0.8, C.accent3, "funding");
  await badge(s, "FaEuroSign", 0.8, 5.86, 0.58);
  txt(s, "Funding: CASSINI prizes and incubation, ESA BIC, UCPM and ERDF grants, EU SAFE where eligible, NATO DIANA (OPEN).", { x: 1.6, y: 5.75, w: 11, h: 0.8, fontSize: 15, valign: "middle" });

  // ================================================================ 13. risks
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Business" });
  head(s, "RISKS", "Risks and how we handle them");
  const risks = [["FaLock", "Locations leak", "Encrypted nodes, offline console, medical locations never public"], ["FaScaleBalanced", "Liability", "Never claim safety; human approves; full decision log"],
    ["FaBan", "Drift toward targeting", "Written rule and contract clauses: protective and medical only"], ["FaPassport", "Export control", "Legal check before any non-EU defence sale (OPEN)"],
    ["FaHourglassHalf", "Slow procurement", "Pilot below tender threshold; grants fund the gap"], ["FaCertificate", "Not certified", "Pair with certified gas/CO alarms first"]];
  for (const [i, [ic, h, b]] of risks.entries()) {
    const x = 0.6 + (i % 3) * 4.15, y = 1.75 + Math.floor(i / 3) * 2.5;
    shadowed(s, x, y, 3.85, 2.25, `risk ${h}`);
    await badge(s, ic, x + 0.3, y + 0.3, 0.62, C.text1);
    txt(s, h, { x: x + 1.1, y: y + 0.3, w: 2.55, h: 0.62, fontSize: 19, bold: true, valign: "middle" });
    txt(s, b, { x: x + 0.3, y: y + 1.05, w: 3.3, h: 1.05, fontSize: 14, color: C.text2 });
  }

  // ================================================================ 14. team
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Close" });
  head(s, "TEAM", "The team");
  // Roles as on the pitch deck's cover. Photos and experience lines are supplied by each person (BIZPLAN-5): placeholders until then.
  const team = [["Voicu Delia", "Engine, sites, routes"], ["Georgescu Gabriel", "Shelter nodes, gateway"], ["Tomescu Vlad", "Console, integration, pitch"]];
  team.forEach(([n, role], i) => {
    const x = 0.95 + i * 4.0, d = 2.6;
    s.addShape(pres.shapes.OVAL, { x: x + 0.35, y: 1.75, w: d, h: d, fill: { color: C.accent3 }, line: { color: HEX.accent4, width: 1.5, dashType: "dash" }, objectName: `photo placeholder ${n}` });
    txt(s, "PHOTO", { x: x + 0.35, y: 1.75, w: d, h: d, fontSize: 14, bold: true, charSpacing: 2, color: C.accent4, align: "center", valign: "middle" });
    txt(s, n, { x, y: 4.6, w: 3.3, h: 0.5, fontSize: 22, bold: true, align: "center" });
    txt(s, role, { x, y: 5.1, w: 3.3, h: 0.4, fontSize: 15, color: C.accent1, bold: true, align: "center" });
    txt(s, "[experience line]", { x, y: 5.55, w: 3.3, h: 0.8, fontSize: 14, italic: true, color: C.accent4, align: "center" });
  });
  s.addNotes("Placeholders: each person replaces the PHOTO circle with their headshot (right-click > Change Picture, or insert and crop to a circle) and writes their own experience line. Do not invent experience.");

  // ================================================================ 15. next steps
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Close" });
  s.addImage({ path: IMG("polaris-lockup-reverse.png"), x: 0.8, y: 0.9, w: 3.2, h: 3.2 * 514 / 1600, altText: "Polaris logo" });
  s.addText("Next steps", { placeholder: "title" });
  txt(s, bullets(["Build and test the flood sensor", "First buyer talks in all three segments", "Price one node and one field kit for real", "Legal opinion on dual-use and defence sales"], { color: C.background1 }),
    { x: 0.8, y: 4.4, w: 7.5, h: 2.2, fontSize: 18 });
  rect(s, 9.0, 3.1, 3.7, 2.6, "1C4766", "tagline card");
  txt(s, "How long.\nHow sure.\nWhere there's room.", { x: 9.3, y: 3.3, w: 3.2, h: 2.2, fontSize: 24, bold: true, color: C.background1, valign: "middle" });

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log(OUT);
})();
