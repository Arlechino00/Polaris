# Polaris: competitors and substitutes (verified 2026-11-29)

Scope: this file covers competitors and substitutes that were not sourced before. VACAN, Esri shelter dashboards, Genasys, Everbridge, Airthings for Business and Juvare WebEOC are already covered elsewhere and are not repeated here. The file covers three segments:
- Segment 1: B2G civil protection.
- Segment 2: humanitarian and NGO medical teams (roadmap).
- Segment 3: protective and medical only, for military and CIMIC medical units and missions and humanitarian medical teams in war and disaster zones. This segment was added on 2026-11-29 per a scope change relayed by the coordinator. It reverses the original brief's "no defence or military segment" line. For this segment Polaris provides shelter and medical-post status, people and supplies. It never provides targeting, counter-drone functions or threat positions.

Method: each page was downloaded with curl on 2026-11-29 and reduced to visible text. Every quote below was found in that raw text, and no quote comes from a search-engine summary. The one PDF was converted with pdftotext. English translations in brackets are ours. Each "not described" statement was checked with an uncapped keyword count over the downloaded text of every verified entry, including the segment 3 PDF and the OCHA page. The keywords covered offline, sensor, air quality, CO, gas, occupancy, capacity, route or road, satellite, drone, Copernicus, Sentinel, Galileo and confidence, plus Polish, Romanian and Swedish equivalents. Every hit was read. Most hits were site navigation (for example, Swedish "vägledning" means guidance), and the rest are reflected in the entries. If a page could not be downloaded, its entry is in the UNVERIFIED section and stays out of the tables.

Polaris capability tags used in the "Overlap" column:
- OCC: per-shelter or per-facility occupancy or capacity
- AIR: in-shelter air, gas or CO sensing
- ASSIGN: capacity-limited assignment of people to shelters or facilities
- ROUTE: route evidence (which roads are confirmed clear)
- STALE: stale-data handling or confidence on a value
- OFFLINE: works without a network
- ALERT: alert dissemination, or a check of the alert area before sending

## Segment 1: B2G civil protection and emergency management (verified)

### 1. RO-ALERT (Romania, MAI / IGSU, technical support from STS)
- What it does: the national Cell Broadcast public-warning system.
- Quote: "Sistemul RO-ALERT permite difuzarea de mesaje de tip Cell Broadcast pentru avertizarea și alarmarea populației în situații de urgență, conform prevederilor legale." [The RO-ALERT system disseminates Cell Broadcast messages to warn and alert the population in emergencies, as provided by law.]
- Overlap: ALERT, as the dissemination channel. The page read does not describe how the alert area is defined or checked before sending. RO-ALERT is a dissemination channel, not a shelter console. Polaris's brief names Galileo EWSS/CAMF as its alert path, not RO-ALERT, so any link between the two would be a future option.
- Pricing: public system, not sold.
- URL: https://ro-alert.ro/ (read 2026-11-29)

### 2. DSU app (Romania, Ministerul Afacerilor Interne / Departamentul pentru Situații de Urgență)
- What it does: the official citizen app. It carries emergency news and citizen incident reports. It also has an interactive map of points of interest, which can include civil-protection shelters.
- Quote: "Aplicația conține și o hartă interactivă care afișează puncte importante de interes pentru diverse situații de urgență. Aceste puncte pot include adăposturi de protecție civilă, posturi de prim ajutor, unități de primiri urgențe cât și alte puncte de interes." [The app also contains an interactive map of important points of interest for various emergencies. These can include civil-protection shelters, first-aid posts, emergency units and other points of interest.]
- Overlap: shelter locations only. The listing does not describe occupancy, air quality, assignment, route status or offline use. The app is for citizens, not for a duty officer.
- Pricing: the App Store lists it as free. The listed developer is "Ministerul Afacerilor Interne".
- URL: https://apps.apple.com/us/app/id1663813906 (read 2026-11-29)
- Secondary source, read the same day: Euronews Romania confirms that an update added the shelters: "În plus, acum apar în aplicație și adăposturile de protecție civilă." https://www.euronews.ro/articole/a-fost-lansata-aplicatia-dsu-actualizata-printre-noutati-sunt-o-harta-interactiva

