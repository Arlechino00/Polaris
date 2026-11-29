// Build docs/pitch/Polaris-business-plan.pptx: a 6-slide, 2-3 minute pitch of the business plan (v1 base, BIZPLAN-2):
// problem, solution, competitors, clients, team. The PDF holds the full plan; the demo video shows the product.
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

const OUT = process.env.PPTX_OUT || path.join(__dirname, "Polaris-business-plan.pptx");
// The 60 s demo, embedded on its own slide after Solution when the file is present (DEMO_VIDEO overrides the path).
const DEMO = process.env.DEMO_VIDEO || path.join(__dirname, "media", "polaris-demo-60s.mp4");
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
            { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.75, w: 8.2, h: 1.2, fontSize: 18, color: "C9D3DC", valign: "top", align: "left" }, text: "" } } ] });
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
  // ================================================================ 1. cover (who we are, in one line)
  pres.addSection({ title: "Pitch" });
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Pitch" });
  s.addImage({ path: IMG("polaris-lockup-reverse.png"), x: 0.8, y: 0.9, w: 4.2, h: 4.2 * 514 / 1600, altText: "Polaris logo" });
  s.addText("Know before anyone moves", { placeholder: "title" });
  s.addText("Protected passage and shelter for medical teams and civilians in strike, war and disaster zones", { placeholder: "body" });
  img(s, "map-sentinel2.jpg", 9.3, 0.9, 3.4, 3.4 * 885 / 1058, "Console map on the Sentinel-2 scene of 22 Nov 2026", false);
  txt(s, "Console on sample data (SCENARIO) over Copernicus Sentinel-2, 22 Nov 2026", { x: 9.3, y: 0.95 + 3.4 * 885 / 1058, w: 3.4, h: 0.6, fontSize: 10, color: "C9D3DC" });
  txt(s, "Voicu Delia · Georgescu Gabriel · Tomescu Vlad", { x: 0.8, y: 6.35, w: 8, h: 0.35, fontSize: 14, bold: true, color: C.background1 });
  s.addNotes("~20 s. Polaris tells a coordinator, before anyone moves, whether a route, shelter or site can still be used, for how long, and how sure we are.");

  // ================================================================ 2. problem: shelters and medical teams, sourced figures only
  // Shelters: Court of Accounts and Puterea (plan refs coa, puterea). Medical: WHO Europe 8 May 2026 and SHCC / Insecurity
  // Insight 2025 Ukraine brief, quotes checked in docs/research/medical-teams-sent-blind.md (F1, F3).
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Pitch" });
  head(s, "PROBLEM", "Shelters fail, and medics are hit on the way");
  const rowLabel = async (ic, h, b, y) => {
    await badge(s, ic, 0.6, y + 0.05, 0.62);
    txt(s, h, { x: 1.4, y: y + 0.05, w: 2.3, h: 0.62, fontSize: 18, bold: true, valign: "middle" });
    txt(s, b, { x: 0.6, y: y + 0.85, w: 3.1, h: 1.3, fontSize: 14, color: C.text2 });
  };
  await rowLabel("FaHouseCircleExclamation", "Shelters", "A shelter can become a trap: CO, gas, smoke, flooding, power loss, overcrowding. Nobody sees which ones still work.", 1.65);
  stat(s, "~50 %", "of Romania's civil-protection shelters are non-operational", "Court of Accounts, 3 Apr 2025", 4.0, 1.65, 4.3, 2.2, 38);
  stat(s, "7 of 206", "shelters fully functional in Galați county", "Puterea, 21 Jan 2026", 8.45, 1.65, 4.25, 2.2, 38);
  await rowLabel("FaTruckMedical", "Medical teams", "Ambulances and rescue teams move along routes nobody has checked since the last strike.", 4.15);
  stat(s, "3,000+", "WHO-verified attacks on health care in Ukraine since 2022", "WHO Europe, 8 May 2026", 4.0, 4.15, 2.8, 2.6, 38);
  stat(s, "1 in 5", "of them hit ambulances and other health vehicles", "WHO Europe, 8 May 2026", 6.95, 4.15, 2.8, 2.6, 38);
  stat(s, "110", "EMS attacks in 2025, many in double-tap strikes", "SHCC / Insecurity Insight, 2025", 9.9, 4.15, 2.8, 2.6, 38);
  s.addNotes("~30 s. About half of Romania's shelters do not work and nobody can see which: in Galați 7 of 206. Medical teams are hit on the way: WHO has verified more than 3,000 attacks on health care in Ukraine, one in five on ambulances, and 110 attacks on emergency medical services in 2025 alone, many in double-tap strikes on the same place. Sources: Court of Accounts 2025; Puterea 2026; WHO Europe 8 May 2026; SHCC/Insecurity Insight Ukraine 2025.");

  // ================================================================ 3. solution (+ a glimpse of the product; the demo video shows the rest)
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Pitch" });
  head(s, "SOLUTION", "Sensors and EU space data first, people second");
  const layers = [["FaHouseSignal", "Shelter and forward nodes", "Gas, CO, smoke, power, occupancy; placed ahead of teams on routes and sites"],
    ["FaSatellite", "Copernicus and Galileo", "EMS flood maps, Sentinel-1/2, GLO-30 terrain; Galileo OSNMA and alert pre-check"],
    ["FaHelicopter", "Drone checks", "CLEAR / BLOCKED / UNSURE for each route and site before people move"],
    ["FaUserShield", "One offline console", "Time margins that widen with stale data; the human approves every high-risk action"]];
  for (const [i, [ic, h, b]] of layers.entries()) {
    const y = 1.7 + i * 1.22;
    await badge(s, ic, 0.6, y + 0.05, 0.6);
    txt(s, [{ text: h, options: { bold: true, fontSize: 17, breakLine: true } }, { text: b, options: { fontSize: 14, color: C.text2 } }], { x: 1.4, y, w: 5.0, h: 1.1 });
  }
  img(s, "console.jpg", 6.8, 1.7, 5.9, 5.9 * 1000 / 1600, "Polaris console: land assessment of candidate sites over Sentinel-2");
  caption(s, "Console on sample data (SCENARIO): every candidate site checked by satellite, drone and sensors. Full walkthrough in the demo video.", 6.8, 1.75 + 5.9 * 1000 / 1600, 5.9);
  // Official logos of the two EU space programmes we use: Copernicus (copernicus.eu site logo, wordmark only) and Galileo (ESA, Wikimedia Commons).
  s.addImage({ path: IMG("logo-copernicus.png"), x: 6.8, y: 6.13, w: 0.75 * 1180 / 425, h: 0.75, altText: "Copernicus logo", objectName: "logo copernicus" });
  s.addImage({ path: IMG("logo-galileo.png"), x: 6.8 + 0.75 * 1180 / 425 + 0.35, y: 6.1, w: 0.8, h: 0.8, altText: "Galileo logo", objectName: "logo galileo" });
  rect(s, 0.6, 6.4, 5.8, 0.5, C.text1, "rule");
  txt(s, [{ text: "Never \"safe\". ", options: { bold: true, color: HEX.accent5 } }, { text: "How long, how sure, where there is room.", options: { color: C.background1 } }],
    { x: 0.8, y: 6.4, w: 5.5, h: 0.5, fontSize: 14, valign: "middle" });
  s.addNotes("~35 s. Four layers, one offline laptop. The screenshot: a candidate site checked by satellite, drone and sensors; the video shows the rest. We never say safe: we show how long, how sure, and where there is room.");

  // ================================================================ 4. competitors
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Pitch" });
  head(s, "COMPETITION", "Others cover pieces; Polaris combines them");
  table(s, [["Competitor", "What they don't do (on pages read)"],
    ["Shelter Capacity Manager, Veoci", "No in-shelter air/gas sensing, route evidence or offline use"],
    ["Everbridge, Genasys, WebEOC, Esri", "Staff-entered data; no in-shelter sensing or capacity routing"],
    ["RO-ALERT, Gdzie się ukryć, DSU app", "Alerts and citizen maps: no live occupancy, sensors or pre-send check"],
    ["NATO ACT Medical MVP, HeRAMS (WHO)", "No shelters, live sensors, road clearance or offline"]], 0.6, 1.7, 8.0, [3.4, 4.6], 14, 0.72);
  txt(s, "Verified 29 Nov 2026 (docs/research/competitors-verified.md). Pitched as the integration, never \"first\".", { x: 0.6, y: 5.45, w: 8.0, h: 0.4, fontSize: 11, italic: true, color: C.accent4 });
  const only = ["Sensing inside the shelter", "Capacity-limited assignment", "Route and site evidence", "Margins that widen with stale data", "Offline, works with GNSS jammed"];
  shadowed(s, 9.0, 1.7, 3.7, 4.15, "only polaris");
  txt(s, "Only Polaris combines", { x: 9.25, y: 1.9, w: 3.2, h: 0.45, fontSize: 17, bold: true, color: C.accent1 });
  for (const [i, t] of only.entries()) {
    await badge(s, "FaCheck", 9.25, 2.5 + i * 0.66, 0.38);
    txt(s, t, { x: 9.75, y: 2.5 + i * 0.66, w: 2.85, h: 0.38, fontSize: 14, valign: "middle" });
  }
  s.addNotes("~25 s. Each tool covers one part. None we checked combines sensing inside the shelter, capacity limits, route evidence, stale-data handling and offline use.");

  // ================================================================ 5. clients
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Pitch" });
  head(s, "CLIENTS", "Medical teams first, then civil and B2B");
  const seg = [["FaKitMedical", "1 · Medical and humanitarian", "Military medical, CIMIC / NATO and EU missions, INGOs, UN, ICRC, WHO EMT", "Monitored medical shelters; route check before moving casualties"],
    ["FaBuildingShield", "2 · Civil protection", "County ISU, city halls, IGSU. Pilot: ISU Galați + City Hall", "Shelter readiness, capacity-aware evacuation, alert pre-check"],
    ["FaHelmetSafety", "3 · B2B land-risk", "NGOs and rebuilders, real estate, infrastructure, insurers", "Site report: flooding, terrain, access (Copernicus)"]];
  for (const [i, [ic, h, who, what]] of seg.entries()) {
    const x = 0.6 + i * 4.15;
    shadowed(s, x, 1.7, 3.85, 3.05, `segment ${h}`);
    await badge(s, ic, x + 0.3, 1.95, 0.62);
    txt(s, h, { x: x + 1.05, y: 1.95, w: 2.7, h: 0.62, fontSize: 17, bold: true, valign: "middle" });
    txt(s, [{ text: who, options: { fontSize: 14, bold: true, breakLine: true, paraSpaceAfter: 6 } }, { text: what, options: { fontSize: 14, color: C.text2 } }], { x: x + 0.3, y: 2.75, w: 3.3, h: 1.9 });
  }
  stat(s, "€250 + €120/yr", "per node, installed, plus software", null, 0.6, 5.0, 3.85, 1.3, 26);
  stat(s, "€20–40k", "per county or mission per year, platform", null, 4.74, 5.0, 3.85, 1.3, 26);
  stat(s, "€1.4–2.3 m", "Romania civil market per year (SAM)", null, 8.88, 5.0, 3.85, 1.3, 26);
  txt(s, "All figures ESTIMATE; no buyer has agreed yet. Defence, humanitarian and B2B markets come on top (OPEN).", { x: 0.6, y: 6.45, w: 12.1, h: 0.35, fontSize: 11, italic: true, color: C.accent4 });
  s.addNotes("~30 s. Protective and medical only: no targeting, no counter-drone, no threat positions. Rollout Galați, then Tulcea, Brăila, Constanța, then Poland, the Baltics, Finland. Figures are estimates; no buyer has agreed yet.");

  // ================================================================ 6. team and ask
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Pitch" });
  txt(s, "TEAM AND NEXT STEPS", { x: 0.8, y: 0.5, w: 8, h: 0.3, fontSize: 11, bold: true, charSpacing: 2, color: HEX.accent5 });
  // Photos and experience lines are supplied by each person: placeholders until then (BIZPLAN-5).
  // Experience lines as each person supplied them (BIZPLAN-5); "[experience line]" until then.
  // Headshots supplied by each person (docs/pitch/assets/bizplan/team-*.jpg, square); a PHOTO placeholder until then.
  const PHOTOS = { "Voicu Delia": "team-voicu-delia.jpg", "Georgescu Gabriel": "team-georgescu-gabriel.jpg", "Tomescu Vlad": "team-tomescu-vlad.jpg" };
  const team = [["Voicu Delia", "Engine, sites, routes", "Financial sector, including automation"], ["Georgescu Gabriel", "Shelter nodes, gateway", "Embedded software engineer, experience in AI industry"], ["Tomescu Vlad", "Console, integration, pitch", "Java backend + frontend developer, 5 years in software"]];
  team.forEach(([n, role, exp], i) => {
    const x = 0.65 + i * 2.75, d = 1.7;
    if (PHOTOS[n]) s.addImage({ path: IMG(PHOTOS[n]), x: x + 0.3, y: 1.05, w: d, h: d, rounding: true, altText: `Photo of ${n}`, objectName: `photo ${n}` });
    else {
      s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: 1.05, w: d, h: d, fill: { color: "1C4766" }, line: { color: "C9D3DC", width: 1.5, dashType: "dash" }, objectName: `photo placeholder ${n}` });
      txt(s, "PHOTO", { x: x + 0.3, y: 1.05, w: d, h: d, fontSize: 12, bold: true, charSpacing: 2, color: "C9D3DC", align: "center", valign: "middle" });
    }
    txt(s, n, { x: x - 0.15, y: 2.9, w: 2.6, h: 0.4, fontSize: 17, bold: true, color: C.background1, align: "center" });
    txt(s, role, { x: x - 0.15, y: 3.3, w: 2.6, h: 0.35, fontSize: 12, bold: true, color: HEX.accent5, align: "center" });
    txt(s, exp || "[experience line]", { x: x - 0.15, y: 3.65, w: 2.6, h: 0.6, fontSize: 12, italic: !exp, color: exp ? C.background1 : "C9D3DC", align: "center" });
  });
  // Team awards as stated by Voicu Delia (BIZPLAN-5); exact names and years still to confirm.
  rect(s, 0.8, 4.35, 7.6, 0.85, "1C4766", "team awards");
  await badge(s, "FaTrophy", 0.95, 4.5, 0.55, C.accent5, "12324A");
  txt(s, [{ text: "Team awards  ", options: { bold: true, color: HEX.accent5 } }, { text: "2nd place in Romania, 11th CASSINI Hackathon · Techallenge award for indoor-monitoring sensors · EESTEC Olympics 14", options: { color: C.background1 } }],
    { x: 1.65, y: 4.35, w: 6.65, h: 0.85, fontSize: 13, valign: "middle" });
  txt(s, bullets(["A Galați pilot with ISU and City Hall", "First talks with a medical NGO and a military medical unit", "Build and test the flood sensor; price a field kit"], { color: C.background1 }),
    { x: 0.8, y: 5.45, w: 7.6, h: 1.5, fontSize: 16 });
  rect(s, 9.0, 1.05, 3.7, 3.2, "1C4766", "tagline card");
  txt(s, "How long.\nHow sure.\nWhere there's room.", { x: 9.3, y: 1.25, w: 3.2, h: 2.8, fontSize: 26, bold: true, color: C.background1, valign: "middle" });
  s.addImage({ path: IMG("polaris-lockup-reverse.png"), x: 9.3, y: 4.75, w: 3.1, h: 3.1 * 514 / 1600, altText: "Polaris logo" });
  s.addNotes("~25 s. Who we are, and the ask: an introduction to ISU Galați and City Hall for a pilot, and to a medical NGO. Each person replaces their PHOTO circle and [experience line] before submitting.");

  // ================================================================ 7. live demo: last slide, the 60 s video full bleed, no text
  // (the video's own captions say SCENARIO / SIMULATED). Blank layout so no footer or slide number sits on top.
  if (require("fs").existsSync(DEMO)) {
    s = pres.addSlide({ sectionTitle: "Pitch" });
    s.background = { color: "000000" };
    const cover = await sharp(IMG("console.jpg")).resize(1920, 1080, { fit: "cover" }).jpeg({ quality: 85 }).toBuffer(); // 16:9 poster, the screenshot is 16:10
    s.addMedia({ type: "video", path: DEMO, cover: "image/jpeg;base64," + cover.toString("base64"), x: 0, y: 0, w: 13.333, h: 7.5 });
    s.addNotes("~60 s. Play the demo: layers, shelters and their walks, sensor charts, the officer decides, the drone land assessment, adding a shelter and a medical point, the Galileo alert audit.");
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log(OUT);
})();
