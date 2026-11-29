"""Build docs/pitch/Polaris-business-plan.pdf from the v1 base (BIZPLAN-2) (run: python docs/pitch/make_business_plan_pdf.py)."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, CondPageBreak, KeepTogether, Image

OUT = Path(__file__).with_name("Polaris-business-plan.pdf")
NAVY, ACCENT, GREY = colors.HexColor("#14213D"), colors.HexColor("#C8553D"), colors.HexColor("#5C6370")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=NAVY, fontSize=17, spaceBefore=10, spaceAfter=6, keepWithNext=1)  # a heading never ends a page alone
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=ACCENT, fontSize=12.5, spaceBefore=8, spaceAfter=4, keepWithNext=1)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=9.6, leading=13.2, spaceAfter=5)
B = ParagraphStyle("B", parent=P, leftIndent=10, bulletIndent=0)
C = ParagraphStyle("C", parent=P, fontSize=8.4, leading=10.8, spaceAfter=0)
CB = ParagraphStyle("CB", parent=C, textColor=colors.white, fontName="Helvetica-Bold")
NOTE = ParagraphStyle("N", parent=P, fontSize=8.4, textColor=GREY)


# Bibliography (BIZPLAN-4). Each entry: key -> text. Numbers follow first citation order.
REFS = [
    ("playbook", "CASSINI Business Design Playbook (Verhaert, Novaspace), the structure of this plan."),
    ("who", "WHO Regional Office for Europe, 3000 attacks on health care in Ukraine verified by WHO since full-scale invasion, news release, 8 May 2026. https://www.who.int/europe/news/item/08-05-2026-3000-attacks-on-health-care-in-ukraine-verified-by-who-since-full-scale-invasion (read 29 Nov 2026)"),
    ("shcc", "Safeguarding Health in Conflict Coalition / Insecurity Insight, Ukraine: Violence Against Health Care in Conflict 2025 (Care in the Crosshairs country brief, 2026). https://www.insecurityinsight.org/wp-content/uploads/2026/04/2025-SHCC-Ukraine.pdf (read 29 Nov 2026)"),
    ("truthhounds", "Truth Hounds, Calculated Harm: Attacks on Emergency Responders in Ukraine (24 Feb 2022 to 31 Oct 2025), 2026. https://truth-hounds.org/wp-content/uploads/2026/07/calculated-harm-attacks-on-emergency-responders-in-ukraine.pdf (read 29 Nov 2026)"),
    ("tarrs", "Norwegian Red Cross (Health Care in Danger), Training Manual for Ambulance and Pre-Hospital Response in Risk Situations (TARRS), 2025. https://www.rodekors.no/globalassets/_rapporter/diverse/health-care-in-danger-hcid/2025_tarrs_training-manual.pdf (read 29 Nov 2026)"),
    ("coa", "Court of Accounts audit of civil-protection shelters, reported by Digi24, 3 Apr 2025. https://www.digi24.ro/stiri/actualitate/audit-asupra-adaposturilor-civile-din-romania-insalubre-putine-in-jur-de-600-000-de-persoane-pot-fi-adapostite-in-caz-de-razboi-3183747 (read 27-28 Nov 2026)"),
    ("puterea", "Puterea, Galati county shelters, 21 Jan 2026. https://www.puterea.ro/?p=548183 (read 27-28 Nov 2026; figures checked in team post DN-RES-6)"),
    ("kyiv", "Kyiv, 1 Jun 2023: three people died outside a locked shelter (Pravda, Meduza, Kyiv Independent). Team research post DN-RES-5, https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329 (press URLs not captured, OPEN)"),
    ("camf", "Galileo Emergency Warning Satellite Service, CAMF specification. https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf (read 27-28 Nov 2026)"),
    ("ems", "Copernicus Emergency Management Service, activation EMSR758 (Pechea flood near Galati, 2024). https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations/?code=EMSR758 (read 27-28 Nov 2026)"),
    ("aiact", "Regulation (EU) 2024/1689 (AI Act), human oversight. https://eur-lex.europa.eu/eli/reg/2024/1689/oj (reference, not re-read for this plan)"),
    ("safe", "Romania's EUR 16.6 bn SAFE investment plan: Defence Industry Europe, https://defence-industry.eu/romania-details-e16-6-billion-safe-investment-plan-with-major-defence-procurements-and-strategic-infrastructure-projects/ and Romania Insider, https://www.romania-insider.com/romania-procurement-list-safe-jan-2026 (read 27-28 Nov 2026)"),
    ("ucpm", "EU Civil Protection Mechanism 2028-34 budget proposal: EPRS briefing, https://www.europarl.europa.eu/thinktank/en/document/EPRS_BRI(2026)782614 and Brussels Times, https://www.brusselstimes.com/2404286/eu-parliament-demands-e12-42b-boost-for-disaster-response-and-health-crises (read 27-28 Nov 2026)"),
    ("law", "2026 amendment to Law 481/2004 letting city halls fund shelter repairs, Digi24. https://www.digi24.ro/stiri/actualitate/social/adaposturile-civile-din-blocuri-pot-fi-reparate-din-fonduri-publice-locale-presedintele-a-promulgat-legea-3846867 (read 27-28 Nov 2026)"),
    ("fi", "Finnish Government: civil defence shelters for about 4.8 million people (50,500 shelters), 2023. https://valtioneuvosto.fi/en/-/1410869/finland-has-civil-defence-shelters-for-about-4.8-million-people (read 27-28 Nov 2026)"),
    ("lt", "Lithuanian Ministry of the Interior on the shelter network (6,513 shelters), Mar 2026. https://vrm.lrv.lt/en/news/lithuania-seeks-to-learn-from-finland-focus-on-shelter-network-and-crisis-readiness-yrW2 (read 27-28 Nov 2026)"),
    ("egms", "Copernicus European Ground Motion Service. https://land.copernicus.eu/en/products/european-ground-motion-service (reference, not re-read for this plan)"),
    ("market", "Team market research MARKET-1 (market sizing and pricing): docs/research/market-1.md and https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373 (27-28 Nov 2026)"),
    ("vacan", "VACAN shelter crowding service, Cabinet Office of Japan case study (2021 data). https://www.cas.go.jp/jp/seisaku/kokudo_kyoujinka/r4_minkan/pdf/029.pdf (read 27-28 Nov 2026)"),
    ("echo", "ECHO-SWARM (CASSINI project). https://taikai.network/cassinihackathons/hackathons/space-for-water/projects/cmo1clr2r03bbx99odd9y4ca2/idea (read 27-28 Nov 2026)"),
    ("dryad", "Dryad Networks raises EUR 8.9 m, RCR Wireless, 23 Oct 2024. https://www.rcrwireless.com/20241023/internet-of-things-4/dryad-networks-raises-e8-9m-for-drone-system-to-combat-wildfires (read 27-28 Nov 2026)"),
    ("comp", "Verified competitor research, each entry with an official-page quote: docs/research/competitors-verified.md (read 29 Nov 2026)"),
    ("pw", "Pragmatic Works, Emergency Shelter Capacity Manager. https://pragmaticworks.com/industry/emergency-shelter-capacity-manager (read 29 Nov 2026)"),
    ("veoci", "Veoci. https://veoci.com/ and https://veoci.com/blog/heatwave-preparedness-shelter-management (read 29 Nov 2026)"),
    ("pl", "MSWiA, Gdzie sie ukryc shelter finder, announced 22 Dec 2025. https://www.gov.pl/web/mswia/nowe-narzedzie-pomoze-znalezc-punkty-schronienia (read 29 Nov 2026)"),
    ("dsu", "DSU app (MAI / Departamentul pentru Situatii de Urgenta). https://apps.apple.com/us/app/id1663813906 (read 29 Nov 2026)"),
    ("roalert", "RO-ALERT. https://ro-alert.ro/ (read 29 Nov 2026)"),
    ("vendors", "Everbridge (Thoma Bravo acquisition), https://www.thomabravo.com/press-releases/everbridge-enters-into-amended-merger-agreement-with-thoma-bravo ; Genasys FY25 results, https://www.genasys.com/resources/genasys-inc-reports-fiscal-year-2025-financial-results ; Esri emergency shelter management, https://www.esri.com/arcgis-blog/products/arcgis-solutions/emergency-management/emergency-shelter-management (read 27-28 Nov 2026)"),
    ("juvare", "Juvare WebEOC pricing: City of North Port packet, https://content.govdelivery.com/attachments/FLNORTHPORT/2025/11/21/file_attachments/3469942/SS26-44%20Notice%20of%20Intent-%20JUVARE%20ADA%20COMPLETE%20PACKET.PDF and AWS Marketplace, https://aws.amazon.com/marketplace/pp/prodview-4y37htqycsvoq (read 27-28 Nov 2026)"),
    ("nato", "NATO ACT Innovation Hub, Medical Management MVP info sheet. https://innovationhub-act.org/wp-content/uploads/2023/09/medical-management-infosheet.pdf (read 29 Nov 2026)"),
    ("herams", "WHO, Health Resources and Services Availability Monitoring System (HeRAMS). https://www.who.int/initiatives/herams (read 29 Nov 2026)"),
    ("gcloud", "Aireavu air-quality sensor pricing, G-Cloud 15. https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/724863/716525533152874-pricing-document-2026-01-29-1032.pdf (read 27-28 Nov 2026)"),
    ("airthings", "Airthings for Business pricing. https://www.airthings.com/business (read 27-28 Nov 2026)"),
    ("dualuse", "Regulation (EU) 2021/821, dual-use export control. https://eur-lex.europa.eu/eli/reg/2021/821/oj (reference, not re-read for this plan)"),
]
NUM = {k: i + 1 for i, (k, _) in enumerate(REFS)}


def cite(*keys):
    return ' <font size="7.5" color="#5C6370">[' + ", ".join(str(NUM[k]) for k in keys) + "]</font>"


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
      Paragraph("Business plan: protected passage and shelter for people working in strike, war and disaster zones",
                ParagraphStyle("ST", parent=H2, fontSize=13, textColor=NAVY))]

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
          "<b>Medical teams are sent blind.</b> WHO has verified more than 3,000 attacks on health care in Ukraine since February 2022; "
          "about 20% hit ambulances and other health vehicles, and nearly 1 in 3 of those caused casualties" + cite("who") + ". "
          "In 2025 emergency medical services in Ukraine were attacked at least 110 times, mostly during rescue work and "
          "\"double-tap\" strikes, a second strike on the same place" + cite("shcc") + "; a Ukrainian NGO verified 92 double-tap "
          "incidents that killed at least 20 emergency responders and injured 108" + cite("truthhounds") + ". Red Cross guidance for "
          "ambulance crews says choosing alternative routes needs a system for gathering, updating and sharing information" + cite("tarrs") + "; "
          "we found no figure for how often teams move without one (OPEN).",
          "<b>Shelters fail silently.</b> In Romania the Court of Accounts (3 Apr 2025) found 2,543 of 5,072 civil-protection shelters "
          "non-operational (50.14%)" + cite("coa") + "; Galati county has 206 shelters, 7 functional (Puterea, 21 Jan 2026)" + cite("puterea") + ". In Kyiv on 1 Jun 2023, "
          "3 people died outside a locked shelter" + cite("kyiv") + ".",
          "<b>A shelter can become a trap</b>: CO from generators, gas leaks, smoke, flooding from burst mains or rain, power loss, too many people.",
          "<b>Everyone goes to the nearest shelter</b>, which overflows while others stay empty.",
          "<b>GNSS is jammed</b> near conflict zones, so tools that trust GPS silently give wrong answers.",
      ])

s += [Paragraph("3. The solution", H1)] + table([
    ["Layer", "What it does", "Status"],
    ["Forward sensor nodes", "Dropped or placed along routes and at candidate sites before teams move: blocked road, gas, smoke, GNSS interference. Encrypted frames over a quiet radio link; silence itself is reported.", "Prototype (ESP32-S3), gateway and mesh sim built"],
    ["Shelter nodes", "Inside shelters and field medical tents: CO, gas, smoke, CO2, temperature, door, power, occupancy. <b>Flooding / water level</b> sensor.", "Built except flood sensor (ROADMAP)"],
    ["Space data", "Copernicus EMS and Sentinel-1 for flood and damage extent; Galileo for positioning and the EWSS/CAMF emergency alert pre-check" + cite("camf") + ".", "Built on Galati flood replay (EMSR758)" + cite("ems")],
    ["Drone route check", "Drone frames give each route CLEAR / BLOCKED / UNSURE before people move.", "Built on sample frames"],
    ["Decision engine", "Time margin per place (widens when data is stale or GNSS jammed); capacity-limited assignment of people to shelters, re-solved on every event.", "Built, tested"],
    ["Coordinator console", "One offline screen; the human approves every evacuation and dispatch; every decision logged (EU AI Act oversight)" + cite("aiact") + ".", "Built"],
], [36, 102, 36]) + [
    para("<b>The rule we never break:</b> Polaris never says \"safe\". It shows how long, how sure, and where there is room."),
    KeepTogether([Image(str(Path(__file__).with_name("img") / "console-terrain.jpg"), width=174 * mm, height=174 * mm * 1000 / 1600),
                  Paragraph("The coordinator console on sample data (SCENARIO): Terrain background with Copernicus GLO-30 hill shading and OSM land "
                            "cover, shelters with status and time margin, walks on real streets, the debris cordon and the Galileo alert audit "
                            "(bottom). The recon drone and its land check are SIMULATED.", NOTE)])]

s += [CondPageBreak(70 * mm), Paragraph("4. Customers and markets", H1),
      Paragraph("4.1 B2G defence and humanitarian: medical teams in war and disaster zones (priority)", H2),
      para("This is the segment with the sharpest pain and the largest budgets. Our offer here is strictly <b>protective and "
           "non-kinetic</b>: it protects medical staff, casualties and civilians. It does not locate, track or target anyone."),
      ] + table([
          ["Buyer", "Use case", "Budget route (to verify)"],
          ["Armed forces medical services (Role 1–2 field medical care)", "Route check before casualty evacuation; sensor-monitored field hospital and medical shelter", "National defence procurement; EU SAFE loans (RO €16.6 bn plan)" + cite("safe") + "; NATO DIANA accelerator (OPEN)"],
          ["CIMIC units, NATO / EU CSDP missions", "Civil–military cooperation: shared picture of shelters and protected corridors for civilians", "Mission budgets; European Defence Fund calls (OPEN)"],
          ["UN agencies, ICRC, WHO Emergency Medical Teams, medical NGOs", "Before deploying a team: forward sensors and drone check; inside clinics/shelters: gas, flood, power alarms", "ECHO humanitarian funding; donor grants; NGO procurement"],
          ["International NGOs (INGOs), e.g. MSF, IRC, Save the Children, Mercy Corps (examples, not contacted)", "Staff and patient safety in clinics, shelters and convoys: sensor-monitored sites, route check before moving teams and supplies, duty-of-care log", "Institutional donors (ECHO, national aid agencies); INGO security and operations budgets (OPEN)"],
          ["INSO (International NGO Safety Organisation), potential partner and channel", "Shares safety information with member NGOs in crisis countries; Polaris shelter and route status could feed its advisories, and INSO could reach INGOs for us", "Partnership, not a buyer yet (OPEN: not contacted)"],
          ["INCAS Consulting, potential partner and channel (UNVERIFIED: profile not researched)", "Consultancy working with humanitarian and conflict-affected programmes; could bring Polaris into its projects and introduce donors and INGOs", "Partnership or subcontract (OPEN: not contacted)"],
          ["Disaster response (floods, earthquakes)", "Same kit for flood zones: water level, blocked routes, shelter conditions", "UCPM / rescEU (€10.7 bn proposed 2028–34)" + cite("ucpm")],
      ], [48, 66, 60]) + [
      para("<b>Why we can win:</b> a cheap, deployable kit (commodity parts, no cloud), works with GNSS jammed, honest about stale data, "
           "and is built on free EU space data, which matters for EU-funded buyers.")]

s += [Paragraph("4.2 B2G civil: civil protection and municipalities", H2),
      para("Starting market and pilot. First customer to pitch: <b>ISU Galati with Galati City Hall</b> (city holds the shelter keys and a 2026 law "
           "lets city halls fund shelter repairs" + cite("law") + "). Then the eastern flank: Tulcea, Braila, Constanta, then Poland, the Baltics and Finland "
           "(Finland: 50,500 shelters" + cite("fi") + "; Lithuania: 6,513" + cite("lt") + ").")]

s += [Paragraph("4.3 B2B: private sector", H2)] + table([
    ["Buyer", "Need", "Polaris product"],
    ["NGOs and companies rebuilding post-conflict (e.g. Ukraine)", "Where to rebuild, which sites are reachable and usable", "Land-risk report + temporary site monitoring"],
    ["Construction and real-estate developers", "How exposed is this land? Flood history, ground movement, access routes", "<b>Land-risk report</b> from historical and current Copernicus data (EMS flood maps, Sentinel-1, European Ground Motion Service)" + cite("ems", "egms")],
    ["Critical-infrastructure operators (energy, water, telecom)", "Staff shelters, site monitoring; EU CER and NIS2 resilience duties", "Shelter nodes + readiness reports"],
    ["Insurers and reinsurers", "Price flood and conflict exposure of assets", "Site-risk data feed, portfolio screening"],
    ["Private security companies", "Protect staff and client sites in high-risk regions; duty of care", "Sensor kit + console subscription; route risk before moves"],
], [48, 62, 64]) + [
    para("The land-risk report reuses the engine and data pipeline we already have (site screening, terrain, flood extent), so it is the "
         "cheapest line to start earning early, while long public procurement cycles run.")]

s += [Paragraph("4.4 Market size (ESTIMATE)", H2), para("From the team's market research" + cite("market") + ".")] + table([
    ["Level", "Basis", "Size"],
    ["SOM: Galati pilot", "206 shelters + 1 county platform", "≈ €50k / year"],
    ["SAM: Romania civil", "5,072 shelters + 42 county platforms", "≈ €1.4–2.3 m / year"],
    ["TAM civil: eastern flank / Nordics", "RO + FI + LT = 62,085 shelters (Poland excluded, no count found)", "≈ €7.5 m / year + platforms"],
    ["Defence &amp; humanitarian", "Kits per medical unit / mission", "OPEN: needs buyer data; likely the largest"],
    ["B2B land-risk reports", "Per site report", "OPEN: needs comparable pricing"],
], [46, 84, 44]) + [para("Civil software alone is a niche. The upside is defence and humanitarian kits and B2B site risk on the same platform.")]

s += [CondPageBreak(70 * mm), Paragraph("5. Value proposition and differentiation", H1), KeepTogether(table([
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
         "not \"first\"; prior art exists for the pieces (e.g. VACAN" + cite("vacan") + ", ECHO-SWARM" + cite("echo") + ", Dryad Networks for wildfire sensor meshes" + cite("dryad") + ").")])]

s += [Paragraph("Competitors", H2),
      para("Verified on 29 Nov 2026" + cite("comp") + ", plus vendors sourced earlier" + cite("market") + ". "
           "Gaps mean the feature is not described on the pages read, not that it does not exist. "
           "No verified competitor was found for the B2B land-risk line (OPEN).")] + table([
    ["Competitor", "Segment", "Overlap", "Gap vs Polaris (not described)"],
    ["Emergency Shelter Capacity Manager (Pragmatic Works, US)" + cite("pw"), "Civil", "Live shelter capacity, placement", "In-shelter air/gas, confidence, route evidence, offline, alert check"],
    ["Veoci (US)" + cite("veoci"), "Civil", "Shelter capacity in a virtual EOC, mass notification", "Assignment re-solve, sensors, route evidence, offline"],
    ["Gdzie sie ukryc (MSWiA/PSP, Poland)" + cite("pl"), "Civil", "70k shelter points, route to nearest, offline announced", "Live occupancy, sensors, officer-side assignment; for citizens"],
    ["DSU app (MAI/DSU, Romania)" + cite("dsu"), "Civil", "Shelter locations on a citizen map", "Live shelter state, assignment, route evidence; for citizens"],
    ["RO-ALERT (MAI/IGSU, Romania)" + cite("roalert"), "Civil", "Alert dissemination (Cell Broadcast)", "Pre-send check of the alert area; shelter or route data"],
    ["Everbridge, Genasys, Juvare WebEOC, Esri" + cite("vendors", "juvare"), "Civil", "Alerting, evacuation zones, EOC software, shelter dashboards", "Staff-entered data; no in-shelter sensing or capacity routing"],
    ["NATO ACT Medical Management MVP" + cite("nato"), "Defence medical", "Patient tracking and regulation, facility directory", "Shelters, in-facility air/gas, road clearance, offline"],
    ["HeRAMS (WHO)" + cite("herams"), "Humanitarian medical", "Health-facility status monitoring", "Live sensors, assignment, route evidence, offline"],
], [44, 24, 50, 56]) + [para("<b>Our edge:</b> no page read describes in one tool: in-shelter gas and CO sensing, a time margin with confidence "
                         "and stale-data handling, road-clearance evidence from Copernicus and drones, a Galileo alert pre-check, and an offline "
                         "console where the officer approves. In Romania Polaris complements the DSU app and RO-ALERT; it replaces neither.")]

s += [Paragraph("6. Business model and revenue", H1)] + table([
    ["Stream", "Segment", "Price (ESTIMATE)"],
    ["Shelter / site node, installed", "All", "≈ €250 per node (parts ≈ €80–120); comparable: a £200 sensor on G-Cloud 15" + cite("gcloud")],
    ["Software subscription", "All", "≈ €120 per node per year; comparable: Airthings at $6 per device per month" + cite("airthings")],
    ["County / mission platform licence", "B2G", "≈ €20–40k per year (comparable: Juvare WebEOC)" + cite("juvare")],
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
    ["Dual-use export control (EU Reg. 2021/821)" + cite("dualuse"), "Legal check before any non-EU defence sale (OPEN)"],
    ["Shelter or medical-site locations leak and become targets", "Encrypted nodes, offline console, medical locations only in the coordinator build, never public"],
    ["Liability if a 'usable' place fails", "Never claim safety; show margin and confidence; human approves; full decision log"],
    ["Long public procurement cycles", "B2B land-risk reports and grants fund the gap"],
    ["Big vendors add sensors", "Speed in one region, field-proven kit, open formats, published test results"],
    ["Hardware not certified", "Certification path for gas/CO detection (OPEN); pair with certified alarms first"],
], [64, 110])

s += [Paragraph("9. Team and next steps", H1),
      ] + table([
    ["Founder", "Role on Polaris", "Experience"],
    ["Voicu Delia", "EO processing and decision engine (engine, sites, routes)", "Financial sector, including automation in the financial sector"],
    ["Georgescu Gabriel", "Embedded hardware, radio and cryptography (shelter nodes, gateway)", "Embedded software engineer, experience in the AI industry"],
    ["Tomescu Vlad", "UI, integration and business", "Java backend and frontend developer, 5 years in software"],
], [36, 66, 72]) + [
      para("<b>Team awards:</b> 2nd place in Romania at the 11th CASSINI Hackathon; a TechChallenge award for similar sensors for indoor "
           "monitoring; EESTEC Olympics 14 (exact award names and years to be confirmed)."),
      para("<b>Gaps:</b> public-sector and defence sales, Romanian procurement, legal and certification, a field medical advisor."),
      ] + bullets([
          "Keep the pitch materials (deck, 2-page summary, video) civil, matching the console (team decision BIZPLAN-2).",
          "Build and test the flood / water-level sensor for shelters.",
          "Book the first buyer interviews across all three segments.",
          "Price one installed node and one field kit for real.",
          "Get a legal opinion on dual-use and defence sales.",
      ]) + [para("<b>Status of this plan:</b> no buyer has been interviewed yet; every buyer statement is a hypothesis. "
                 "<b>Tags:</b> ESTIMATE = our number with its assumption; OPEN = no evidence yet; ROADMAP = not built. "
                 "Structured on the CASSINI Business Design Playbook" + cite("playbook") + ".")]

REF = ParagraphStyle("REF", parent=NOTE, fontSize=7.4, leading=9.4, leftIndent=16, firstLineIndent=-16, spaceAfter=2)


def linked(t):
    """Show each URL as its domain, linked to the full address, so nothing breaks mid-word and the link still works."""
    import re
    def a(m):
        url = m.group(0).rstrip(",;")
        host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        return f'<a href="{url}" color="#2F5D8A">{host}</a>' + m.group(0)[len(url):]
    return re.sub(r"https?://\S+", a, t)
s += [CondPageBreak(60 * mm), Paragraph("10. Bibliography", H1),
      para("Numbers match the citations in the text. Read dates are when the team opened the source; reference entries are "
           "standard legal or product pages named in the plan and not re-read for it.")] + \
    [Paragraph(f"[{i}] {linked(t)}", REF) for i, (_, t) in enumerate(REFS, 1)]

SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                  title="Polaris business plan", author="Polaris team").build(s, onFirstPage=footer, onLaterPages=footer)
print(OUT)
