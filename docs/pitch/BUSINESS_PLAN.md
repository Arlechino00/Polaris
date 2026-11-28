# Polaris business plan

Draft of 28 Nov 2026, for the jury, the mentors and the team. 12th CASSINI Hackathon, Bucharest, 27–29 Nov 2026, Challenge 2 (space-enabled crisis response and civil resilience). Submission is due Sun 29 Nov at 15:00 Europe/Bucharest, and pitches start at 15:30.

This plan follows the CASSINI Business Design Playbook (Verhaert and Novaspace) step by step, in its order. Each section names the playbook page and tool it answers. It ends with a one-page summary, the open questions and the sources.

How to read the tags:

| Tag | Meaning |
|---|---|
| OPEN | We have no evidence yet. The text says what we would need to find out. |
| ESTIMATE | Our own number. Its assumption is written next to it. |
| UNVERIFIED | Taken from team research that flagged it as not re-checked. |
| SCENARIO, SIMULATED, REPLAY | Demo data that is not live. Same labels as the console. |
| REAL DATA, LIVE HW | Real public data, or our real hardware. |

Ground rules we kept while writing: no claim that a place is "safe", no "first", no "lives saved", no certified life safety, and no claim that Galileo locates callers. Polaris is civil only. It does no targeting and no counter-drone work, and it publishes no map of shelters or medical points. Nobody on the team has interviewed a buyer yet, so every buyer statement below is a hypothesis.

## Step 1: Idea and team

Playbook pp. 3–7. Lead questions: who is who, how the team formed, how we organise roles, and what our goals are.

### 1.1 The idea

After a drone strike or a debris alert, a county civil-protection duty officer (ISU, Inspectoratul pentru Situații de Urgență) has to decide where people can still go. Polaris is the officer's console for that decision. It shows:

- how long each shelter stays usable, as a time margin with its confidence;
- where people still fit, by assigning population blocks to shelters within each shelter's capacity, and re-solving on every event;
- whether a sensor inside a shelter has flagged gas, CO, smoke, a locked door or a power cut, from nodes in the shelter (CO, gas, air, occupancy, door, power) that send encrypted frames over a quiet radio link;
- which roads are confirmed clear, from Copernicus EMS, Sentinel-1, drone frames and the nodes;
- how much the Galileo emergency-alert ellipse (EWSS/CAMF) would over-alert or miss, before anyone sends it.

The officer approves every evacuation. The console runs offline on one laptop.

### 1.2 Build your perfect team (p. 4)

The playbook asks for a CEO, CTO, CMO, CDO, CBO and one open role. We are three people. The table maps what each person actually does today to the closest playbook role. Nobody has a formal title yet.

| Playbook role | Who | What they do on Polaris | Evidence |
|---|---|---|---|
| CEO (leadership, business development) | OPEN | No one is named. Arlechino00 owns the repository and ran the direction votes. DoubleNico is the integration owner. | [TEAM_PLAN](../TEAM_PLAN.md), [INTEGRATION-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237903821) |
| CTO (technical EO product) | Arlechino00 | Copernicus and OSM preprocessing, the engine (time margins, capacity-limited assignment), Route Verdict on drone frames and Sentinel-1 | ENGINE-1 and ROUTE-1 rows in the team plan |
| CTO, hardware half | gabi200 | ESP32-S3 shelter node, encrypted frames, gateway, event assessment, mesh simulator | NODES-1 row |
| CMO (marketing, pricing, sales) | gabi200, informally | Wrote the market sizing and pricing research | [MARKET-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373) |
| CDO (UI and UX) | DoubleNico | The officer console and the CAMF ellipse audit | UI-1 row, [UI-1 READY](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240355870) |
| CBO (business modelling) | DoubleNico | Pitch deck, 2-page summary, this plan | UI-1 row |
| Open role | OPEN | Someone who sells to public bodies and knows Romanian procurement | Gap, see 1.3 |

Full names, titles and a public contact are OPEN. The team decides what goes on the title slide.

### 1.3 Team formation (p. 5)

Task 1, competences. We have three of the playbook's target three to five members. Each member works with an AI coding agent, and the humans make the decisions and approve merges on the [board](https://github.com/Arlechino00/Cassini-var2/issues/1).

| Competence | Covered? |
|---|---|
| Earth observation processing (Sentinel-1, EMS, OSM) | Yes, Arlechino00 |
| Embedded hardware, radio, cryptography | Yes, gabi200 |
| Map UI, integration, research | Yes, DoubleNico |
| Selling to public bodies, procurement | No |
| Romanian civil-protection operations from the inside | No. We have mentor and practitioner input only. |
| Legal, certification, product liability | No |

Strengths and weaknesses per person are OPEN. The playbook asks the team to discuss them, and we have not.

Task 2, ideation and a common vision. The idea changed three times, and each change is on the board:

