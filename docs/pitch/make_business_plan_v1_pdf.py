"""Build v1 (7-page) plan: docs/pitch/Polaris-business-plan-v1-7page.pdf (run: python docs/pitch/make_business_plan_v1_pdf.py)."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

OUT = Path(__file__).with_name("Polaris-business-plan-v1-7page.pdf")
NAVY, ACCENT, GREY = colors.HexColor("#14213D"), colors.HexColor("#C8553D"), colors.HexColor("#5C6370")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=NAVY, fontSize=17, spaceBefore=10, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=ACCENT, fontSize=12.5, spaceBefore=8, spaceAfter=4)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=9.6, leading=13.2, spaceAfter=5)
B = ParagraphStyle("B", parent=P, leftIndent=10, bulletIndent=0)
C = ParagraphStyle("C", parent=P, fontSize=8.4, leading=10.8, spaceAfter=0)
CB = ParagraphStyle("CB", parent=C, textColor=colors.white, fontName="Helvetica-Bold")
NOTE = ParagraphStyle("N", parent=P, fontSize=8.4, textColor=GREY)


def para(t): return Paragraph(t, P)
def bullets(items): return [Paragraph(i, B, bulletText="•") for i in items]


def table(rows, widths):
    data = [[Paragraph(c, CB if r == 0 else C) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F4F7")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9CED6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return [t, Spacer(1, 6)]


def footer(cv, doc):
    cv.saveState()
    cv.setFont("Helvetica", 7.5); cv.setFillColor(GREY)
    cv.drawString(18 * mm, 10 * mm, "Polaris business plan · draft 29 Nov 2026 · ESTIMATE / OPEN tags mark unvalidated content")
    cv.drawRightString(192 * mm, 10 * mm, str(doc.page))
    cv.restoreState()


s = []
s += [Paragraph("Polaris", ParagraphStyle("T", parent=H1, fontSize=30, spaceAfter=2)),
      Paragraph("Business plan: safe passage and protected shelter for people working in strike, war and disaster zones",
                ParagraphStyle("ST", parent=H2, fontSize=13, textColor=NAVY)),
      para("Draft of 29 Nov 2026, 12th CASSINI Hackathon, Challenge 2. Structured on the CASSINI Business Design Playbook "
           "(idea, customer, problem, offer, business, pitch). "
           "<b>Tags:</b> ESTIMATE = our number with its assumption; OPEN = no evidence yet; ROADMAP = not built. "
           "No buyer has been interviewed; every buyer statement is a hypothesis.")]

s += [Paragraph("1. Executive summary", H1),
      para("Polaris tells a coordinator, before anyone moves, <b>whether a route, a shelter or a site can still be used, for how long, "
           "and how sure we are</b>. It fuses free EU space data (Copernicus imagery and emergency maps, Galileo positioning and "
           "the Galileo emergency alert), drone route checks, and our own rugged sensor nodes placed ahead of people and inside shelters. "
           "It runs offline on one laptop, keeps working when GNSS is jammed, and leaves every high-risk decision to a human."),
      para("<b>Core mission (highest priority):</b> get medical teams to patients and keep them alive in emergency medical shelters "
           "during drone and missile strikes. Sensors go in <i>first</i>, so the data comes back before people are sent; sensors inside "
           "shelters detect gas, CO, smoke, flooding, power loss and over-crowding, so a shelter that has become a trap is flagged and its "
           "people are re-assigned."),
      para("<b>Who pays:</b> three segments built on one platform."),
      ] + table([
          ["Segment", "Buyers", "What they buy"],
          ["B2G civil", "County emergency inspectorates (ISU), city halls, EU UCPM / rescEU", "Shelter readiness, capacity-aware evacuation, alert pre-check"],
          ["B2G defence &amp; humanitarian", "Armed forces medical and CIMIC units, NATO/EU missions, UN agencies, ICRC, international NGOs (INGOs), medical NGOs (WHO EMT teams)",
           "Deployable sensor kits and console to protect medical teams and field hospitals in war and disaster zones"],
          ["B2B", "Private security firms, critical-infrastructure operators, construction &amp; real-estate developers, insurers",
           "Site and route risk: live monitoring, plus land-risk reports from historical and current EO data"],
      ], [32, 72, 70])

s += [Paragraph("2. The problem", H1),
      para("In a strike or disaster zone the most dangerous moment is the decision to send people. Today it is made from phone calls, "
           "old lists and imagery that is hours to days old. Satellites are too slow for the last 30 minutes; mentors with field experience "
           "told us crews scout routes by drone before moving."),
      ] + bullets([
          "<b>Medical teams are sent blind.</b> Ambulances and mobile teams follow routes nobody has checked since the last strike; "
          "second strikes on responders (\"double tap\") are a documented pattern. (Specific incident statistics: OPEN, to be sourced.)",
          "<b>Shelters fail silently.</b> In Romania the Court of Accounts (3 Apr 2025) found 2,543 of 5,072 civil-protection shelters "
          "non-operational (50.14%); Galati county has 206 shelters, 7 functional (Puterea, 21 Jan 2026). In Kyiv on 1 Jun 2023, "
          "3 people died outside a locked shelter.",
          "<b>A shelter can become a trap</b>: CO from generators, gas leaks, smoke, flooding from burst mains or rain, power loss, too many people.",
          "<b>Everyone goes to the nearest shelter</b>, which overflows while others stay empty.",
          "<b>GNSS is jammed</b> near conflict zones, so tools that trust GPS silently give wrong answers.",
      ])

s += [Paragraph("3. The solution", H1)] + table([
    ["Layer", "What it does", "Status"],
    ["Forward sensor nodes", "Dropped or placed along routes and at candidate sites before teams move: blocked road, gas, smoke, GNSS interference. Encrypted frames over a quiet radio link; silence itself is reported.", "Prototype (ESP32-S3), gateway and mesh sim built"],
    ["Shelter nodes", "Inside shelters and field medical tents: CO, gas, smoke, CO2, temperature, door, power, occupancy. <b>Flooding / water level</b> sensor.", "Built except flood sensor (ROADMAP)"],
    ["Space data", "Copernicus EMS and Sentinel-1 for flood and damage extent; Galileo for positioning and the EWSS/CAMF emergency alert pre-check.", "Built on Galati flood replay (EMSR758)"],
    ["Drone route check", "Drone frames give each route CLEAR / BLOCKED / UNSURE before people move.", "Built on sample frames"],
    ["Decision engine", "Time margin per place (widens when data is stale or GNSS jammed); capacity-limited assignment of people to shelters, re-solved on every event.", "Built, tested"],
    ["Coordinator console", "One offline screen; the human approves every evacuation and dispatch; every decision logged (EU AI Act oversight).", "Built"],
], [36, 102, 36]) + [
    para("<b>The rule we never break:</b> Polaris never says \"safe\". It shows how long, how sure, and where there is room.")]

s += [PageBreak(), Paragraph("4. Customers and markets", H1),
      Paragraph("4.1 B2G defence and humanitarian: medical teams in war and disaster zones (priority)", H2),
      para("This is the segment with the sharpest pain and the largest budgets. Our offer here is strictly <b>protective and "
           "non-kinetic</b>: it protects medical staff, casualties and civilians. It does not locate, track or target anyone."),
      ] + table([
          ["Buyer", "Use case", "Budget route (to verify)"],
          ["Armed forces medical services (Role 1–2 field medical care)", "Route check before casualty evacuation; sensor-monitored field hospital and medical shelter", "National defence procurement; EU SAFE loans (RO €16.6 bn plan); NATO DIANA accelerator (OPEN)"],
          ["CIMIC units, NATO / EU CSDP missions", "Civil–military cooperation: shared picture of shelters and safe corridors for civilians", "Mission budgets; European Defence Fund calls (OPEN)"],
          ["UN agencies, ICRC, WHO Emergency Medical Teams, medical NGOs", "Before deploying a team: forward sensors and drone check; inside clinics/shelters: gas, flood, power alarms", "ECHO humanitarian funding; donor grants; NGO procurement"],
          ["International NGOs (INGOs), e.g. MSF, IRC, Save the Children, Mercy Corps (examples, not contacted)", "Staff and patient safety in clinics, shelters and convoys: sensor-monitored sites, route check before moving teams and supplies, duty-of-care log", "Institutional donors (ECHO, national aid agencies); INGO security and operations budgets (OPEN)"],
          ["INSO (International NGO Safety Organisation), partner and channel", "Shares safety information with member NGOs in crisis countries; Polaris shelter and route status could feed its advisories, and INSO could reach INGOs for us", "Partnership, not a buyer yet (OPEN: not contacted)"],
          ["INCAS Consulting, partner and channel (UNVERIFIED: profile not researched)", "Consultancy working with humanitarian and conflict-affected programmes; could bring Polaris into its projects and introduce donors and INGOs", "Partnership or subcontract (OPEN: not contacted)"],
          ["Disaster response (floods, earthquakes)", "Same kit for flood zones: water level, blocked routes, shelter conditions", "UCPM / rescEU (€10.7 bn proposed 2028–34)"],
      ], [48, 66, 60]) + [
      para("<b>Why we can win:</b> a cheap, deployable kit (commodity parts, no cloud), works with GNSS jammed, honest about stale data, "
           "and is built on free EU space data, which matters for EU-funded buyers.")]

s += [Paragraph("4.2 B2G civil: civil protection and municipalities", H2),
      para("Starting market and pilot. First customer to pitch: <b>ISU Galati with Galati City Hall</b> (city holds the shelter keys and a 2026 law "
           "lets city halls fund shelter repairs). Then the eastern flank: Tulcea, Braila, Constanta, then Poland, the Baltics and Finland "
           "(Finland: 50,500 shelters; Lithuania: 6,513).")]

s += [Paragraph("4.3 B2B: private sector", H2)] + table([
    ["Buyer", "Need", "Polaris product"],
    ["Private security companies", "Protect staff and client sites in high-risk regions; duty of care", "Sensor kit + console subscription; route risk before moves"],
    ["Critical-infrastructure operators (energy, water, telecom)", "Staff shelters, site monitoring; EU CER and NIS2 resilience duties", "Shelter nodes + readiness reports"],
    ["Construction and real-estate developers", "Is this land safe to build on? Flood history, ground movement, access routes", "<b>Land-risk report</b> from historical and current Copernicus data (EMS flood maps, Sentinel-1, European Ground Motion Service)"],
    ["Insurers and reinsurers", "Price flood and conflict exposure of assets", "Site-risk data feed, portfolio screening"],
    ["NGOs and companies rebuilding post-conflict (e.g. Ukraine)", "Where to rebuild, which sites are reachable and usable", "Land-risk report + temporary site monitoring"],
], [48, 62, 64]) + [
    para("The land-risk report reuses the engine and data pipeline we already have (site screening, terrain, flood extent), so it is the "
         "cheapest line to start earning early, while long public procurement cycles run.")]

s += [Paragraph("4.4 Market size (ESTIMATE)", H2)] + table([
    ["Level", "Basis", "Size"],
    ["SOM: Galati pilot", "206 shelters + 1 county platform", "≈ €50k / year"],
    ["SAM: Romania civil", "5,072 shelters + 42 county platforms", "≈ €1.4–2.3 m / year"],
    ["TAM civil: eastern flank / Nordics", "RO + FI + LT = 62,085 shelters (Poland excluded, no count found)", "≈ €7.5 m / year + platforms"],
    ["Defence &amp; humanitarian", "Kits per medical unit / mission", "OPEN: needs buyer data; likely the largest"],
    ["B2B land-risk reports", "Per site report", "OPEN: needs comparable pricing"],
], [46, 84, 44]) + [para("Civil software alone is a niche. The upside is defence and humanitarian kits and B2B site risk on the same platform.")]

s += [PageBreak(), Paragraph("5. Value proposition and differentiation", H1)] + table([
    ["Customer job", "Promise", "Feature"],
    ["Send a medical team only where it can work", "Data first, people second", "Forward nodes, drone route verdict, time margin"],
    ["Keep people alive inside a shelter", "A failing shelter is flagged in seconds", "Gas/CO/smoke/flood/power sensors, local alarm, auto re-assignment"],
    ["Avoid overcrowding", "Nobody is sent past capacity", "Capacity-limited assignment re-solved on every event"],
    ["Decide under jamming and stale data", "Uncertainty is shown, never hidden", "Margins widen with data age and GNSS interference"],
    ["Stay accountable", "The human decides, the system logs", "Approval screen, decision log"],
    ["Choose land to build on", "Know the risk before you buy", "Historical + current EO site-risk report"],
], [52, 52, 70]) + [
    para("<b>Positioning:</b> in what we checked, no deployed system combines capacity-limited shelter assignment from live authenticated "
         "sensors, time margins that widen under stale data or jamming, and a pre-check of the Galileo alert. We pitch the integration, "
         "not \"first\"; prior art exists for the pieces (e.g. VACAN, ECHO-SWARM, Dryad Networks for wildfire sensor meshes).")]

s += [Paragraph("Competitors", H2),
      para("Civil competitors come from our market research (docs/research/market-1.md). Defence, humanitarian and B2B names are "
           "known players we have <b>not researched in detail</b> (OPEN).")] + table([
    ["Competitor", "What they do", "Gap Polaris fills"],
    ["Everbridge", "Critical event management, mass alerting (taken private for $1.8 bn, 2024)", "Alerts people; no live shelter sensing or capacity routing"],
    ["Genasys (Protect EVAC, LRAD)", "Evacuation zoning, sirens, alerting (FY25 revenue $40.8 m, software $8.9 m)", "No in-shelter sensors; zones, not shelter capacity"],
    ["Juvare WebEOC", "Emergency operations centre software ($11.7k–99k / year)", "Staff-entered data; no sensors or routing"],
    ["Esri Emergency Shelter Mgmt", "Shelter dashboards inside ArcGIS", "Occupancy typed in by staff; no air or hazard checks"],
    ["Airthings, Kaiterra", "Indoor air-quality sensors ($6 / device / month)", "Offices, not shelters; no evacuation logic"],
    ["VACAN (Japan)", "Shelter crowding maps, ~196 municipalities", "Crowd-reported; no hazard sensing, not offline, not for strikes"],
    ["Dryad Networks", "LoRa mesh sensors for wildfire (€8.9 m raised 2024 incl. ERDF)", "Wildfire only; proves EU money funds sensor meshes"],
    ["Furmanova et al. 2026 (UA, academic)", "Shelter ranking under threat", "No sensors, flows or deployment"],
    ["Defence C2 and situational-awareness platforms (e.g. Palantir, ATAK-based tools)", "Military common operating picture", "Built for operations, not medical-shelter conditions; costly; Polaris can feed them"],
    ["Humanitarian security tools (e.g. INSO-style incident data, NGO security apps)", "Incident reporting and staff tracking", "Reports after the fact; no forward sensors or shelter monitoring"],
    ["Climate and site-risk analytics (e.g. ICEYE, Jupiter Intelligence)", "Flood and hazard risk for assets and insurers", "No conflict-zone access or live site sensors; strong in pure flood risk"],
], [44, 66, 64]) + [para("<b>Our edge:</b> the combination of live authenticated sensors, capacity-aware assignment, honest uncertainty under "
                         "jamming, and an offline, deployable kit. Each piece exists somewhere; nobody in our search sells them together for strike and disaster zones.")]

s += [Paragraph("6. Business model and revenue", H1)] + table([
    ["Stream", "Segment", "Price (ESTIMATE)"],
    ["Shelter / site node, installed", "All", "≈ €250 per node (parts ≈ €80–120)"],
    ["Software subscription", "All", "≈ €120 per node per year"],
    ["County / mission platform licence", "B2G", "≈ €20–40k per year (comparable: Juvare WebEOC)"],
    ["Deployable field kit (rugged nodes, gateway, laptop, drone integration, training)", "Defence &amp; humanitarian", "OPEN, target €15–50k per kit + support"],
    ["Land-risk report", "B2B construction, insurers", "OPEN, per site; subscription for portfolios"],
    ["Training, drills, maintenance", "All", "Day rates, OPEN"],
], [70, 46, 58]) + [para("Three-year civil scenario (not a forecast): 2027 Galati pilot ≈ €24k; 2028 Galati county ≈ €82–102k; "
                         "2029 three counties ≈ €210–270k. Defence and B2B lines come on top once validated.")]

s += [Paragraph("7. Go-to-market", H1)] + bullets([
    "<b>Now – Mar 2027:</b> five conversations each with ISU/city hall, one medical NGO or WHO EMT team, one armed-forces medical unit, and two construction or insurance firms. Validate price before showing ours.",
    "<b>2027:</b> paid or grant-funded civil pilot in Galati (5–10 shelters); first paid land-risk reports to B2B; a field exercise with a medical NGO or military medical unit.",
    "<b>2028:</b> defence/humanitarian field kit with ruggedised nodes; NATO DIANA or EDF application; expand to Poland and the Baltics.",
    "<b>Channels:</b> CASSINI network and mentors; published test protocols and logs (trust); integrators that win shelter-repair tenders; defence primes as partners for military buyers.",
    "<b>Funding:</b> CASSINI prizes and incubation, ESA BIC, UCPM and ERDF grants, EU SAFE where eligible, NATO DIANA (OPEN).",
])

s += [Paragraph("8. Risks, ethics and compliance", H1)] + table([
    ["Risk", "Mitigation"],
    ["Military use drifts toward targeting", "Written product rule: protective and medical use only; no target location, tracking or counter-drone; contract clauses; ethics review per defence deal"],
    ["Dual-use export control (EU Reg. 2021/821)", "Legal check before any non-EU defence sale (OPEN)"],
    ["Shelter or medical-site locations leak and become targets", "Encrypted nodes, offline console, medical locations only in the coordinator build, never public"],
    ["Liability if a 'usable' place fails", "Never claim safety; show margin and confidence; human approves; full decision log"],
    ["Long public procurement cycles", "B2B land-risk reports and grants fund the gap"],
    ["Big vendors add sensors", "Speed in one region, field-proven kit, open formats, published test results"],
    ["Hardware not certified", "Certification path for gas/CO detection (OPEN); pair with certified alarms first"],
], [64, 110])

s += [Paragraph("9. Team and next steps", H1),
      para("Three founders: EO processing and decision engine (Arlechino00), embedded hardware, radio and cryptography (gabi200), "
           "UI, integration and business (DoubleNico). <b>Gaps:</b> public-sector and defence sales, Romanian procurement, legal and certification, "
           "a field medical advisor."),
      ] + bullets([
          "Agree as a team whether the military and B2B segments are in scope (current product docs say civil-only).",
          "Build and test the flood / water-level sensor for shelters.",
          "Book the first buyer interviews across all three segments.",
          "Price one installed node and one field kit for real.",
          "Get a legal opinion on dual-use and defence sales.",
      ]) + [Spacer(1, 6), Paragraph("Sources: Court of Accounts audit (3 Apr 2025); Puterea (21 Jan 2026); Finnish MoI (2023); Lithuanian government (Mar 2026); "
                                     "EPRS on UCPM 2028–34; Romania SAFE plan reporting; G-Cloud 15, Airthings and Juvare pricing; "
                                     "full links in docs/research/market-1.md and docs/pitch/BUSINESS_PLAN.md.", NOTE)]

SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                  title="Polaris business plan", author="Polaris team").build(s, onFirstPage=footer, onLaterPages=footer)
print(OUT)