### 3. „Gdzie się ukryć” shelter finder (Poland, MSWiA and Państwowa Straż Pożarna)
- What it does: a national map of verified shelters and hiding places, prepared by the State Fire Service. It shows the route to the nearest site. Offline use is announced. The MSWiA announcement is dated 22.12.2025. The store name "Gdzie się ukryć PL" appears only in search results.
- Quotes (MSWiA announcement):
  - "Przygotowana przez Państwową Straż Pożarną strona „Gdzie się ukryć” będzie wskazywała trasę do najbliższego punktu schronienia." [The site „Gdzie się ukryć”, prepared by the State Fire Service, will show the route to the nearest shelter point.]
  - "Przygotowana przez PSP strona pozwoli obywatelom na dostęp do mapy, na której obecnie znajduje się 70 tys. tego typu obiektów, mogących w sumie pomieścić ok. 20 mln osób." [The PSP-prepared site gives citizens a map that currently holds 70 thousand such objects, which together can hold about 20 million people.]
  - "Podstawowe dane będą zapisywane na telefonie, dzięki czemu będzie można z nich korzystać także w trybie offline." [Basic data will be stored on the phone, so it can also be used offline.]
- Overlap:
  - OFFLINE, announced in the future tense.
  - Static aggregate capacity (OCC). Live occupancy is not described.
  - A route to a shelter. The page does not describe road-clearance evidence (ROUTE).
  - The site is for citizens.
- Pricing: price not stated on the page read; search results describe the app as free.
- URL: https://www.gov.pl/web/mswia/nowe-narzedzie-pomoze-znalezc-punkty-schronienia (read 2026-11-29)
- Note: https://gdziesieukryc.pl/ returned a WAF block page whose text reads "Safe Place Admin" and "System zarządzania Miejscami Tymczasowego Ukrycia" [management system for temporary hiding places]. This text suggests an administrative back office exists. Its functions are not verified.

### 4. Kyiv Digital / Київ Цифровий (Ukraine, Kyiv city, municipal IT centre)
- What it does: the city super-app. It provides air-raid alerts, and its maps take citizen reports, including reports of closed bomb shelters.
- Quotes (App Store listing):
  - "Get warnings about air raid alerts and be the first to find out when the danger passes."
  - "You can write about any location across all maps in the app. Reporting a closed bomb shelter or a faulty public lavatory is as easy as it gets."
- Overlap: ALERT (the app receives alerts; it does not send them). Crowd-reported shelter closures are a weak form of availability or STALE data. The app is for citizens.
- Pricing: the App Store lists it as free. The listed developer is "GOLOVNYI INFORMATSIINO-OBCHYSLIUVALNYI TSENTR, KP".
- URL: https://apps.apple.com/us/app/%D0%BA%D0%B8%D1%97%D0%B2-%D1%86%D0%B8%D1%84%D1%80%D0%BE%D0%B2%D0%B8%D0%B9/id1534007479?l=en-US (read 2026-11-29)
- UNVERIFIED detail: an offline shelter map. It appears only in search results. The city news page (kyivcity.gov.ua) returned a bot challenge and HTTP 403.

### 5. D4H (SaaS; incident and emergency management)
- What it does: modules for Incident Management, Incident Reporting, Personnel & Training, Alerting and Equipment Management.
- Quote: "An easy operating system for emergencies."
- Overlap: a general incident log, alerting and equipment tracking. The homepage text read does not mention shelters, occupancy, sensors or offline use.
- Pricing: the pricing page has a country selector, but no figures appeared in the page text read. It says: "The D4H Volunteer Grant Program provides grants covering a percentage of the annual subscription fee to volunteer-based teams."
- URLs: https://www.d4h.com/ and https://www.d4h.com/pricing (read 2026-11-29)

### 6. Veoci (US; virtual EOC and no-code platform)
- What it does: a virtual Emergency Operations Center with mass notification and business continuity. For government, the site lists "State, county, federal, and municipalities".
- Quotes:
  - Homepage: "A virtual Emergency Operations Center (EOC) with every tool you need to plan, respond, and recover."
  - Blog post dated June 28, 2022: "Veoci, for example, shows emergency managers the specifics of shelter locations as operations progress: the capacity, when spaces will open up, and what resources a location has available."
