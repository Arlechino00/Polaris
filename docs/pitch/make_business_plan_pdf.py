"""Build docs/pitch/Polaris-business-plan.pdf (run: python docs/pitch/make_business_plan_pdf.py)."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

OUT = Path(__file__).with_name("Polaris-business-plan.pdf")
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
      Paragraph("Business plan: shelter readiness and capacity-aware evacuation for civil protection",
                ParagraphStyle("ST", parent=H2, fontSize=13, textColor=NAVY)),
      para("Draft of 29 Nov 2026, 12th CASSINI Hackathon, Challenge 2. Structured on the CASSINI Business Design Playbook "
           "(idea, customer, problem, offer, business, pitch). Polaris never does targeting or counter-drone work. The defence "
           "and humanitarian segment (4.2) is protective and medical only (team decision BIZPLAN-1). "
           "<b>Tags:</b> ESTIMATE = our number with its assumption; OPEN = no evidence yet; ROADMAP = not built. "
           "No buyer has been interviewed; every buyer statement is a hypothesis.")]

s += [Paragraph("1. Executive summary", H1),
      para("Polaris tells a civil-protection duty officer, after a drone strike or debris alert, <b>whether a shelter or route can still be used, "
           "for how long, how sure we are, and where people still fit</b>. It fuses free EU space data (Copernicus emergency maps and Sentinel "
           "imagery, Galileo positioning and the Galileo emergency alert), drone route checks, and our own sensor nodes inside shelters. "
           "It runs offline on one laptop, keeps working when GNSS is jammed, and leaves every high-risk decision to a human."),
      para("<b>Core value:</b> sensor data comes back before people are sent. Nodes inside shelters and emergency medical points detect gas, "
           "CO, smoke, flooding, power loss and over-crowding, so a shelter that has become a trap is flagged and its people are re-assigned; "
           "medical teams are sent only along routes reported clear."),
      para("<b>Who pays:</b> B2G civil protection: county emergency inspectorates (ISU), city halls and national civil-protection agencies. "
           "First pilot: ISU Galati with Galati City Hall. Second segment: military and CIMIC medical units, missions, international NGOs (INGOs) and humanitarian "
           "medical teams in war and disaster zones, for protective, medical-only use.")]

s += [Paragraph("2. The problem", H1),
      para("After a strike or alert, the officer must decide where people can still go, from phone calls, old lists and imagery that is hours "
           "to days old. Satellites are too slow for the last 30 minutes; mentors told us crews scout routes by drone before moving."),
      ] + bullets([
          "<b>Shelters fail silently.</b> In Romania the Court of Accounts (3 Apr 2025) found 2,543 of 5,072 civil-protection shelters "
          "non-operational (50.14%); Galati county has 206 shelters, 7 functional (Puterea, 21 Jan 2026). In Kyiv on 1 Jun 2023, "
          "3 people died outside a locked shelter.",
          "<b>A shelter can become a trap</b>: CO from generators, gas leaks, smoke, flooding, power loss, too many people.",
          "<b>Everyone goes to the nearest shelter</b>, which overflows while others stay empty.",
          "<b>Medical teams and ambulances</b> follow routes nobody has checked since the event.",
          "<b>GNSS is jammed</b> in border regions, so tools that trust GPS silently give wrong answers.",
      ])

s += [Paragraph("3. The solution", H1)] + table([
    ["Layer", "What it does", "Status"],
    ["Shelter nodes", "Inside shelters and emergency medical points: CO, gas, smoke, CO2, temperature, door, power, occupancy; <b>flooding / water level</b>. Encrypted frames over a quiet radio link; silence itself is reported.", "Built except flood sensor (ROADMAP)"],
    ["Route nodes", "Placed along key roads: blocked road and GNSS interference reports.", "Prototype, gateway and mesh sim built"],
    ["Space data", "Copernicus EMS and Sentinel-1 for flood extent; Sentinel-2 background; Galileo for positioning and the EWSS/CAMF alert pre-check.", "Built on Galati flood replay (EMSR758)"],
    ["Drone route check", "Drone frames give each route CLEAR / BLOCKED / UNSURE before people move.", "Built on sample frames"],
    ["Decision engine", "Time margin per place (widens when data is stale or GNSS jammed); capacity-limited assignment of people to shelters, re-solved on every event.", "Built, tested"],
    ["Officer console", "One offline screen; the human approves every evacuation; every decision logged (EU AI Act oversight).", "Built"],
], [36, 102, 36]) + [
    para("<b>The rule we never break:</b> Polaris never says \"safe\". It shows how long, how sure, and where there is room.")]

s += [PageBreak(), Paragraph("4. Customers and market", H1)] + table([
    ["Who", "Role", "Need"],
    ["County ISU duty officer", "Main user", "Decide where people go; approve evacuations"],
    ["City hall civil-protection office", "Payer (holds shelter keys; 2026 law lets it fund repairs)", "Proof that repaired shelters work every day"],
    ["ISU / national agency (IGSU)", "Payer, platform licence", "County-wide readiness picture, fewer inspection trips"],
    ["Shelter staff, node maintainers", "Secondary users", "Occupancy tally, local alarms, battery and fault list"],
], [50, 62, 62]) + [
    para("<b>Rollout:</b> Galati pilot, then Tulcea, Braila and Constanta, then Poland, the Baltics and Finland "
         "(Finland: 50,500 shelters; Lithuania: 6,513). EU UCPM / rescEU (EUR 10.7 bn proposed for 2028–34) funds cross-border pilots.")]

s += [Paragraph("Market size (ESTIMATE)", H2)] + table([
    ["Level", "Basis", "Size"],
    ["SOM: Galati pilot", "206 shelters + 1 county platform", "≈ €50k / year"],
    ["SAM: Romania", "5,072 shelters + 42 county platforms", "≈ €1.4–2.3 m / year"],
    ["TAM: eastern flank / Nordics", "RO + FI + LT = 62,085 shelters (Poland excluded, no count found)", "≈ €7.5 m / year + platforms"],
], [46, 84, 44]) + [para("A niche, government-procured market. The upside is Poland's larger shelter programme and positioning Polaris "
                         "as verification of the money being spent on shelter repairs.")]

s += [Paragraph("4.2 Defence and humanitarian medical segment (protective, medical only)", H2),
      para("A separate segment for the people who run medical care in war and disaster zones. Polaris gives them the same thing it gives "
           "the civil officer: <b>shelter and medical-post status, where people and supplies can go, and which routes are reported clear</b>. "
           "Product rules apply unchanged: <b>no targeting, no counter-drone, no threat positions</b>, and the human coordinator decides. "
           "This segment is not in the hackathon pitch, which stays civil.")] + table([
    ["Buyer", "Use case", "Budget route (to verify, OPEN)"],
    ["Military medical services (field medical care)", "Sensor-monitored medical shelters and posts; route check before moving casualties and medical supplies", "National defence procurement; EU SAFE where eligible"],
    ["CIMIC units, NATO / EU missions", "Shared picture of civilian shelters, their capacity and condition", "Mission budgets"],
    ["Humanitarian medical teams (UN agencies, ICRC, WHO EMT, medical NGOs)", "Sensors placed before a team deploys; gas, flood, power alarms inside clinics and shelters", "ECHO humanitarian funding, donor grants"],
    ["International NGOs (INGOs), e.g. MSF, IRC, Save the Children, Mercy Corps (examples, not contacted)", "Staff and patient safety in clinics, shelters and convoys: sensor-monitored sites, route check before moving teams and supplies, duty-of-care log", "Institutional donors (ECHO, national aid agencies); INGO security and operations budgets (OPEN)"],
    ["INSO (International NGO Safety Organisation), partner and channel", "Shares safety information with member NGOs in crisis countries; Polaris shelter and route status could feed its advisories, and INSO could reach INGOs for us", "Partnership, not a buyer yet (OPEN: not contacted)"],
    ["INCAS Consulting, partner and channel (UNVERIFIED: profile not researched)", "Consultancy working with humanitarian and conflict-affected programmes; could bring Polaris into its projects and introduce donors and INGOs", "Partnership or subcontract (OPEN: not contacted)"],
], [52, 70, 52]) + [
    para("Pricing for a deployable field kit (nodes, gateway, offline laptop, training) is OPEN. No buyer in this segment has been contacted.")]

s += [Paragraph("Roadmap line", H2)] + bullets([
    "<b>B2B insurers and infrastructure operators:</b> site readiness and flood-risk data from Copernicus history and live nodes.",
])

s += [Paragraph("5. Value proposition and differentiation", H1)] + table([
    ["Customer job", "Promise", "Feature"],
    ["Keep people alive inside a shelter", "A failing shelter is flagged in seconds", "Gas/CO/smoke/flood/power sensors, local alarm, auto re-assignment"],
    ["Avoid overcrowding", "Nobody is sent past capacity", "Capacity-limited assignment re-solved on every event"],
    ["Send teams only where they can work", "Data first, people second", "Route nodes, drone route verdict, time margin"],
    ["Decide under jamming and stale data", "Uncertainty is shown, never hidden", "Margins widen with data age and GNSS interference"],
    ["Alert the right people", "Check the alert before it is sent", "Galileo EWSS/CAMF ellipse pre-check"],
    ["Stay accountable", "The human decides, the system logs", "Approval screen, decision log"],
], [52, 52, 70]) + [
    para("<b>Positioning:</b> in what we checked, no deployed system combines capacity-limited shelter assignment from live authenticated "
         "sensors, time margins that widen under stale data or jamming, and a pre-check of the Galileo alert. We pitch the integration, "
         "not \"first\".")]

s += [Paragraph("Competitors", H2),
      para("From our market research (docs/research/market-1.md). A verified table with sources and read dates is being prepared "
           "by the team and will replace this one.")] + table([
    ["Competitor", "What they do", "Gap Polaris fills"],
    ["Everbridge", "Critical event management, mass alerting (taken private for $1.8 bn, 2024)", "Alerts people; no live shelter sensing or capacity routing"],
    ["Genasys (Protect EVAC, LRAD)", "Evacuation zoning, sirens, alerting (FY25 revenue $40.8 m, software $8.9 m)", "No in-shelter sensors; zones, not shelter capacity"],
    ["Juvare WebEOC", "Emergency operations centre software ($11.7k–99k / year)", "Staff-entered data; no sensors or routing"],
    ["Esri Emergency Shelter Mgmt", "Shelter dashboards inside ArcGIS", "Occupancy typed in by staff; no air or hazard checks"],
    ["Airthings, Kaiterra", "Indoor air-quality sensors ($6 / device / month)", "Offices, not shelters; no evacuation logic"],
    ["VACAN (Japan)", "Shelter crowding maps, ~196 municipalities", "Crowd-reported; no hazard sensing, not offline"],
    ["Dryad Networks", "LoRa mesh sensors for wildfire (€8.9 m raised 2024 incl. ERDF)", "Wildfire only; proves EU money funds sensor meshes"],
    ["Furmanova et al. 2026 (UA, academic)", "Shelter ranking under threat", "No sensors, flows or deployment"],
], [44, 66, 64])

s += [Paragraph("6. Business model and revenue", H1)] + table([
    ["Stream", "Price (ESTIMATE)"],
    ["Shelter node, installed", "≈ €250 per node (parts ≈ €80–120)"],
    ["Software subscription", "≈ €120 per shelter per year"],
    ["County platform licence", "≈ €20–40k per year (comparable: Juvare WebEOC)"],
    ["Training, drills, maintenance", "Day rates, OPEN"],
], [80, 94]) + [para("Three-year scenario (not a forecast): 2027 Galati pilot ≈ €24k; 2028 Galati county ≈ €82–102k; "
                     "2029 three counties ≈ €210–270k. Costs are OPEN, so no profit figure is given.")]

s += [Paragraph("7. Go-to-market", H1)] + bullets([
    "<b>Dec 2026:</b> send the 2-page summary and a replay video to ISU Galati and Galati City Hall through the CASSINI network.",
    "<b>Jan–Mar 2027:</b> five structured conversations with ISU and city hall staff, one tabletop exercise; validate price before showing ours.",
    "<b>Spring 2027:</b> paid or grant-funded pilot in 5–10 Galati shelters; publish the test protocol and logs.",
    "<b>2028+:</b> Galati county, then neighbouring counties and Poland / Baltics.",
    "<b>Funding:</b> CASSINI prizes and incubation, ESA BIC, UCPM and ERDF grants, city hall repair budgets.",
])

s += [Paragraph("8. Risks and compliance", H1)] + table([
    ["Risk", "Mitigation"],
    ["Shelter or medical-point locations leak", "Encrypted nodes, offline console, medical locations only in the coordinator build, never public"],
    ["Liability if a 'usable' place fails", "Never claim safety; show margin and confidence; human approves; full decision log"],
    ["Long public procurement cycles", "Pilot below tender threshold; grants fund the gap"],
    ["Big vendors add sensors", "Speed in one region, field-proven kit, open formats, published test results"],
    ["Defence use drifts toward targeting", "Written product rule and contract clauses: protective, medical use only; no target location, tracking, counter-drone or threat positions; ethics review per deal"],
    ["Dual-use export control (EU Reg. 2021/821)", "Legal check before any defence sale outside the EU (OPEN)"],
    ["Hardware not certified", "Certification path for gas/CO detection (OPEN); pair with certified alarms first"],
], [64, 110])

s += [Paragraph("9. Team and next steps", H1),
      para("Three founders: EO processing and decision engine (Voicu Delia), embedded hardware, radio and cryptography (Georgescu Gabriel), "
           "UI, integration and business (Tomescu Vlad). <b>Gaps:</b> public-sector sales, Romanian procurement, legal and certification."),
      ] + bullets([
          "Build and test the flood / water-level sensor for shelters.",
          "Book the first five buyer conversations.",
          "Price one installed node for real.",
          "Replace the competitor table with the team's verified version.",
      ]) + [Spacer(1, 6), Paragraph("Sources: Court of Accounts audit (3 Apr 2025); Puterea (21 Jan 2026); Finnish MoI (2023); Lithuanian government (Mar 2026); "
                                     "EPRS on UCPM 2028–34; G-Cloud 15, Airthings and Juvare pricing; "
                                     "full links in docs/research/market-1.md and docs/pitch/BUSINESS_PLAN.md.", NOTE)]

SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                  title="Polaris business plan", author="Polaris team").build(s, onFirstPage=footer, onLaterPages=footer)
print(OUT)