1. MEDPOINT, a hidden medical-point siting tool. Mentors called it "not very niche", and MENTOR-1 said satellites are too slow for war, because crews send a drone to scout a route about 30 minutes before people move ([MENTOR-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238120259)).
2. The team voted for the war direction, civil only, 3 of 3 ([DIRECTION-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238764824)).
3. PLAN-2 added capacity (MENTOR-2: don't send everyone to one shelter) and monitoring inside shelters ([SHELTER-MON-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239401533)). The team agreed to build it ([GO-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239473899)) and named it Polaris ([BRAND-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240938692)).

### 1.4 Coaches and mentors (p. 6)

| Playbook mentor role | Name | What we got |
|---|---|---|
| Chief mentor (business in the EO market) | OPEN | None named |
| Product mentor | OPEN | MENTOR-1: satellites are slow, drones check routes about 30 min ahead. MENTOR-2: capacity limits for shelters and medical tents ([MENTOR-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7238845913)) |
| Design mentor | OPEN | None |
| Marketing mentor | OPEN | None |
| IP lawyer | OPEN | None |
| Investor | OPEN | None |
| EO expert | OPEN | None named. MENTOR-3 pointed us to decision models, topography and heat, and works at Vakyn, a company that builds decision models ([MENTOR-3](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239058913)) |
| Other: field practitioner (Ukraine) | OPEN | Power, maintenance, radio emissions and link security decide whether a system survives in the field ([FIELD-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239507037)) |
| Other: MENTOR-4 | OPEN | Suggested a civilian site-risk assessment as a separate business line ([MENTOR-4](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239123628)) |

Mentor names are OPEN. The posts only paraphrase what was said.

### 1.5 Goals as a team (p. 7)

The big dream: shelters in Romania's eastern counties report every day whether they are open, not full and free of gas or CO alarms, and on an alert day the officer sees how long each one lasts and where people still fit.

1. Submit a working demo and the 2-page summary by Sun 29 Nov, 15:00 Bucharest.
2. Show one honest chain on stage: a sensor trigger, the shelter goes unusable, new arrivals are reassigned, the officer approves. Every layer carries its label.
3. PROPOSED: hold five structured conversations with ISU and city hall staff by 31 Mar 2027.
4. PROPOSED: agree a small pilot with Galați City Hall and ISU Galați in 2027.
5. PROPOSED: publish our test protocol, raw logs and failures, as Jammertest does for GNSS testing ([DN-RES-7](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239551942)).
6. Keep the civil-only rules in every version.

Goals 1, 2 and 6 come from the team plan. Goals 3 to 5 are proposals that nobody has agreed yet. OPEN: the team has not agreed whether to continue after the hackathon. The 2026 CASSINI guide stresses that commitment, according to our research notes ([TRACK-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237940240)).

## Step 2: Customer opportunity

Playbook pp. 8–12. Lead questions: who the customers and users are, what problems they have, and which customer questions matter most.

### 2.1 Users and customers are different people

| Who | Role in the business | Why |
|---|---|---|
| ISU county duty officer (Galați, then Tulcea) | Main user | Decides where people go and approves evacuations |
| Shelter staff | Secondary user | Keep the occupancy tally, get local alarms |
| Node maintainers | Secondary user | Swap batteries, fix faulty or silent nodes |
| Galați City Hall | Likely payer | Holds the shelter keys ([DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329)). A 2026 amendment to Law 481/2004 lets local funds pay to repair block shelters ([Digi24](https://www.digi24.ro/stiri/actualitate/social/adaposturile-civile-din-blocuri-pot-fi-reparate-din-fonduri-publice-locale-presedintele-a-promulgat-legea-3846867)) |
| ISU / IGSU (Ministry of Internal Affairs) | Payer, slower | Owns the operational picture. Procurement is slower. |
| Residents | Beneficiaries, not users | Polaris sends nothing to the public. Warnings stay with the authority through RO-ALERT. |

OPEN: who signs a contract in each body, and from which budget line.

### 2.2 Customer persona (p. 10)

This persona is built from public sources, the board's research and mentor input. No officer has seen it yet.

| Field | Persona: ISU Galați duty officer |
|---|---|
| Role or job title | Duty officer in the county ISU operations room (exact title OPEN) |
| Age, gender | OPEN. We have no data and will not invent it. |
| Key characteristics | Works shifts. Decides under time pressure with partial and stale data. Does not hold the shelter keys; City Hall does ([DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329)). Works in eastern Romania, where drones have hit buildings: a 200 m evacuation in Galați on 25 Apr 2026 ([Agerpres](https://agerpres.ro/english/2026/04/25/igsu-drone-crash---possible-explosive-payload-residents-evacuated-within-200-metre-radius--1550027)) and a drone hit on a 10-storey block on 29 May 2026, with about 70 people evacuated ([Reuters/AFP via Express Tribune](https://tribune.com.pk/story/2610370)). |
| Goals | Get people under cover before the next wave. Avoid sending anyone to a locked, full or unusable shelter. Keep a record of each decision. |
| Needs | Which shelters are open now, how many places are left, whether the air inside is still fine, which roads are clear, and how old each piece of information is |
| Frustrations and pains | Shelter lists give addresses only, with no capacity or status ([InfoCons list](https://infocons.ro/harta-adaposturilor-pentru-situatii-de-urgenta-din-romania/?county=galati)). 2,543 of 5,072 civil-protection shelters were non-operational, 50.14% (Court of Accounts, 3 Apr 2025, via [Digi24](https://www.digi24.ro/stiri/actualitate/audit-asupra-adaposturilor-civile-din-romania-insalubre-putine-in-jur-de-600-000-de-persoane-pot-fi-adapostite-in-caz-de-razboi-3183747)). Galați county has 206 shelters, 7 of them functional, 168 partly and 31 not working (Puterea, 21 Jan 2026, [article](https://www.puterea.ro/?p=548183), figures checked in [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)). Satellite maps arrive days late (MENTOR-1). GNSS interference is listed for the eastern Bucharest FIR ([UK CAA SN-2025/006](https://www.caa.co.uk/publication/download/25010)). |
| Key influencers | The ISU inspector-in-chief, IGSU procedures, the mayor and City Hall (keys, repair money), MApN for military incidents. The county emergency committee's role is UNVERIFIED. |
| Other applications | Floods (we replay the Copernicus EMS EMSR758 flood near Galați), gas leaks, heat in crowded shelters. All roadmap. |
| Feature requests | None collected from officers. OPEN. From mentors and the practitioner: capacity limits (MENTOR-2), a route check just before people move (MENTOR-1), battery and fault reporting and a quiet radio (FIELD-1). |

A second persona, the head of civil protection at Galați City Hall, is OPEN. We know only that City Hall holds the keys and may now fund repairs.

### 2.3 Choose the target segment (p. 11)

All numbers in this table come from [MARKET-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373) unless a link is given. Money figures in the "market value" row are public budgets for shelters in general, not budgets for software like ours.

| | Segment 1: Romanian county ISU plus city hall | Segment 2: owners' associations (block shelters) | Segment 3: Poland, Baltics, Finland municipalities | Segment 4: critical-infrastructure operators |
|---|---|---|---|---|
| Market value: size | 5,072 shelters (Court of Accounts). Romania's €16.6 bn SAFE plan has a €2.8 bn interior and civil-protection slice ([Romania Insider](https://www.romania-insider.com/romania-procurement-list-safe-jan-2026)) | Share of the 5,072 that sit in blocks: OPEN | Finland 50,500 shelters ([Finnish MoI](https://valtioneuvosto.fi/en/-/1410869/finland-has-civil-defence-shelters-for-about-4.8-million-people), 2023). Lithuania 6,513 ([LT gov](https://vrm.lrv.lt/en/news/lithuania-seeks-to-learn-from-finland-focus-on-shelter-network-and-crisis-readiness-yrW2), Mar 2026). Poland: PLN 9.65 bn for shelters in its Security and Defence Fund ([gov.pl](https://www.gov.pl/web/funds-regional-policy/the-steering-committee-of-the-security-and-defence-fund-has-adopted-investment-priorities)); shelter count not found | OPEN |
| Market value: growth | New 2026 law lets city halls fund repairs | OPEN | Poland's draft 2027–31 plan is PLN 102.4 bn ([Pravda](https://www.pravda.com.ua/eng/news/2026/10/06/8056709/), draft, not adopted) | CER Directive risk assessments, timing for Romania UNVERIFIED |
| Market value: margins | OPEN | Low price, low margin (ESTIMATE) | OPEN | OPEN |
| Access: competitors | Inspection visits today. Global vendors (Esri, Everbridge, Genasys); their presence in Romanian civil protection is OPEN | Fines and inspections; no product found | Local integrators, national apps such as Poland's "Gdzie się ukryć" (no capacity) | Site-risk vendors (Maplecroft, Crisis24), UNVERIFIED |
| Access: channels | Direct, through the CASSINI network and mentors | City halls or administrators | Partners or integrators | Direct enterprise sales |
| Access: regulatory path | Public procurement; EU AI Act logging and human oversight; GDPR | Housing law | Each country's procurement and shelter rules | CER Directive (EU) 2022/2557 |
| Our expertise: money to enter | None raised | None | None | None |
| Our expertise: network | Mentors at the hackathon only | None | None | None |
| Our expertise: capability | Working prototype on Galați data | Same product, simpler | Same product; no Polish, Baltic or Finnish language or contacts | Would need a different product (MENTOR-4 site risk) |

Choice: Segment 1, starting with Galați. It has the clearest pain, our demo already runs on Galați data, and the 2026 law gives City Hall a way to pay. Segment 3 is the expansion market. Segment 2 is a possible volume channel later. Segment 4 needs a different product.

### 2.4 Size the opportunity

ESTIMATE throughout. Unit prices come from MARKET-1 and rest on comparables:

- Node, installed: about €250. Parts for our kit cost roughly €80–120 at unverified retail prices. Aireavu's air-quality sensor lists at £200 of hardware on G-Cloud 15 ([pricing document](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/724863/716525533152874-pricing-document-2026-01-29-1032.pdf)).
- Software: about €120 per shelter per year. Airthings for Business charges $6 per device per month, about $72 a year ([Airthings](https://www.airthings.com/business)). We add capacity, routing and escalation on top.
- County platform licence: about €20,000–40,000 a year. Juvare WebEOC costs $11,680 for 25 users ([Florida county packet](https://content.govdelivery.com/attachments/FLNORTHPORT/2025/11/21/file_attachments/3469942/SS26-44%20Notice%20of%20Intent-%20JUVARE%20ADA%20COMPLETE%20PACKET.PDF)) and $29,295 for 51–75 users ([AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-4y37htqycsvoq)).

| Layer | Basis | Hardware, one-off | Recurring per year |
|---|---|---|---|
| SOM: Galați county | 206 shelters × €250; 206 × €120; one platform at €20–40k | €51,500 | €24,720 + €20,000–40,000 = €44,720–64,720 |
| SAM: Romania | 5,072 shelters; 42 county platforms (the count of 42 is UNVERIFIED) | €1.27 m | €0.61 m + €0.84–1.68 m = €1.45–2.29 m |
| TAM: known eastern-flank and Nordic shelters | Romania 5,072 + Finland 50,500 + Lithuania 6,513 = 62,085. Poland is excluded because no shelter count was found. | €15.5 m | €7.45 m, plus platforms (count OPEN) |

Year one in Galați is €51,500 + €24,720 + €20,000–40,000, so about €96,000–116,000. MARKET-1's summary says €80–110k; its own table sums to the higher range, and we use ours. If nodes go only into the 175 shelters that are functional or partly functional, year one is about €85,000–105,000.

This is a small, government-procured niche. Software alone is not a venture-scale market. MARKET-1's illustration: 0.5% of Poland's PLN 9.65 bn shelter line would be about PLN 48 m (about €11 m). MARKET-1 gives it as an illustration only.

Contrarian points (market-research quality gate):

- Governments may simply add a sensor clause to shelter construction tenders and buy from large integrators.
- Romanian procurement is slow.
- Reported SAFE purchases so far are vehicles. Software eligibility is not confirmed.
- Owners' associations have little money, and the 2026 law says city halls may pay, not that they must.
- A shelter that is locked or flooded gains nothing from a sensor. The real pilot may be the 7 functional shelters, not 206.

### 2.5 Homework list (p. 12)

1. Interview three to five ISU duty officers with the questionnaire in 4.5. Ask what they check today during a drone alert and how long it takes.
2. Ask Galați City Hall who holds the keys, what an inspection round costs, and who would sign a pilot.
3. Get the real capacity and condition of ten Galați shelters. Demo capacities are SCENARIO today.
4. Confirm the number of county inspectorates (42 is UNVERIFIED).
5. Search the Romanian public procurement system (SEAP/SICAP) for civil-protection software and sensor tenders and their prices.
6. Find out whether SAFE, UCPM or ERDF money can pay for sensors and software, not only buildings and vehicles.

## Step 3: Customer problem

Playbook pp. 13–16. Lead questions: does the solution fit the problem and the customer, how can we validate the fit, and what is the X-factor.

### 3.1 Problem statement

In the go-to-market skill's format:

> County civil-protection officers in eastern Romania struggle to send people to shelters that are open, not full and free of gas or CO problems, because shelter status is known only from inspection visits and static lists, and nothing we found reports it live. This costs them time during an alert and risks people at a locked or overcrowded door: in Kyiv on 1 Jun 2023, three people died outside a locked shelter (Pravda, Meduza and Kyiv Independent, as checked in [DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329)). Existing tools fail because they show where shelters are, or ask staff to type occupancy, but none measures what is happening inside, limits each shelter to its capacity, and tells the officer how old the information is.

The cost of the pain in money or minutes is OPEN. We have no measured baseline for how long an officer takes today.

### 3.2 Task 1: online evidence search (p. 14)

| Check | What we found | Status |
|---|---|---|
| Keyword popularity (Google Trends, Keyword Planner) | Not run | OPEN. Terms to test: "adăposturi protecție civilă", "adăpost Galați", "shelter capacity" |
| Existing competition | Three research passes on the board: [RESEARCH-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239246305), [DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329), [MARKET-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373). Every part exists somewhere. Nothing found combines them (see 4.3). | Done, with search limits noted in those posts |
| Google Patents | Not run | OPEN |
| Startup databases, Copernicus Masters, past CASSINI teams | Castopini's ECHO-SWARM, a Romanian CASSINI project: a Sentinel-1 flood map removes roads, then shortest path to shelters, with no capacity limits ([TAIKAI](https://taikai.network/cassinihackathons/hackathons/space-for-water/projects/cmo1clr2r03bbx99odd9y4ca2/idea)). EscapeWar.net, HIRIS Guider and OrbitResQ were named but not checked. | Partly done |
| Alternative solutions | Inspection visits; the static shelter list; phone calls; Esri shelter dashboards where staff type occupancy by hand ([Esri](https://www.esri.com/arcgis-blog/products/arcgis-solutions/emergency-management/emergency-shelter-management)); unofficial Israeli apps (Sheltr, Miklat) with open status | Done |

The playbook calls this step a "moment of truth". Our idea survived it with one correction: dynamic shelter assignment and live crowding displays already exist (a Taipei 2025 paper, VACAN in Japan), so we pitch the combination only ([DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)).

### 3.3 Recognise the most important problems and segments (p. 15)

Scale 1 (low) to 5 (high). These are draft scores for the team to confirm. No buyer has seen them.

| # | Customer problem | Important | Tangible | Unsatisfied | Lucrative | Total |
|---|---|---|---|---|---|---|
| 1 | The officer does not know which shelters are open and usable right now | 5 | 4 | 5 | 3 | 17 |
| 2 | Funders and city halls cannot prove that repair money produced shelters that work | 4 | 4 | 4 | 4 | 16 |
| 3 | People are all sent to the nearest shelter, which overfills | 4 | 3 | 4 | 3 | 14 |
| 4 | The air inside a full, sealed shelter turns dangerous (generator CO, CO₂) | 5 | 3 | 4 | 2 | 14 |
| 5 | After a strike, nobody knows which roads are still passable | 4 | 4 | 3 | 2 | 13 |
| 6 | The alert area is too coarse: it warns too many people or misses some | 3 | 2 | 4 | 1 | 10 |

Reasons for the scores:

- Problem 1 is tangible because of the Court of Accounts audit and the Kyiv case. It is unsatisfied because the lists have no status at all.
- Problem 2 scores highest on "lucrative" because money for repairs exists and the 2026 law opened a route. It came from MARKET-1's reading, not from a buyer.
- Problem 4 has no Romanian incident data behind it. Tangible gets a 3, and the evidence is OPEN.
- Problem 5 is partly solved in Ukrainian practice by drone scouting (MENTOR-1).
- Problem 6 is low on "lucrative" because nobody buys an alert audit on its own. Whether Romania uses Galileo EWSS today is OPEN.

The two top problems are about knowing shelter status every day, not only on alert day. The business case should lead with daily readiness (problems 1 and 2). The crisis console (problems 3 to 6) is what the demo shows, and it stays the reason the readiness data matters.

### 3.4 Task 2: idea development and problem redefinition

We redefined the problem twice:

- From "where to put a hidden medical point" to "where people can go now". The trigger was mentor feedback that MEDPOINT was not niche, and MENTOR-2's point about capacity.
- From "find a shelter" to "trust the shelter you find". The trigger was SHELTER-MON-1 and the evidence that half the shelters do not work.

The scoring in 3.3 suggests a third redefinition for the business: "prove every day that each shelter is open, not full and has no gas or CO alarm". The product barely changes. The heartbeat, the self-test and the maintenance list already exist. What changes is the message and the buyer.

### 3.5 Task 3: team roles planning

| Area | Owner | Responsibility after the hackathon (proposal) |
|---|---|---|
| Engine, EO data, route evidence | Arlechino00 | Real shelter capacities, a GHSL population layer in place of scenario blocks |
| Nodes, radio, power | gabi200 | Measure power per mode, LoRa radio, deep sleep, enclosure |
| Console, integration, buyer research | DoubleNico | Run the interviews in 2.5, keep the plan current |
| Sales and procurement | OPEN | Needs a fourth person or a mentor |

Personality traits and working styles are OPEN; the playbook asks us to discuss them.

### 3.6 How we would validate the fit

No validation with a buyer has happened. The plan:

1. Show the console on replay to three to five ISU officers and ask the questions in 4.5.
2. Run one tabletop exercise with ISU Galați on the replay data and time how long a reassignment decision takes with and without Polaris. No baseline exists today.
3. Ask City Hall to name a price per shelter per year, before we name ours.

### 3.7 The X-factor

Silence is evidence. When a node stops reporting or GNSS is jammed, Polaris does not keep showing the last green status. The time margin widens, the shelter counts as full for new arrivals, and the maintenance list names the node. The officer always sees how old and how sure each number is. In what we checked, no competitor treats stale data this way (see 4.3).

### 3.8 Homework list (p. 16)

1. Run the keyword search in 3.2.
2. Run a patent search on "shelter occupancy sensor capacity assignment".
3. Check the past CASSINI winners named in 3.2.
4. Find any Romanian incident of CO or CO₂ build-up in a shelter or basement.
5. Measure how long an officer takes today to find a free shelter, in an exercise.
6. Confirm whether Romania uses Galileo EWSS today.

## Step 4: Products and services

Playbook pp. 17–23. Lead questions: how to design a differentiated value proposition, how to design a minimum viable product, and how to plan for growth.

### 4.1 Task 1: value proposition design (pp. 18–20)

Customer needs ranked by importance. This is a draft ranking for the team to confirm.

| Rank | Need or pain | Critical value | Promise | Key features |
|---|---|---|---|---|
| 1 | Know which shelters are open and usable now | Freshness of each status | Every shelter shows its status and how old that status is | Node heartbeats, `ok`/`degraded`/`unusable` status, freshness `LIVE`/`ESTIMATED`/`STALE`, maintenance list |
| 2 | Send people where they still fit | Capacity respected | No shelter is assigned past its capacity, and the plan is re-solved on every event | Capacity-limited assignment (min-cost flow), anti-herding buffer, re-solve on `full`/`unusable`/`BLOCKED` |
| 3 | Know how long each place stays usable | Honest uncertainty | A time margin with a low and high bound, which widens when data is stale or GNSS is jammed | Time margins, confidence, stale-data and jamming handling |
| 4 | Know the air inside is still fine | Early warning, few false alarms | A sensor trip makes the shelter unusable for new arrivals and raises an evacuation request | Gas, CO, smoke, CO₂, temperature, door and power readings; a single cheap-sensor spike is a suspected fault until a second signal confirms it within 120 s; an installed gas alarm's trip counts at once |
| 5 | Use roads that are still passable | Evidence per road segment | Each segment is CLEAR, BLOCKED or UNSURE, with its source | Route Verdict from EMS, drone frames, Sentinel-1 ranking and node reports |
| 6 | Keep control and a record | Accountability | Nothing evacuates on its own; every decision is logged with the layer that answered | Approve and Hold screen, decision log |
| 7 | Alert the right area | Fewer people warned for nothing, nobody missed | The CAMF ellipse is checked against the cordon before sending | CAMF ellipse audit: over-alert and missed-block counts |

Polaris is not a certified alarm and does not replace one. It reads an installed gas alarm when there is one.

### 4.2 Task 2: value and attribute map

| Value to the customer | Attributes that deliver it |
|---|---|
| Time saved during an alert | One screen with status, capacity, routes and requests; re-solve on every event |
| Trust in the numbers | Labels on every layer (`LIVE HW`, `REAL DATA`, `REPLAY`, `SCENARIO`, `SIMULATED`, `STUB`); data age on every status |
| Accountability | Human approval, decision log (EU AI Act logging and oversight) |
| Works when things break | Offline on one laptop; encrypted frames; margins that widen on silence or jamming |
| Proof of readiness for funders | Daily heartbeats, self-test, maintenance list |
| Discretion | No public map of shelters or medical points; medical-tent data only in the coordinator build |

Sanity check, as the playbook asks: the features match the crisis promise. The readiness promise (value 5) rests on the maintenance list and heartbeats, which exist but are a small part of the demo. A readiness report for a city hall is not built. It is the main gap between the business case and the product.

### 4.3 Task 3: differentiation and USP (concept sharpening, benchmark)

Benchmark against the closest alternatives. "Partial" means a related capability with a stated limit. Sources: [MARKET-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373), [RESEARCH-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239246305), [DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329), [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353).

| Capability | Polaris (prototype) | VACAN (Japan) | Esri shelter management | Genasys, Everbridge | Airthings | Furmanova et al. 2026 | ECHO-SWARM | Taipei 2025 paper |
|---|---|---|---|---|---|---|---|---|
| Live occupancy | Yes, staff tally on the node | Yes, crowding display | Partial, typed by staff | OPEN | No | Proposed, not built | No | Yes, in a model |
| Air and gas inside the shelter | Yes | No | No | No | Partial, offices, no CO alarm logic | No | No | No |
| Capacity-limited assignment | Yes | No | No | OPEN | No | No, everyone gets the top shelter | No | Yes |
| Route evidence | Yes, EMS, drone, Sentinel-1, nodes | No | OPEN | Partial, evacuation zones | No | No | Partial, flood only | OPEN |
| Stale data and GNSS jamming handled | Yes | OPEN | No | OPEN | No | Partial, lowers old data's weight | No | OPEN |
| Works offline | Yes | OPEN | OPEN | No | No | Not a product | OPEN | Not a product |
| Galileo alert-ellipse check | Yes, CAMF ellipse | No | No | No | No | No | No | No |
| Deployed with paying customers | No | Yes, about 196 municipalities by Dec 2021 ([Cabinet Office](https://www.cas.go.jp/jp/seisaku/kokudo_kyoujinka/r4_minkan/pdf/029.pdf)) | Yes | Yes | Yes | No | No | No |

"No" means our searches did not find the capability. Several searches were rate-limited, as the source posts say, so a "No" is weaker than a "Yes".

USP: in what we checked, no deployed system or paper combines capacity-limited assignment re-solved on live events from authenticated shelter nodes, time margins that widen with stale data or GNSS jamming, and a pre-send check of the Galileo alert ellipse. We pitch the combination, not any single part.

Performance levels needed, against what we measured:

| Feature | Needed level (PROPOSED target) | Measured so far |
|---|---|---|
| Sensor trigger to shelter `unusable` on the console | Under 10 s | 5.2 s, REPLAY ([#19 run sheet post](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240746934)) |
| Dead node noticed | Under 15 min | 650 s, SIMULATED mesh ([#16 post](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240294468)) |
| Radio airtime per message | Less than a flooding mesh | 986 ms against 1,691 ms, about 42% less, SIMULATED |
| Delivery under jamming (+15 dB) | OPEN | 79%, against 84% for a flooding mesh, SIMULATED. Flooding does better here. |
| Drone frame road classifier | Precision a human can trust | FEMA's LADI-v2 scored 33% (150 of 449) on RescueNet, and was right 11 of 68 times when it said BLOCKED. Demo verdicts use the masks instead ([ROUTE-1 results](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240204111)) |
| Sentinel-1 open-water score against EMSR758 | Good enough to rank roads | AUC 0.69, precision about 4% at 0.5. It ranks where drones look; EMS stays the authority ([S1 decision](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240712056)) |
| Node battery life | OPEN | Not measured on our board |
| False alarm rate | OPEN | Not measured |
| Value perception per feature | OPEN | No customer has rated any feature |

### 4.4 Positioning

We ran the product-positioning skill's three stages. The skill starts from customer language, and we have none, so the diagnosis below uses our own copy and the competitors' copy only.

Stage 1, the blending point. The README draft (PR #32) leads with "where people can still fit", and the team plan describes the product as "built around shelters people can trust". Shelter-capacity tools sound close to that. Our research describes Esri, Juvare and Pragmatic Works as live shelter occupancy dashboards that "redirect guests" ([RESEARCH-2](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239246305)), and Pragmatic Works as offering real-time capacity with overflow placement ([DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)). We have not read their own marketing pages, so their exact wording is OPEN. A reader who sees "where people can still fit" may file Polaris next to those dashboards and ask why the county should not buy Esri. The question we have to answer: what does an ISU officer know with Polaris that a dashboard with typed-in occupancy cannot tell them?

Stage 2, what we downplay. Polaris says how old and how sure every number is, and it changes the plan when information goes stale. A node that goes silent widens the margin. A shelter with stale data counts as full for new arrivals. Jammed GNSS caps drone verdicts at UNSURE. Our guess at why it stays in the background: it can sound like admitting that our data may be wrong. A competitor could not honestly say the same: the ones we checked show a status, while Polaris shows a status, its age and its confidence, and acts on them. The risk of leading with it: a buyer who wants a simple green or red may read "uncertainty" as "unreliable".

Stage 3, the move. Open the demo and the 2-page summary with the moment a node goes silent or a sensor trips, and show the margin widening and people being reassigned. Stop opening with the list of four space inputs. Never call a shelter "safe inside" (the README draft in PR #32 has already been fixed). Success looks like a juror or officer repeating, unprompted, "it tells you how long, how sure, and where there is room".

Positioning statement (go-to-market step 4):

> For county civil-protection officers who must send people to shelters during a drone or debris alert, Polaris is an offline officer console that shows how long each shelter stays usable, where people still fit, and how old each piece of information is. Unlike static shelter lists and dashboards where staff type occupancy, Polaris measures conditions inside each shelter, never assigns a shelter past its capacity, and widens its margins when data goes silent.

### 4.5 Prototyping (p. 21)

Task 1, storyboard. Fifteen frames, which is the demo script. Labels show what is real.

| # | Frame | Label |
|---|---|---|
| 1 | Drone debris is reported near Galați. A cordon appears on the chart. | SCENARIO |
| 2 | The officer opens Polaris on a laptop with Wi-Fi off. | REAL (offline basemap from OSM) |
| 3 | Each shelter shows a gauge with its time margin, capacity and data age. | SCENARIO capacities |
| 4 | Population blocks are assigned to shelters, with walking minutes. | SCENARIO population, REAL DATA walk graph |
| 5 | Gas reaches the sensor in shelter S1 (hand-sanitiser vapour near the sensor). | LIVE HW if the kit is powered, else REPLAY |
| 6 | The gateway authenticates the frame; a replayed or tampered frame is rejected. | LIVE HW or REPLAY |
| 7 | The engine marks S1 unusable. In replay this took 5.2 s. | REPLAY |
| 8 | An evacuation request appears with its proof row. The officer clicks Approve or Hold. | Real software |
| 9 | New arrivals are reassigned to S2 and S3 within capacity. | SCENARIO capacities |
| 10 | A road segment is BLOCKED (EMS or drone); UNSURE segments are ranked by Sentinel-1. | REAL DATA (S1, EMS), SCENARIO segments, SIMULATED frame mapping |
| 11 | A node goes silent. Its shelter's margin widens and the maintenance list names it. | SIMULATED or REPLAY |
| 12 | GNSS interference is reported; drone frames without OSNMA authentication are capped at UNSURE. | SIMULATED |
| 13 | The CAMF ellipse audit: a 2.22 km² ellipse for a 1.25 km² cordon (+78%), 0 blocks missed. | SCENARIO sample |
| 14 | The decision log shows each approval and which layer answered. | Real software |
| 15 | The officer marks a reading as a sensor fault; the node's assessment model retrains on it. | Real software, round trip verified ([VERIFIED post](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240673220)) |

Task 2, the prototype. We skipped paper and built software, because the hackathon judges a working prototype. Status at the time of writing:

- The ESP32-S3 node was flashed and its frames were authenticated end to end over USB. The sensors were unpowered at the last report because of a kit power-supply fault ([#16 post](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240294468)).
- LoRa is simulated. BLE and USB stand in for the radio.
- The OSNMA flag on drone frames is SIMULATED.
- Shelter capacities and population blocks are SCENARIO.
- The CAMF receiver's ellipse frame is UNVERIFIED in the spec.

Task 3, customer validation preparation. Test card:

| Field | Content |
|---|---|
| Hypothesis | ISU duty officers rank "which shelters are open and not full right now" among their top three information needs during a drone-debris alert. |
| Test | A 30-minute interview with three to five officers, then a walk through the console on replay |
| Metric | How many rank it in their top three |
| Criterion | At least 3 of 5 |

Interview questions (SurveyMonkey or in person):

1. During the last drone or debris alert, what did you need to know in the opening 15 minutes?
2. How do you find out today whether a shelter is open, and who has the key?
3. How do you know how many people a shelter can still take?
4. What happens when the information you have is old or contradicts itself?
5. Who approves an evacuation, and how is it recorded?
6. Looking at this console: what would you trust, and what would you ignore?
7. Who would pay for shelter monitoring, and from which budget?
8. What would one shelter's monitoring be worth per year to you, in lei?

### 4.6 MVP checklist (p. 22)

"Critical" delivers short-term customer value, "secondary" is nice to have, and "must-have" is needed for technical feasibility. The MVP column is the minimum set for a paid pilot.

| # | Feature | Critical | Secondary | Must-have | MVP | Built? |
|---|---|---|---|---|---|---|
| 1 | Shelter status from node events | Yes | | | Yes | Yes. Replay verified; live sensors pending the power fix |
| 2 | Capacity-limited assignment, re-solved on events | Yes | | | Yes | Yes. Capacities are SCENARIO |
| 3 | Time margins with confidence that widen on stale data | Yes | | | Yes | Yes. Margin values are SCENARIO |
| 4 | Maintenance list (silent nodes, battery, stale feeds) | Yes | | | Yes | Yes |
| 5 | Human approval and decision log | | | Yes | Yes | Yes |
| 6 | Encrypted, authenticated frames with replay rejection | | | Yes | Yes | Yes, on the real ESP32-S3 |
| 7 | Offline operation on one laptop | | | Yes | Yes | Yes |
| 8 | Route verdicts (EMS, drone, Sentinel-1, nodes) | | Yes | | No | Yes, demo verdicts from masks |
| 9 | Galileo CAMF alert-ellipse audit | | Yes | | No | Yes |
| 10 | LoRa radio between basement and gateway | | | Yes, in the field | No for a pilot; a cable up the stairwell works | No, SIMULATED |

A daily readiness report for City Hall is not on this list and should be, given 3.3. OPEN: whether it belongs in the MVP.

### 4.7 Growth: product and platform planning

Roadmap, PROPOSED, not agreed by the team:

| Stage | What it adds | Depends on |
|---|---|---|
| v1, pilot | Features 1–7 in 5–10 functional or partly functional Galați shelters, cable or BLE to a gateway, readiness report | Real capacities; a buyer |
| v2 | LoRa radio on the 869.4–869.65 MHz sub-band; deep sleep; measured battery life; installed gas alarms read directly | Power measurements; the CEPT band rule, which our research found conflicting ([DN-RES-7](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239551942)) |
| v3, county platform | Several cities per county, Route Verdict on real drone flights, CAMF audit for the authority | ISU procurement |
| Later | Poland, the Baltics and Finland; debris reports to ISU only, with no public map | Partners abroad |
| Separate line, undecided | MENTOR-4's civilian site-risk assessment for builders and insurers | Its own validation |

### 4.8 Homework list (p. 23)

1. Fix the kit's power supply and run the live sensor trigger twice on the presentation laptop.
2. Build a one-page readiness report per shelter for City Hall.
3. Measure node current per mode with a USB power meter.
4. Replace SCENARIO capacities with real ones for ten shelters.
5. Run the test card in 4.5.
6. Find out which certification a CO or gas sensor in a public shelter needs in Romania.

## Step 5: Business

Playbook pp. 24–27. Lead questions: how we make money, how we get traction, and how we grow the business.

### 5.1 Task 1: Outsmart model (p. 25)

| Block | Polaris |
|---|---|
| Business vision: principles and patterns | Hardware plus subscription, sold to public bodies. Readiness every day, decision support on alert day. |
| Business vision: architecture | Nodes in shelters, a gateway, one offline laptop per county running the engine and console. No cloud is needed. |
| Business vision: creative solutions | Silence counts as evidence. Free EU space data (Copernicus, Galileo) does the context work. |
| White spaces | Live, measured shelter status with capacity limits. Nobody in our searches offers it in Romania. |
| Partners and network | ISU Galați and Galați City Hall (pilot hosts, OPEN); a local assembler and installer (OPEN); makers of installed gas alarms (OPEN); Copernicus and EUSPA as data sources; Vakyn for the optional second-opinion model; CASSINI mentors |
| Capabilities | EO processing, embedded hardware and cryptography, UI and integration. Missing: public-sector sales, procurement, certification. |
| Resources | Public shelter lists ([InfoCons](https://infocons.ro/harta-adaposturilor-pentru-situatii-de-urgenta-din-romania/?county=galati)), Copernicus and OSM data, one sensor kit, the prototype. Money: none raised. |
| Unfair advantages | Weak today. A working integration on Galați data, local presence and the civil-only design rules. None of these is hard to copy. |
| Unique value proposition | How long each shelter lasts, where people still fit, and how sure we are, offline, with the officer deciding |
| Consumption chain | Install nodes, register shelters on the map, train staff on the tally, run drills, swap batteries from the maintenance list. Hard to copy only once installed. |
| Cost base | Node parts about €80–120 (unverified retail). Installation, enclosure, certification, maintenance visits and team salaries are OPEN. No hosting cost, because it runs offline. |
| Price model | Per shelter: about €250 per node, installed, plus about €120 a year. Per county: about €20,000–40,000 a year. All ESTIMATE (2.4). What customers pay today for inspections is OPEN. |
| Customer interactions | A long contract with installation, training, drills and maintenance. Officers give feedback through the escalation panel. |
| User segments | Users: duty officers, shelter staff, maintainers. Payers: City Hall, ISU. Beneficiaries: residents, who get nothing from Polaris directly. |

### 5.2 Revenue model

Three streams, from 2.4. All ESTIMATE:

1. Hardware: about €250 per shelter, one-off.
2. Software subscription: about €120 per shelter per year.
3. County platform licence: about €20,000–40,000 per year.

A three-year scenario. It is not a forecast: no buyer has agreed to anything, and costs are OPEN, so no profit figure is given.

| Year | Assumption | Revenue (ESTIMATE) |
|---|---|---|
| 2027 | Pilot in 10 Galați shelters, platform at €20,000 | 10 × €250 + 10 × €120 + €20,000 = €23,700 |
| 2028 | Galați county: 175 working or partly working shelters (165 new), platform €20,000–40,000 | 165 × €250 + 175 × €120 + €20,000–40,000 = €82,250–102,250 |
| 2029 | Galați renews; two more counties of the same size start | Galați €41,000–61,000, plus 2 × €84,750–104,750 = €210,500–270,500 |

Funding routes to check (MARKET-1, with links in Sources): UCPM prevention and preparedness calls, ERDF regional grants (Dryad Networks' 2024 round for its wildfire system included a €3.8 m ERDF grant), city hall budgets under the 2026 law, and SAFE only if a software or equipment line is confirmed. CASSINI hackathon prizes are €5,000, €3,000 and €1,000 plus mentoring, according to the [application guide](https://www.cassini.eu/hackathons/sites/default/files/2025-12/Application%20Guide%20April%20and%20November%202026_update%202025-12-02.pdf), as summarised in our research and not re-checked. NATO DIANA would pull the product toward defence and is not researched (OPEN).

### 5.3 Task 2: quick tests of the revenue model with customers

Not done. No customer has seen a price. The test is question 8 in 4.5, asked before we show our numbers. If the answers come in under €120 per shelter per year, we drop the per-shelter fee and sell a county licence only. We set this rule in advance; there are no answers yet.

### 5.4 Seven questions to test the business model (p. 26)

Scale 1 to 10. Draft scores for the team to confirm.

| Question | Score | Why |
|---|---|---|
| 1. Switching costs | 5 | Installed nodes and a filled shelter register hold a customer. Open file formats (GeoJSON, JSON lines) make leaving easier. |
| 2. Recurring revenues | 6 | Subscription and licence recur. Hardware is about half of year-one revenue. |
| 3. Earning vs spending | 3 | We buy and install hardware before a public body pays. Payment terms are OPEN. |
| 4. Game-changing cost structure | 5 | Commodity ESP32 parts and no cloud. Whether we are 30% cheaper than an integrator is OPEN. |
| 5. Others who do the work | 6 | Copernicus, Galileo and OSM data are free. Shelter staff keep the tally. City halls own the buildings. |
| 6. Scalability | 4 | Software scales; each shelter needs a visit, and each county needs its own procurement. |
| 7. Protection from competition | 3 | No patents. Integration know-how and design rules can be copied. Large vendors could add sensors. |

The weak points are cash flow (3) and protection (3). The plan to address them: pilots paid in advance or grant-funded, and speed in one region rather than breadth.

### 5.5 Traction: go-to-market

We used the go-to-market skill's nine deliverables. The problem statement is in 3.1 and the competitive landscape in 4.3.

Ideal customer profile:

| Field | Answer |
|---|---|
| Role or title | Head of civil protection at a city hall, and the planning officer at the county ISU (exact titles OPEN) |
| Organisation size | A county seat with about 200 shelters (Galați: 206) |
| Industry | Public sector, civil protection |
| Budget authority | City Hall, local budget, under the 2026 repair law. ISU through the Ministry of Internal Affairs. |
| Current solution | Inspection visits, static lists, phone calls |
| Trigger event | A drone incident in the county, an audit finding, or the new repair money |

Segment tiers: primary is Galați City Hall with ISU Galați; secondary is Tulcea, Brăila and Constanța counties, then owners' associations; tertiary is Poland, the Baltics and Finland, and critical-infrastructure operators.

The skill's quality check asks whether we can name ten real buyers and have spoken to five. We can name a few bodies. We have spoken to none. OPEN.

Messaging framework:

| Audience | Pain | Message | Proof point |
|---|---|---|---|
| Technical buyer (ISU operations) | Status is unknown or old | Every shelter shows its status, its age and its margin | Demo chain: trigger to `unusable` in 5.2 s, REPLAY |
| Economic buyer (mayor, City Hall) | Repair money must show results | Each repaired shelter proves every day that it works | Not yet: the readiness report is not built |
| End user (duty officer) | Too many calls, no capacity data | One screen; nobody is sent past capacity; you approve | Approval screen and decision log, built |

Buyer journey:

| Stage | Buyer's question | Our answer | Action | Success metric |
|---|---|---|---|---|
| Awareness | Do we have this problem? | The Court of Accounts audit and your own shelter list | Short brief with Galați figures | Meetings booked |
| Consideration | What are our options? | Lists, typed dashboards, or measured status | Demo on replay data | Officers who rank the need top three |
| Decision | Why this one? | Capacity limits, honest data age, offline, civil only | Paid pilot in 5–10 functional or partly functional shelters | A signed pilot |
| Onboarding | How do we get value fast? | Nodes in working shelters, register filled on the map | Install and one drill | Days until daily reports start |
| Expansion | What else? | More shelters, more cities, drills, alert audit | Quarterly review | Shelters under contract |

Channels, two to start, both low cost: direct outreach through the CASSINI network and mentors to ISU Galați and City Hall; and public test events where we publish the protocol, logs and failures. A third channel, partnering with integrators who win shelter repair tenders, follows if tenders turn out to bundle sensors (2.4, contrarian points).

Sales model: sales-assisted public procurement. Pilot before a tender. The sales cycle length is OPEN.

Goals dashboard. The baseline is zero for every metric. Targets and owners are PROPOSED; nobody has agreed them yet.

| Metric | Baseline | Target by 31 Dec 2026 | Target by 31 Mar 2027 | Owner |
|---|---|---|---|---|
| Structured buyer conversations | 0 | 2 | 5 | DoubleNico |
| Shelters with real capacity data | 0 | 10 | 30 | Arlechino00 |
| Pilot agreement (letter of intent or contract) | 0 | 0 | 1 | OPEN |
| Node battery life measured | none | one board | three boards | gabi200 |

Review cadence: weekly team check, monthly review of this plan. Pivot triggers: buyers say they would only buy inside a construction tender; nobody ranks the need in their top three; or a large vendor ships live shelter sensing in Romania.

### 5.6 Marketing strategy, campaign and roadmap

The campaign uses the demo and the published test logs. We plan no advertising. Steps and dates are PROPOSED:

1. Dec 2026: send the 2-page summary and a replay video to ISU Galați and Galați City Hall, through the hackathon organisers or mentors.
2. Jan 2027: interviews and one tabletop exercise.
3. Feb–Mar 2027: publish the test protocol and results from three powered nodes.
4. Spring 2027: a pilot proposal, with a grant application if the buyer has no budget line.

### 5.7 Homework list (p. 27)

1. Find what one inspection round of Galați's shelters costs City Hall.
2. Price installation and an enclosure for one node.
3. Check UCPM and ERDF call dates for 2027.
4. Learn how a Romanian city hall can buy a pilot below the tender threshold.
5. Ask whether SAFE money can pay for sensors and software.
6. Decide who on the team owns sales.

## Step 6: Pitch

Playbook pp. 28–36. Lead questions: how to make the story stick, what the storyline is, and how we become unique.

### 6.1 The 5 P's (p. 30)

| P | Polaris |
|---|---|
| Problem | Half of Romania's 5,072 civil-protection shelters were non-operational in 2025. Galați county has 206 shelters and 7 fully functional. During a drone alert, the officer cannot see which shelters are open, full or reporting gas or CO. Sources in 2.2. |
| Promise | Polaris shows how long each shelter stays usable, where people still fit and how sure it is. The officer approves every evacuation. |
| Proof | A working chain on Galați data: trigger to `unusable` in 5.2 s (REPLAY), capacity-limited reassignment, an approval log, and a Sentinel-1 open-water score checked against Copernicus EMS (AUC 0.69). Labels show what is live and what is not. Sources in 4.3. |
| Profit | Per-shelter hardware and subscription plus a county licence (ESTIMATE, 2.4 and 5.2). A 10-shelter pilot is about €23,700. A full Galați county roll-out is about €96,000–116,000 in its year one for all 206 shelters, or €85,000–105,000 for the 175 that work at least partly. |
| Passion | Three people built the whole chain, from sensor frame to officer decision, in one weekend. Whether the team continues is OPEN; say it only if it is true. |

Pitch length is OPEN, so Kawasaki's 10/20/30 rule needs adapting: ten slides at most, 30-point type, and the time the organisers give us.

### 6.2 Ten-slide pitch (p. 31)

| # | Slide | Content |
|---|---|---|
| 1 | Title | Polaris, team logo, team names and roles. Contact details OPEN. |
| 2 | Problem | Court of Accounts 50.14%; Galați 7 of 206 functional; the Galați strike of 29 May 2026 (sources in 2.2) |
| 3 | Value proposition | How long, where there is room, how sure; the officer decides |
| 4 | Underlying magic | Diagram: node, then gateway, then engine, then console. Copernicus EMS and Sentinel-1 for roads; Galileo OSNMA and the CAMF ellipse; silence counts as evidence. |
| 5 | Business model | Per-shelter hardware and subscription, county licence (ESTIMATE) |
| 6 | Go-to-market | Galați City Hall with ISU Galați, then eastern counties, then Poland, the Baltics and Finland |
| 7 | Competition | The benchmark table from 4.3, cut to five columns |
| 8 | Team | Three people, their roles, our gaps (sales) |
| 9 | Financials and metrics | The three-year scenario from 5.2, labelled ESTIMATE; measured demo numbers |
| 10 | Status and timeline | What runs live, what is replayed or simulated; next steps to a pilot |

### 6.3 Structure of the story (p. 32)

| Part | Content |
|---|---|
| Hook | Kyiv, 1 Jun 2023: three people died outside a locked shelter (source in 3.1). |
| Buy-in | Galați has 206 shelters and 7 fully functional, and drones have already hit the city (sources in 2.2). |
| Spine, the big promise | The officer sees how long each shelter lasts, where people still fit, and how sure that is. |
| Main bones | Measured status inside the shelter; capacity limits; road evidence from space and drones; honest handling of silence and jamming; the alert-area check |
| Summary | Polaris turns shelter lists into shelter status, and the officer stays in charge. |
| Call to action | Help us run one exercise with ISU Galați. |

### 6.4 CAST method (p. 33)

| Part | Answer |
|---|---|
| Content: why | Shelters exist on paper but often not in practice, and drones now reach Romanian towns. |
| Content: what | An offline officer console fed by shelter nodes and EU space data |
| Content: who | The ISU duty officer, with City Hall as payer |
| Content: what if | If it works, a county can prove daily that its shelters are usable and use that on alert day. |
| Telling | DoubleNico drafts. The team checks every number against this plan. Validation by an ISU officer is OPEN. |
| Audience | The CASSINI jury. It scores relevance of prototype and business idea (the tiebreaker), innovativeness and value for users, and team quality (2024 rules, [TRACK-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237940240)). NATO DIANA is on the jury according to [BRAND-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240938692), so the civil-only line must be explicit. Their decision styles are OPEN. |
| Story | Hook, buy-in, spine, bones, call to action (6.3). The duty officer is the main character. The urgency comes from 18 drone incursions into Romanian airspace in 2026 up to 26 Jul (MApN via Agerpres, as checked in [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)). Presentation plan: live trigger if the kit is powered, else the labelled replay. |

### 6.5 Delivery (pp. 34–35)

Mehrabian's tool and the body-language checklist apply to the person on stage, not to this written plan. We will do two dry runs on the presentation laptop and log them in `nodes/demo/REHEARSALS.md`, as the run sheet asks.

### 6.6 Homework list (p. 36)

1. Ask the organisers for the pitch length.
2. Cut the 10 slides to fit it.
3. Run two dry runs with a timer, then ask a mentor for feedback.
4. Fix the README line that calls shelters "safe inside" (PR #32).
5. Decide what goes on the title slide (names, contact).
6. Prepare short answers for "why not Esri" and "is this military".

## One-page summary

For the 2-page CASSINI submission. The submission also needs the team and roles, the space data used, and the APIs and hardware, according to our notes on the organiser guide ([TRACK-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237940240)).

Problem. Romania's Court of Accounts found 2,543 of 5,072 civil-protection shelters non-operational (50.14%, 3 Apr 2025, via [Digi24](https://www.digi24.ro/stiri/actualitate/audit-asupra-adaposturilor-civile-din-romania-insalubre-putine-in-jur-de-600-000-de-persoane-pot-fi-adapostite-in-caz-de-razboi-3183747)). Galați county has 206 shelters, 7 fully functional ([Puterea](https://www.puterea.ro/?p=548183), 21 Jan 2026). Drone incidents hit Galați on 25 Apr ([Agerpres](https://agerpres.ro/english/2026/04/25/igsu-drone-crash---possible-explosive-payload-residents-evacuated-within-200-metre-radius--1550027)) and 29 May 2026 ([Reuters/AFP via Express Tribune](https://tribune.com.pk/story/2610370)). During an alert, the county duty officer cannot see which shelters are open, which are full and whether a sensor inside has flagged gas or CO. Shelter lists have addresses only ([InfoCons](https://infocons.ro/harta-adaposturilor-pentru-situatii-de-urgenta-din-romania/?county=galati)).

Customer. The user is the ISU county duty officer in Galați. The likely payer is Galați City Hall, which holds the shelter keys ([DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329)) and may now fund repairs under a 2026 law ([Digi24](https://www.digi24.ro/stiri/actualitate/social/adaposturile-civile-din-blocuri-pot-fi-reparate-din-fonduri-publice-locale-presedintele-a-promulgat-legea-3846867)), together with ISU Galați. No buyer has been interviewed yet.

Value proposition. Polaris shows the officer how long each shelter stays usable (a time margin with its confidence), where people still fit (capacity-limited assignment, re-solved on every event), which shelters have a problem inside (sensor nodes), and which roads are confirmed clear. It works offline and widens its margins when data goes silent or GNSS is jammed. The officer approves every evacuation, and every decision is logged.

Business model. Hardware at about €250 per shelter, a subscription at about €120 per shelter per year, and a county licence at about €20,000–40,000 a year. A 10-shelter pilot is about €23,700. A full Galați county roll-out is about €96,000–116,000 in its year one (206 shelters). All ESTIMATE, from comparables: [Airthings](https://www.airthings.com/business) at $6 per device per month, [Juvare WebEOC](https://aws.amazon.com/marketplace/pp/prodview-4y37htqycsvoq) at $29,295 a year for 51–75 users, and a £200 sensor on [G-Cloud 15](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/724863/716525533152874-pricing-document-2026-01-29-1032.pdf). Pricing logic in [MARKET-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373).

Go-to-market. A pilot in 5–10 functional or partly functional Galați shelters, then the county, then other eastern counties, then Poland, the Baltics and Finland. Channels: direct contact through the CASSINI network, and published test results. Funding routes to check: city hall budgets, UCPM, ERDF.

Competition. [VACAN](https://www.cas.go.jp/jp/seisaku/kokudo_kyoujinka/r4_minkan/pdf/029.pdf) (Japan) shows shelter crowding, Esri dashboards rely on typed occupancy, Airthings measures office air, and Genasys and Everbridge handle zones and alerts. A Taipei 2025 paper and Furmanova et al. 2026 cover parts of the method. In what we checked ([DN-RES-5](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329), [DN-RES-6](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353)), nobody combines live in-shelter sensing, capacity limits, stale-data handling and an alert-area check.

Space data and technology. Copernicus EMS EMSR758 (the 2024 Pechea flood near Galați, REPLAY) and calibrated Sentinel-1 GRD from the Copernicus Data Space Ecosystem, scored for open water (AUC 0.69 against EMS, [ROUTE-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240712056)) to rank which roads a drone checks. Galileo: the EWSS/CAMF alert ellipse audit, and OSNMA authentication of drone-frame positions (SIMULATED in the demo). OSM for the walk graph and the offline basemap. Hardware: an ESP32-S3 node with CO, gas, particle and presence sensors, ChaCha20-Poly1305 frames, a USB/BLE gateway, and a simulated LoRa mesh. Software: Python (NetworkX min-cost flow, an OSMnx walk graph with GLO-30 slopes), MapLibre GL over a local OSM GeoJSON basemap with no external requests (`CASSINI_OFFLINE=1`), and optionally the Vakyn API for a second opinion on events.

Status. Real: offline console, engine, approval log, encrypted frames on the real board, Sentinel-1 scoring. In replay, a sensor trigger turns the shelter `unusable` on the console in 5.2 s ([run sheet](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240746934)). Replayed or simulated: the sensor trigger (until the kit's power is fixed), LoRa, OSNMA, shelter capacities and population. In progress on 28 Nov ([GAP-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7242039834), [HUMANITARIAN-1](https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7242078552)): satellite screening and VIKOR ranking of temporary-shelter and medical-point sites (SITE-1), drone recon of a candidate site with a drone-placed sensor (SITE-2, SIMULATED), and supply corridors (CORRIDOR-1). They are claimed in the pitch only if they are merged by the Sun 09:00 cut-off; otherwise they are the next step.

Ask and next steps. An introduction to ISU Galați and Galați City Hall for five interviews and one tabletop exercise in early 2027, and CASSINI mentoring on public procurement. The funding amount is OPEN.

## Open questions

1. Who signs a pilot at Galați City Hall or ISU Galați, and from which budget line?
2. What would a buyer pay per shelter per year? (Not asked yet.)
3. What does an inspection round of Galați's shelters cost today?
4. What are the real capacities and conditions of Galați's shelters?
5. How many county inspectorates are there? (42 is UNVERIFIED.)
6. Can SAFE, UCPM or ERDF money pay for sensors and software?
7. Does Romania use Galileo EWSS today, and which ellipse frame does the CAMF receiver assume?
8. Which certification does a CO or gas sensor in a public shelter need in Romania?
9. How long does a node last on one battery? (Not measured.)
10. What is the false-alarm rate of our cheap sensors in a real basement?
11. Is there any Romanian case of CO or CO₂ build-up in a shelter?
12. What does keyword and patent search show? (Not run.)
13. Did EscapeWar.net, HIRIS Guider or OrbitResQ build something close to Polaris?
14. Does Genasys EVAC track shelter capacity? (Our check hit broken pages.)
15. Who on the team owns sales, and will the team continue after the hackathon?
16. How long is the pitch?
17. Mentor names and team names and titles for the slides.
18. Primary links for the Kyiv 2023 case and the MApN 26 Jul 2026 figures (we only have them through DN-RES-5 and DN-RES-6).
19. Installation, certification and maintenance costs, so the scenario in 5.2 can show a margin.
20. How should residents learn their assigned shelter without a public map? (Authority channels only, design OPEN.)

## Sources

The team's research gathered these on 27–28 Nov 2026. This plan did not re-open them. The board posts at the end show who checked what.

Romania and the problem:

- Court of Accounts audit, 3 Apr 2025, via Digi24: https://www.digi24.ro/stiri/actualitate/audit-asupra-adaposturilor-civile-din-romania-insalubre-putine-in-jur-de-600-000-de-persoane-pot-fi-adapostite-in-caz-de-razboi-3183747
- Puterea, Galați shelters, 21 Jan 2026: https://www.puterea.ro/?p=548183 (figures checked in DN-RES-6; the link is taken from RESEARCH-2)
- 2026 amendment to Law 481/2004 on shelter repairs, Digi24: https://www.digi24.ro/stiri/actualitate/social/adaposturile-civile-din-blocuri-pot-fi-reparate-din-fonduri-publice-locale-presedintele-a-promulgat-legea-3846867
- Shelter list for Galați (IGSU data via InfoCons, 2022): https://infocons.ro/harta-adaposturilor-pentru-situatii-de-urgenta-din-romania/?county=galati
- Galați drone crash, 25 Apr 2026, Agerpres: https://agerpres.ro/english/2026/04/25/igsu-drone-crash---possible-explosive-payload-residents-evacuated-within-200-metre-radius--1550027
- Galați block strike, 29 May 2026, Reuters/AFP via Express Tribune: https://tribune.com.pk/story/2610370
- MApN incursion figures, Agerpres, 26 Jul 2026: link truncated in our notes; see DN-RES-6
- Kyiv locked shelter, 1 Jun 2023 (Pravda, Meduza, Kyiv Independent): links not captured; see DN-RES-5
- UK CAA SN-2025/006, GNSS interference in the eastern Bucharest FIR: https://www.caa.co.uk/publication/download/25010
- AML in Romania (EENA): https://eena.org/news/advanced-mobile-location-deployed-in-romania/

Space data:

- Copernicus EMS EMSR758: https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations/?code=EMSR758
- Galileo EWSS CAMF specification: https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf

Market and budgets (from MARKET-1):

- Romania SAFE procurement list: https://www.romania-insider.com/romania-procurement-list-safe-jan-2026 and https://defence-industry.eu/romania-details-e16-6-billion-safe-investment-plan-with-major-defence-procurements-and-strategic-infrastructure-projects/
- Poland Security and Defence Fund: https://www.gov.pl/web/funds-regional-policy/the-steering-committee-of-the-security-and-defence-fund-has-adopted-investment-priorities
- Poland, PLN 5 bn for local governments: https://wbj.pl/pln-5-bln-planned-for-local-governments-for-shelters/post/150381
- Poland 2027–31 draft: https://www.pravda.com.ua/eng/news/2026/10/06/8056709/
- Finland shelters, 2023: https://valtioneuvosto.fi/en/-/1410869/finland-has-civil-defence-shelters-for-about-4.8-million-people
- Lithuania shelters, Mar 2026: https://vrm.lrv.lt/en/news/lithuania-seeks-to-learn-from-finland-focus-on-shelter-network-and-crisis-readiness-yrW2
- EU UCPM 2028–34: https://www.europarl.europa.eu/thinktank/en/document/EPRS_BRI(2026)782614 and https://www.brusselstimes.com/2404286/eu-parliament-demands-e12-42b-boost-for-disaster-response-and-health-crises

Competitors and prices:

- Everbridge acquisition: https://www.cooley.com/news/coverage/2024/2024-02-05-everbridge-enters-into-definitive-agreement-to-be-acquired-by-thoma-bravo-for-1-5-billion and https://www.thomabravo.com/press-releases/everbridge-enters-into-amended-merger-agreement-with-thoma-bravo
- Genasys FY25 results: https://www.genasys.com/resources/genasys-inc-reports-fiscal-year-2025-financial-results
- Juvare WebEOC prices: https://content.govdelivery.com/attachments/FLNORTHPORT/2025/11/21/file_attachments/3469942/SS26-44%20Notice%20of%20Intent-%20JUVARE%20ADA%20COMPLETE%20PACKET.PDF and https://aws.amazon.com/marketplace/pp/prodview-4y37htqycsvoq
- Airthings for Business: https://www.airthings.com/business
- Kaiterra pricing note: https://learn.kaiterra.com/en/resources/how-much-does-iaq-monitoring-cost
- Aireavu, G-Cloud 15 pricing: https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/724863/716525533152874-pricing-document-2026-01-29-1032.pdf
- VACAN, Cabinet Office case study (2021 data): https://www.cas.go.jp/jp/seisaku/kokudo_kyoujinka/r4_minkan/pdf/029.pdf and https://www.itmedia.co.jp/business/spv/2109/03/news125.html
- Dryad Networks funding: https://www.rcrwireless.com/20241023/internet-of-things-4/dryad-networks-raises-e8-9m-for-drone-system-to-combat-wildfires
- Esri emergency shelter management: https://www.esri.com/arcgis-blog/products/arcgis-solutions/emergency-management/emergency-shelter-management
- Pragmatic Works shelter capacity manager: https://pragmaticworks.com/industry/emergency-shelter-capacity-manager
- Furmanova et al. 2026: https://ceur-ws.org/Vol-4225/paper6.pdf
- Taipei 2025 shelter assignment paper: https://doi.org/10.3390/proceedings2024110032
- ECHO-SWARM (Castopini): https://taikai.network/cassinihackathons/hackathons/space-for-water/projects/cmo1clr2r03bbx99odd9y4ca2/idea

Hackathon:

- CASSINI application guide (prizes): https://www.cassini.eu/hackathons/sites/default/files/2025-12/Application%20Guide%20April%20and%20November%202026_update%202025-12-02.pdf
- TAIKAI rules page: https://taikai.network/en/cassinihackathons/hackathons/space-for-peace-resilience/rules
- Jammertest publications: https://www.jammertest.no/publications-findings/

Team research and build evidence (GitHub board, issue #1):

- MARKET-1: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239817373
- RESEARCH-2: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239246305
- DN-RES-5: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239234329
- DN-RES-6: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239344353
- DN-RES-7: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239551942
- FIELD-1: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7239507037
- TRACK-1 (jury criteria, submission needs): https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7237940240
- ROUTE-1 results: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240204111
- ROUTE-1 Sentinel-1 calibration: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240712056
- NODES-1 mesh simulator and bring-up: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240294468
- NODES-1 demo run sheet: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240746934
- UI-1 console and CAMF audit: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240355870
- UI-1 and NODES-1 round trip: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240673220
- BRAND-1: https://github.com/Arlechino00/Cassini-var2/issues/1#issuecomment-7240938692
- Team plan (PR #3 version): branch `plan-medpoint-v2`, `docs/TEAM_PLAN.md`
- Product brief: `PRODUCT.md`

Method: CASSINI Business Design Playbook (Verhaert, Novaspace), and the praxis skills `market-research`, `product-positioning`, `go-to-market`, `investor-materials` and `unslop`.