- Overlap: OCC (shelter capacity and availability, per the 2022 blog post) and ALERT (mass notification is a product line). The pages read do not describe assignment, sensors, route evidence or offline use.
- Pricing: no public price on the pages read. The site offers a demo request only.
- URLs: https://veoci.com/ and https://veoci.com/blog/heatwave-preparedness-shelter-management (read 2026-11-29)

### 7. WIS (Sweden, MCF, formerly MSB)
- What it does: the national web portal where Swedish civil-preparedness actors share information before, during and after disruptions.
- Quote: "WIS är en portal för Sveriges civila beredskap där aktörer delar information före, under och efter samhällsstörningar." [WIS is a portal for Sweden's civil preparedness where actors share information before, during and after societal disruptions.]
- Overlap: inter-agency information sharing, a common operating picture. The page read does not describe shelter occupancy, sensors or assignment. It substitutes for the coordination layer only. ("Copernicus EMS" appears in MCF's site-wide services menu, not in the WIS description.)
- Pricing: not stated on the page read.
- URL: https://www.mcf.se/sv/amnesomraden/samhallsviktiga-kommunikationstjanster/wis/ (requested via msb.se, which redirected here; read 2026-11-29)

### 8. Emergency Shelter Capacity Manager (Pragmatic Works, US)
- What it does: a shelter-operations product for government emergency teams. It covers live capacity, resident intake, placement recommendations and overflow activation.
- Quotes:
  - "Emergency Shelter Capacity Manager brings live shelter capacity, guided resident intake, intelligent placement recommendations, resource readiness, overflow activation, compliance insights, and multi-agency coordination into one unified operational experience."
  - "Place residents with greater confidence using guided intake, household needs assessment, accessibility requirements, transportation details, and Copilot-powered shelter recommendations."
- Overlap: OCC and ASSIGN (placement recommendations). This is the closest functional overlap found. The page text read does not describe air or gas sensing, route evidence, offline use or alert-area checks.
- Vendor: Pragmatic Works. Its site navigation describes it as a Microsoft Power BI / Power Apps training and consulting company. The product page mentions "Copilot-powered shelter recommendations".
- Pricing: no product price on the page read. The "Pricing" links on the site are for its training.
- URL: https://pragmaticworks.com/industry/emergency-shelter-capacity-manager (read 2026-11-29)

### Segment 1 overview

| # | Name | Country / owner | Type | Overlap with Polaris | Price (public) |
|---|------|-----------------|------|----------------------|----------------|
| 1 | RO-ALERT | RO, MAI/IGSU | Public warning (Cell Broadcast) | ALERT (dissemination only) | Public system |
| 2 | DSU app | RO, MAI/DSU | Citizen app with shelter map | Shelter locations | Free |
| 3 | „Gdzie się ukryć” | PL, MSWiA/PSP | Citizen shelter finder | OFFLINE (announced), static capacity, route to shelter | Not stated on page (search: free) |
| 4 | Kyiv Digital | UA, Kyiv city | City app (alerts, shelter reports) | ALERT (receive), crowd-reported shelter closures | Free |
| 5 | D4H | SaaS | Incident and emergency management | Incident log, alerting, equipment | Not shown on page |
| 6 | Veoci | US SaaS | Virtual EOC | OCC (2022 blog), ALERT | Not public |
| 7 | WIS | SE, MCF | National information-sharing portal | Common operating picture | Not stated |
| 8 | Emergency Shelter Capacity Manager | US, Pragmatic Works | Shelter operations | OCC, ASSIGN | Not public |

## Segment 2: humanitarian, NGO and medical posts (roadmap only; verified)

### 9. HeRAMS (WHO)
- What it does: standardised, continuous monitoring of the availability of essential health resources and services, down to the point of service delivery. It also publishes country reports, including one on a conflict setting: "HeRAMS Sudan baseline report 2025: Operational status of the health system" (dated 30 October 2025 on the page).
- Quote: "The HeRAMS Initiative aims to ensure that core information on essential health resources and services is readily available to decision makers at country, regional and global levels."
- Overlap: facility status monitoring, the medical-post analogue of per-shelter status. The page read does not describe live sensors or assignment.
- Pricing: WHO initiative; not sold.
- URL: https://www.who.int/initiatives/herams (read 2026-11-29)

### 10. KoboToolbox
- What it does: form-based field data collection with GPS, offline collection, dashboards and an API. Its free Community Plan is open to humanitarian organisations.
- Quotes (pricing page):
  - "Collect data online and offline with our KoboCollect app or with web forms on all devices, including iOS and desktop"
  - "KoboToolbox enables organizations to thrive in challenging environments by offering our powerful software for free to all nonprofits under our Community Plan."
- Overlap: OFFLINE data capture. It is the layer an NGO would use to build its own facility or shelter tracker. It does not provide assignment, sensors or decision support out of the box, according to the pages read.
- Pricing: free for nonprofits (Community Plan). Paid plans exist; see the pricing page. Tier amounts are not given here because the extracted text interleaved the plan columns.
- URLs: https://www.kobotoolbox.org/ and https://www.kobotoolbox.org/pricing/ (read 2026-11-29)

### 11. WHO EMT Minimum Data Set (EMT MDS)
- What it does: the WHO standard daily reporting form for Emergency Medical Teams. It includes total bed capacity.
- Quotes (WHO Kobe Centre, Health EDRM Knowledge Hub):
  - "The EMT MDS uses a daily reporting form to collect 85 items in four categories during EMT consultations"
  - "Category 2: Daily Summary (6 items): e.g. the total number of consultations, new admissions, total bed capacity"
- Overlap: a reporting standard for medical posts (bed capacity, admissions). A Polaris medical line could export to it rather than compete with it.
- Pricing: WHO standard; not sold.
- URL: https://wkc.who.int/our-work/health-emergencies/knowledge-hub/health-data-management/health-data-collection-tools (read 2026-11-29)

### 12. Sahana Eden (Sahana Software Foundation; open source)
- What it does: an open-source, MIT-licensed humanitarian and disaster-management platform. Its current focus is beneficiary case management.
- Quotes:
  - Official page: "The central focus of EDEN is the management of assistance to individual beneficiaries (case management) with a broad range of support modules."
  - Legacy source, third-party (OSGeo Live 4.5 archive, which describes an older release; the typo is in the source): "Shelter Registry - Tracks the location, distibution, capacity and breakdown of victims in Shelters."
- Overlap: OCC, through the Shelter Registry. Only the older third-party source describes it; the current official page does not confirm it.
- Pricing: free and open source (MIT).
- URLs: https://sahanafoundation.org/eden/ and https://live-archive.osgeo.org/4.5/en/overview/sahana_overview.html (read 2026-11-29)

## Segment 3: protective and medical only, for military, CIMIC and humanitarian medical teams in war and disaster zones (verified)

The pages below were read for their medical and protective functions only. Polaris's offer to this segment excludes targeting, counter-drone functions and threat positions.

### 13. NATO ACT Medical Management MVP (NATO Allied Command Transformation, with NCIA)
- What it does: patient tracking through the chain of care, patient regulation to the most suitable treatment facility, and a real-time directory of military and civilian treatment facilities and evacuation assets. It feeds the NATO Common Operating Picture.
- Quotes (ACT information sheet, PDF):
  - "Medical Treatment Directory. Real time information on medical treatment facilities and evacuation assets, both military and civilian."
  - "Patient Tracking. To keep track of patients as they move through the chain of care from point of wounding to definitive and rehabilitation care."
  - "Medical Management MVP is a joint project between the Innovation and Medical Branches of ACT."
- Overlap: facility capacity and status (OCC for medical posts), and patient regulation, which is the medical analogue of ASSIGN. The PDF does not describe shelters, in-facility air or gas sensing, road-clearance evidence or offline use. It lists a "Mobile friendly version" under future development.
- Pricing: not stated in the PDF.
- URL: https://innovationhub-act.org/wp-content/uploads/2023/09/medical-management-infosheet.pdf (the PDF's metadata creation date is 20 Feb 2023; read 2026-11-29)

### 14. OCHA Humanitarian Notification System (HNS), Ukraine (UN OCHA, UN-CMCoord)
- What it does: the UN civil-military coordination channel. Humanitarian organisations use it to notify the parties to the conflict of their movements and their static sites.
- Quote: "The Humanitarian Notification System (HNS) was established in 2015 at the request of the humanitarian community in Ukraine to inform the parties to the conflict of humanitarian movements — overland, waterborne, and static humanitarian sites — so that this information can be factored into any kinetic military operations planning, in order to avoid harm to civilians and civilian objects from attacks and incidental effects of attacks under International Humanitarian Law (IHL)."
- Overlap: a protective channel for site locations. It is not a status console, and the page does not describe occupancy, sensors or assignment. It is not a feature competitor. A Polaris medical line could respect it and, as an option, export site status to it.
- Operator: the page links an "OCHA Civil-military coordination" resource, an HNS online portal (unocha.my.site.com/hnsukraine) and the address ocha.ukraine.notifications@un.org.
- Pricing: UN coordination service; not sold.
- URL: https://response.reliefweb.int/ukraine/civil-military-coordination (read 2026-11-29)

### Cross-listed from segment 2
- HeRAMS (entry 9) publishes operational-status reports for health systems in conflict settings, such as Sudan 2025.
- WHO EMT MDS (entry 11) is the reporting standard that humanitarian medical teams in disaster zones already use.

## UNVERIFIED (kept out of all tables)

- **LT72 (Lithuania, Fire and Rescue Department under the Ministry of the Interior).** The vendor page https://lt72.lt/kolektyvines-apsaugos-statiniai-priedangos-ir-rusiai/ returned a bot challenge and HTTP 403. Secondary evidence read on 2026-11-29:
  - The public broadcaster LRT says: "All shelters and collective protection facilities in the country can be found on the website LT72.lt, which also contains official guidance on how to prepare for 72 hours of emergencies – not only war, but also natural or man-made disasters." (https://www.lrt.lt/en/news-in-english/19/2672539/lithuania-preps-its-bomb-shelter-network-what-you-should-know)
  - A Google Play search lists an app "LT72" by "Vidaus reikalų ministerija".
  - Features beyond the shelter map are not verified.
- **GDACS (UN / European Commission).** curl hit a JavaScript wall. The fetch tool returned two different "verbatim" first sentences, so no quote is used. GDACS is an alerting and coordination framework, closer to a data source than a competitor.
- **DSB-CIM (Norway, DSB as system owner).** The statsforvalteren.no and dsb.no pages tried returned 404. Search snippets say the base modules are free for municipalities. Not verified.
- **Home Front Command (Israel, oref.org.il).** Returned HTTP 403.
- **KEJO (Finland, field command system).** Only 2011–2014 sources were found. Current status unknown.
- **FEMA / Red Cross National Shelter System.** fema.gov returned HTTP 403.
- **KOVA app (Lithuania, shelter layers usable offline).** Seen only in a search summary. Not opened.
- **Kyiv Digital offline shelter map.** Seen only in search results; see entry 4.
- **US DHA JOMIS / MedCOP / MedHub (US military operational medicine; segment 3).** Both health.mil fact sheets returned a WAF block to curl and to the fetch tool. Search snippets describe MedCOP as near-real-time operational medicine information sharing. Not verified.
- **NCIA Medical Management deployment on NATO Secret networks (Sept 2023), and "MEDICS" (Polish / NATO medical evacuation and coordination system).** Search summaries only.
- **Bundeswehr Medical Service page on medical information for evacuation operations.** The page returned 404.
- **Numbers seen only in search summaries, not used:**
  - 4,538 Romanian shelters.
  - 5,072 / 2,543 / 50.14% non-operational Romanian shelters.
  - 6,453 Lithuanian shelters.
  - 361,000 people without shelter space in Lithuania.
  - 234,735 Polish inventory objects.
  - Re-source any of these from a primary page before use. (The Polish date 22.12.2025 and the 85-item EMT MDS form were later found on primary pages and are used above.)

## Strongest verified competitors (for the business plan)

All seven rows below are verified entries in this file. The caller can swap in the vendors sourced earlier (VACAN, Esri, Genasys, Everbridge, Airthings, WebEOC).

| Competitor | Segment | What it does | Overlap with Polaris | Gap vs Polaris (not described on the pages read) |
|------------|---------|--------------|----------------------|------------------------------------------------|
| Emergency Shelter Capacity Manager (Pragmatic Works, US) | 1. B2G civil protection | "live shelter capacity, guided resident intake, intelligent placement recommendations" | Occupancy, placement or assignment | In-shelter air/gas, time margin with confidence, route evidence, offline use, alert-area check |
| Veoci (US) | 1. B2G civil protection | Virtual EOC for state, county, federal and municipal government; shelter capacity shown (2022 blog) | Shelter capacity, mass notification | Assignment re-solve, sensors, route evidence, offline use |
| „Gdzie się ukryć” (MSWiA/PSP, Poland) | 1. B2G civil protection (national, eastern flank) | Map of more than 70 thousand verified shelter points, with a route to the nearest one | Offline use (announced), static capacity, shelter location | Live occupancy, sensors, officer-side assignment, road-clearance evidence; built for citizens |
| DSU app (MAI/DSU, Romania) | 1. B2G civil protection (home market) | Official citizen app; its map "pot include adăposturi de protecție civilă" | Shelter locations | Live shelter state, assignment, route evidence, offline use; built for citizens |
| RO-ALERT (MAI/IGSU, Romania) | 1. B2G civil protection (home market) | National Cell Broadcast warning channel | Alert dissemination | A pre-send check of the alert area; any shelter or route data |
| NATO ACT Medical Management MVP | 3. Military/CIMIC medical | Patient tracking, patient regulation, real-time directory of military and civilian treatment facilities | Facility status and capacity, patient regulation (medical analogue of assignment) | Shelters, in-facility air/gas, road-clearance evidence, offline use (a mobile version is listed as future work) |
| HeRAMS (WHO) | 2 and 3. Humanitarian medical | Continuous monitoring of health-facility resources and services; Sudan 2025 operational-status report | Facility status | Live sensors, people-to-facility assignment, route evidence, offline use |

## Differentiation (supported only by what was verified)

The verified tools fall into four groups.
- Citizen-facing shelter locators: the DSU app in Romania, „Gdzie się ukryć” in Poland and Kyiv Digital in Ukraine. They show where shelters are, and Poland announced offline use for its finder.
- Public warning channels such as RO-ALERT.
- Inter-agency coordination portals such as WIS in Sweden, and OCHA's HNS for civil-military notification of humanitarian sites.
- Operational suites. In the US, Pragmatic Works' Emergency Shelter Capacity Manager states live shelter capacity and placement recommendations, and Veoci has shown shelter capacity inside a government EOC. On the medical side, NATO ACT's Medical Management MVP tracks patients and treatment-facility capability, and WHO's HeRAMS monitors health-facility status.

Because these tools exist, Polaris should not claim to be unique on occupancy, capacity assignment, facility status or offline operation taken alone. No page read in this session describes the following combination in one tool:
- in-shelter air, gas and CO readings from sensor nodes;
- a per-shelter time margin with a confidence, and explicit stale-data handling;
- road-clearance evidence from Copernicus EMS, Sentinel-1 and drone frames;
- a check of the Galileo EWSS/CAMF alert ellipse before sending;
- an offline console in which the officer approves every evacuation.

In Romania, Polaris could complement the existing citizen tool (the DSU app) and the warning channel (RO-ALERT) as the ISU duty officer's decision layer. It replaces neither, and the brief does not include an integration with either. For segment 3 the same shelter and medical-post status can serve medical and CIMIC teams. As an option, it could export to existing standards and channels (EMT MDS, HNS) rather than compete with them. It never handles targeting or threat positions. This is a statement about what the pages read on 2026-11-29 describe. It does not prove that no competitor offers these features.
