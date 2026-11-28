# MARKET-1: Polaris market sizing, buyers and competitor deep-dive

Research for the business case of **Polaris** (PLAN-2 + HUMANITARIAN-1): terrain-screened, hazard-excluded siting for temporary shelters and medical tents (satellite + drone + ground sensor fusion, with `SIMULATED` drone-emplaced sensor nodes), breathable-air monitoring inside shelters, capacity-aware routing, and humanitarian supply corridors. Facts carry source links. **Estimates are labelled as such.**

- Author: Claude Code (Opus 5.5), gabi200 session `cassini-var2-08`, for @gabi200
- Researched: 28 Nov 2026
- Board post: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373
- Related: RESEARCH-2, DN-RES-5, DN-RES-6, RESEARCH-REQ-1 on the [board](https://github.com/Arlechino00/Cassini-var2/issues/1)

## 1. Executive summary
- **The money is in building and repairing shelters, in the billions. Monitoring is a thin layer on top.**
  - **Poland:** about PLN 34 bn for its 2025–26 civil-protection programme (PLN ~5 bn of it for local governments, shelters included), a **PLN 102.4 bn draft plan for 2027–31**, and a separate PLN 23 bn Security and Defence Fund with **PLN 9.65 bn for shelters**.
  - **Romania:** a **€2.8 bn interior / civil-protection slice in its €16.6 bn SAFE loan**, and a 2026 law letting city halls pay for shelter repairs.
  - **EU:** the proposed UCPM budget for 2028–34 is **€10.7 bn** (the Parliament wants €12.42 bn).
- **Our wedge: proof that the money produced shelters that work, and keep working.** Funders, auditors and ISUs need to know which shelters are open, livable and not full. Today that's checked by inspection visits. Romania's Court of Accounts found **50.14% non-operational** ([DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)), and Galați county has **7 functional of 206** (Puterea, 21 Jan 2026, via [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)).
- **First customer to pitch: ISU Galați plus Galați City Hall** (the city holds the shelter keys and can now fund repairs). Pilot size: **≈€80–110k year one** for ~200 shelters (estimate, §3).
- **Competitors make money in adjacent lanes:**
  - mass alerting (Everbridge, taken private for **$1.8 bn**; Genasys, **$40.8 m** FY25 revenue, of which only **$8.9 m** is software)
  - EOC software (Juvare WebEOC, **~$11.7k–99k per year**)
  - indoor-air monitoring (Airthings, **$6 per device per month**)
  - shelter crowding maps (VACAN, Japan, **~196 municipalities**)
  
  **Nobody we found joins inside-shelter air and hazard checks, live capacity and routing** (RESEARCH-2, DN-RES-5).

## 2. Who pays, and through which money
| Buyer / payer | Why they'd pay | Money route (fact) | Fit |
|---|---|---|---|
| **City halls** (shelter keys; now allowed to fund repairs) | Shows repaired shelters actually work, plus a duty-of-care record | 2026 amendment to Law 481/2004 lets local funds repair block shelters ([Digi24](https://www.digi24.ro/stiri/actualitate/social/adaposturile-civile-din-blocuri-pot-fi-reparate-din-fonduri-publice-locale-presedintele-a-promulgat-legea-3846867)) | **Best first buyer** |
| **ISU / IGSU** (42 ISUs: 41 county inspectorates plus ISU București-Ilfov; ⚠️ unverified on igsu.ro) | Live readiness picture, capacity routing on alerts, fewer inspection trips | MAI's €2.8 bn SAFE slice ([Romania Insider](https://www.romania-insider.com/romania-procurement-list-safe-jan-2026), [defence-industry.eu](https://defence-industry.eu/romania-details-e16-6-billion-safe-investment-plan-with-major-defence-procurements-and-strategic-infrastructure-projects/)). ⚠️ Reported items are vehicles; software isn't confirmed eligible | Strong, slower procurement |
| **Owners' associations** (legally responsible for block shelters) | Cheap compliance evidence instead of fines (fines over 380,000 lei reported in press; ⚠️ primary source URL pending) | Their own funds, or the city halls' new repair route | Volume channel, low price |
| **Poland / Baltics / Finland municipalities** | The same readiness problem, and bigger budgets | PL PLN 9.65 bn for shelters ([gov.pl SDF](https://www.gov.pl/web/funds-regional-policy/the-steering-committee-of-the-security-and-defence-fund-has-adopted-investment-priorities)), PLN ~5 bn for local governments ([WBJ](https://wbj.pl/pln-5-bln-planned-for-local-governments-for-shelters/post/150381)), PLN 102.4 bn draft for 2027–31 ([Pravda](https://www.pravda.com.ua/eng/news/2026/10/06/8056709/), draft, not adopted). Finland has **50,500 shelters for 4.8 m people** ([Finnish MoI](https://valtioneuvosto.fi/en/-/1410869/finland-has-civil-defence-shelters-for-about-4.8-million-people), 2023). Lithuania has **6,513 shelters for 1.6 m** ([LT gov](https://vrm.lrv.lt/en/news/lithuania-seeks-to-learn-from-finland-focus-on-shelter-network-and-crisis-readiness-yrW2), Mar 2026) | Expansion after the RO pilot |
| **EU UCPM / rescEU** | Prevention and preparedness projects, cross-border pilots | €10.7 bn proposed for 2028–34; Parliament wants €12.42 bn ([EPRS](https://www.europarl.europa.eu/thinktank/en/document/EPRS_BRI(2026)782614), [Brussels Times](https://www.brusselstimes.com/2404286/eu-parliament-demands-e12-42b-boost-for-disaster-response-and-health-crises)). 2021–27 baseline: sources disagree (€3.3–3.7 bn) | Grants, not sales |
| **Critical-infrastructure operators** (CER Directive all-hazards assessments) | Staff shelters on site | ⚠️ CER Art. 12 timing and Romania's transposition UNVERIFIED (RESEARCH-REQ-1 answer) | Later |

**Not a buyer: the public.** Civilians get the shelter location and a status band. The tool sends nothing to the public (DN-RES-5).

## 3. Market size (⚠️ estimates, assumptions explicit)
**Unit price assumptions** (ours, anchored on comparables):
- **Node:** ≈ €250 installed. That's our kit's parts, roughly €80–120 (ZE03-CO, LD2410, PMS5003T, MQ-5, ESP32-S3; unverified retail), plus enclosure and install. The comparable is Aireavu's G-Cloud IAQ sensor at £200 hardware ([G-Cloud 15 pricing](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/724863/716525533152874-pricing-document-2026-01-29-1032.pdf)).
- **Software:** ≈ €120 per shelter per year. The comparable is Airthings for Business at $6 per device per month, about $72 a year ([Airthings](https://www.airthings.com/business)). We add capacity, routing and escalation on top.
- **County platform licence:** ≈ €20–40k per year. The comparable is Juvare WebEOC: $11,680 for 25 users ([Florida county packet](https://content.govdelivery.com/attachments/FLNORTHPORT/2025/11/21/file_attachments/3469942/SS26-44%20Notice%20of%20Intent-%20JUVARE%20ADA%20COMPLETE%20PACKET.PDF)), $29,295 for 51–75 users and $99,225 for 301–350 users ([AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-4y37htqycsvoq)).

| Layer | Basis | Hardware (one-off) | Recurring per year |
|---|---|---|---|
| **SOM: pilot, Galați county** | 206 shelters (Puterea, 21 Jan 2026) + 1 platform | ≈ €52k | ≈ €25k software + €25k platform ≈ **€50k** |
| **SAM: Romania** | 5,072 shelters (Court of Accounts) + 42 county platforms | ≈ €1.3 m | ≈ €0.6 m + €0.8–1.7 m ≈ **€1.4–2.3 m** |
| **TAM: known eastern-flank / Nordic shelters** | RO 5,072 + FI 50,500 + LT 6,513 = 62,085. **Poland excluded: no shelter count found** | ≈ €15.5 m | ≈ **€7.5 m** + platforms |

- **Reading:** this is a **niche, government-procured market**. The software alone isn't a venture-scale TAM. The upside lies in (a) Poland's much larger programme and (b) packaging it as **verification for the billions being spent on shelters**. As illustration only: 0.5% of Poland's PLN 9.65 bn shelter line is ≈ PLN 48 m (~€11 m).
- **Contrarian points:**
  - Governments may simply add a sensor requirement to shelter construction tenders and buy from big integrators.
  - Romanian procurement is slow.
  - SAFE spending reported so far is on vehicles.
  - Shelter owners (associations) have little money, and the 2026 law only says city halls *may* pay.

## 4. Competitor deep-dive: how they make money, and the gap
| Company | Lane | Money facts | What they lack for our use case |
|---|---|---|---|
| **Everbridge** | Critical event management, mass alerting | Taken private by Thoma Bravo for **$1.8 bn** at $35.00 per share, 2024 ([Cooley](https://www.cooley.com/news/coverage/2024/2024-02-05-everbridge-enters-into-definitive-agreement-to-be-acquired-by-thoma-bravo-for-1-5-billion), [Thoma Bravo](https://www.thomabravo.com/press-releases/everbridge-enters-into-amended-merger-agreement-with-thoma-bravo)) | Cloud-centric. No in-shelter sensing, no capacity routing |
| **Genasys** (Protect EVAC, LRAD) | Evacuation zoning, sirens, alerting | **FY25 revenue $40.8 m** (+69.8%). Hardware $31.8 m, software only **$8.9 m**. Net loss $18.1 m ([Genasys FY25](https://www.genasys.com/resources/genasys-inc-reports-fiscal-year-2025-financial-results)) | Hardware-led sirens and zones. No shelter interior or occupancy. **Lesson: government money flows to hardware projects** (a $13.2 m Puerto Rico EWS) |
| **Juvare WebEOC** | EOC operations software | ~$11.7k–99k per year by user count (sources above) | Staff-entered data. No sensors or routing |
| **Esri Emergency Shelter Mgmt** | Shelter dashboards | Inside ArcGIS licensing. Occupancy is **typed in by staff** ([DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)) | No live sensing or air and hazard checks |
| **Airthings / Kaiterra** | Indoor air quality | $6 per device per month (Airthings). Kaiterra says it doesn't charge for monitoring separately ([Kaiterra](https://learn.kaiterra.com/en/resources/how-much-does-iaq-monitoring-cost)) | Offices, not shelters. CO₂/VOC focus, **no CO alarm logic**, no capacity, no routing, needs connectivity |
| **VACAN** (Japan) | Shelter crowding maps for evacuees | **~196 municipalities by Dec 2021**, >10,000 shelters, ~15% of the population covered ([Cabinet Office case study](https://www.cas.go.jp/jp/seisaku/kokudo_kyoujinka/r4_minkan/pdf/029.pdf), [ITmedia](https://www.itmedia.co.jp/business/spv/2109/03/news125.html); ⚠️ 2021 data, no pricing) | **The closest precedent, and the best proof of demand**: municipalities pay to show shelter crowding. Display only: no air and hazard checks, no capacity-limited assignment, no offline mesh |
| **Dryad Networks** | LoRa mesh sensors for wildfire | €10.5 m Series A (2022), then €8.9 m in 2024 (€3.8 m ERDF grant + €2.5 m equity) ([RCR Wireless](https://www.rcrwireless.com/20241023/internet-of-things-4/dryad-networks-raises-e8-9m-for-drone-system-to-combat-wildfires)). Drone dispatch "coming 2027" | Wildfire only. **Shows EU public money (ERDF) funds sensor-mesh resilience** |
| **Furmanova et al. 2026** (UA, academic) | Shelter ranking under threat | — | No sensors, flow or deployment (DN-RES-5) |

**Positioning line for Polaris, from the evidence:** *"VACAN proved cities pay to show shelter crowding. Airthings proved buildings pay about $6 a month per sensor. Nobody fuses satellite, drone, and ground sensor data to screen terrain-suitable medical-tent and shelter sites, verify whether existing shelters are **open, breathable and not full**, and route people and humanitarian supplies offline."*

## 5. Recommendation
1. **Pitch the buyer as City Hall plus ISU Galați, funded through the city halls' new shelter-repair power.** Product line: *"repair money buys concrete; we prove it works, every day."*
2. **Business model:** per-shelter hardware (≈ €250) plus a per-shelter subscription (≈ €120 a year), plus a county platform licence. Say "estimate" on the slide.
3. **Expansion story:** Romania, then Poland, with its biggest budgets but no shelter count found; then the Baltics and Finland, which have shelter inventories.
4. **Funding to name:** CASSINI mentoring; UCPM prevention/preparedness calls; ERDF regional grants (Dryad precedent). SAFE only if a software or equipment line is confirmed.
5. **Don't claim** a market size beyond the table, "first", or that SAFE funds software.

## 6. Risks and caveats
- Unit prices and the platform licence are **our estimates**. No Romanian civil-protection software tender price was found.
- Romania's ISU count (42) is from memory.
- The Poland 2027–31 figure is a **draft**, and sources disagree on its scope.
- The Finland and VACAN data are from 2023 and 2021.
- The kit's BOM prices are unverified retail estimates.

## Open questions

- No buyer has been interviewed yet. The demand signals are mentor feedback (MENTOR-2/3/4) and the VACAN precedent.
- Ask a county ISU or city hall what it would pay per shelter per year.
