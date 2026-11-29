# Research: "Medical teams are sent blind"

Prepared Sun 29 Nov 2026 (system clock 13:05 EET at start) for the Polaris business plan, section 2 "The problem".

Scope: harm to medical, rescue and humanitarian teams, and guidance on route and situation information. Civil and humanitarian framing only.

Method:
- Each source was downloaded with `curl` and converted to plain text.
- Every quoted sentence below was machine-checked against the downloaded text. The check ignores whitespace, hyphens and dashes, quote style and letter case, and nothing else.
- Figures that appear only in notes (not inside a quote) were read in the source but not machine-checked. One such figure is WHO's 21% share of 5 Dec 2025.
- Read date for all sources: 29 Nov 2026.
- "Published" is the date printed on the page. Where a PDF shows no printed date, the date given is the PDF file metadata, and it is labelled as such.

---

## Verified findings

### F1. About 20% of verified attacks on health care in Ukraine hit ambulances and other health vehicles, and nearly 1 in 3 of those caused casualties [M1]

> "WHO has verified more than 3000 attacks on health care over this period through its Surveillance System for Attacks on Health Care, applying global verification standards and systematically monitoring, verifying and reporting incidents." <!-- check: who_2026-05-08.txt -->

> "Approximately 20% of recorded attacks on health care have been on ambulances and other health vehicles, with nearly 1 in 3 of these incidents resulting in casualties – making medical transport one of the highest-risk areas for injury and loss of life." <!-- check: who_2026-05-08.txt -->

> "Since the beginning of this year alone, 186 attacks on health care verified by WHO have resulted in 15 deaths and left at least 81 people injured, with numbers continuing to rise." <!-- check: who_2026-05-08.txt -->

- Publisher: WHO Regional Office for Europe. Published 8 May 2026.
- URL: https://www.who.int/europe/news/item/08-05-2026-3000-attacks-on-health-care-in-ukraine-verified-by-who-since-full-scale-invasion
- "This period" means since the full-scale invasion of 24 Feb 2022. "This year" means 1 Jan to about 8 May 2026.
- Do not mix this 20% share with WHO's earlier 21% "emergency medical transport" share, which was dated 5 Dec 2025.

### F2. Attacks on health care in Ukraine rose by nearly 20% in 2025, and 233 health workers and patients have been killed since 2022 [M2]

> "its people have endured the highest number of attacks on their health care in 2025 – increasing by nearly 20% compared to 2024." <!-- check: who_2026-02-23.txt -->

> "Since the beginning of the full-scale war on 24 February 2022, WHO has documented at least 2881 attacks on health care in Ukraine, affecting health workers, facilities, ambulances, and medical warehouses." <!-- check: who_2026-02-23.txt -->

> "Over the past four years, 233 health workers and patients have been killed and 930 injured in attacks on health care." <!-- check: who_2026-02-23.txt -->

- Publisher: World Health Organization (news release). Published 23 Feb 2026.
- URL: https://www.who.int/news/item/23-02-2026-attacks-on-ukraine-s-health-care-increased-by-20-in-2025

### F3. In 2025, emergency medical services in Ukraine were attacked at least 110 times, mostly during rescue operations and "double-tap" strikes, and at least 114 ambulances were damaged or destroyed [M3]

> "EMS were affected by violence at least 110 times in 2025, compared to 81 times in 2024." <!-- check: shcc2025_ua.txt -->

> "The majority of incidents happened while emergency personnel were conducting recovery and rescue operations and in “double-tap” strikes." <!-- check: shcc2025_ua.txt -->

> "killed two first responders, injured 51 others, and damaged or destroyed at least 114 ambulances." <!-- check: shcc2025_ua.txt -->

> "Nearly a third of those injured were emergency medical personnel." <!-- check: shcc2025_ua.txt -->

- Publisher: Safeguarding Health in Conflict Coalition (SHCC), with data from Insecurity Insight. Country brief "Ukraine: Violence Against Health Care in Conflict 2025", part of "Care in the Crosshairs".
> "In total, 87 health workers were killed in 82 incidents in 2025, similar to previous years." <!-- check: shcc2025_ua.txt -->

> "At least 67 were military medics" <!-- check: shcc2025_ua.txt -->

- Published: publication date not located. The PDF metadata says 2 Jun 2026, and the upload folder is 2026/04.
- URL: https://www.insecurityinsight.org/wp-content/uploads/2026/04/2025-SHCC-Ukraine.pdf
- The third quote is the end of a sentence. Its opening names the perpetrators and weapons and is left out on purpose.
- Of the 87 health workers killed in 2025, at least 67 were military medics. For a civil framing, use the EMS figures instead.

### F4. Across conflicts worldwide, 455 health workers were killed in 2025 [M4]

> "Using data collected by Insecurity Insight, the Safeguarding Health in Conflict Coalition (SHCC) recorded 2,546 incidents in 33 countries in which damage to or the destruction of health care facilities was reported on at least 790 occasions, while 455 health workers were killed, 218 kidnapped and 263 arrested." <!-- check: shcc2025_annual.txt -->

- Publisher: SHCC / Insecurity Insight. Annual report "Care in the Crosshairs: Violence Against Health Care in Conflict 2025".
- Published: publication date not located. The PDF metadata says created 1 Jun 2026 and modified 28 Oct 2026.
- URL: https://www.insecurityinsight.org/wp-content/uploads/2026/04/2025-SHCC-Annual-Report.pdf
- Caveat: the report's Letter from the Chair says "21 countries", while the overview says "33 countries". Do not cite the country count.

### F5. UN monitors documented repeated strikes on the same place that caused casualties among first responders [M5] [M6]

> "Among the main reasons for the extensive civilian harm, HRMMU identified the use of powerful air-dropped bombs and missiles in populated areas and at least five instances of successive attacks on the same location within a short interval (sometimes referred to as “double-tap” attacks), which caused numerous casualties among first responders." <!-- check: un_273037.txt -->

- Publisher: United Nations in Ukraine (press release on the OHCHR / UN Human Rights Monitoring Mission in Ukraine (HRMMU) periodic report for 1 Mar–31 May 2024). Published 3 Jul 2024.
- URL: https://ukraine.un.org/en/node/273037

> "Between December 2024 and November 2025, the HRMMU verified casualties among 22 humanitarian and 116 emergency service workers, some from “double-tap” strikes, a tactic widely used by Russian forces." <!-- check: hrw_wr2026_ua.txt -->

- Publisher: Human Rights Watch, World Report 2026, Ukraine chapter. Published 9 Jan 2026 (page metadata; modified 3 Feb 2026).
- URL: https://www.hrw.org/world-report/2026/country-chapters/ukraine
- Caveats:
  - "Casualties" means killed plus injured. These are not deaths.
  - This is HRW citing HRMMU. The HRMMU source itself was not fetched.

### F6. A Ukrainian human-rights NGO verified 92 double-tap incidents that killed at least 20 and injured 108 emergency responders between 24 Feb 2022 and 31 Oct 2025 [M7] [M8]

> "Truth Hounds identified 200 incidents that bore the hallmarks of double-tap strikes and verified 92, mainly through open-source analysis." <!-- check: th_calc_raw.txt -->

> "Those verified cases caused at least 20 deaths and 108 injuries among emergency responders and damaged or destroyed at least 76 emergency vehicles and 3 civil defense buildings." <!-- check: th_calc_raw.txt -->

> "Official data provided by the SES are significantly higher: 111 deaths, 550 injuries, 617 damaged or destroyed vehicles, and 449 affected fire stations and other SES facilities during the same period." <!-- check: th_calc_raw.txt -->

- Publisher: Truth Hounds (Ukrainian human-rights NGO). Report "Calculated Harm: Attacks on Emergency Responders in Ukraine", covering 24 Feb 2022–31 Oct 2025.
- Published: the case web page is dated 5 May 2026. The PDF metadata says 10 Jul 2026.
- URL: https://truth-hounds.org/wp-content/uploads/2026/07/calculated-harm-attacks-on-emergency-responders-in-ukraine.pdf (case page: https://truth-hounds.org/en/cases/calculated-harm/)
- Caveats:
  - "Emergency responders" here means mainly State Emergency Service (SES / DSNS) rescuers, not medics.
  - The SES figures of 111 deaths and 550 injuries cover all attacks on SES staff in the study period, not only double-tap strikes. They are official SES data as reported by Truth Hounds, not taken from an SES page.

> "Drawing on in-depth open-source analysis, we were able to verify 13 such incidents." <!-- check: th_upd_raw.txt -->

- Publisher: Truth Hounds. "Armed Attacks Resulting in Harm to Emergency Responders in Ukraine: Updated Datasets (November 2025 – May 2026)".
- Published: no date found on the page. The PDF metadata says 14 Jul 2026.
- URL: https://truth-hounds.org/wp-content/uploads/2026/07/armed-attacks-resulting-in-harm-to-emergency-responders-in-ukraine-updated-datasets.pdf
> "38 incidents were described in the sources as double-tap strikes, meaning that emergency responders were likely targeted after arriving at the scene of an earlier armed attack and beginning their response operations." <!-- check: th_upd_raw.txt -->

- Context: this covers November 2025 to May 2026. Of the 38 incidents, 13 were verified.

### F7. MSF reports that ambulance bases were abandoned and that ambulances were targeted [M9]

> "Seven ambulance bases had to be abandoned." <!-- check: msf_pr.txt -->

> "Between April 2022 and December 2025, MSF documented more than 20 attacks on medical facilities associated with our activities." <!-- check: msf_pr.txt -->

> "These attacks are too consistent, too frequent, and too precise to be incidental; when hospitals are struck repeatedly, when ambulances are targeted with precision drones, when medical workers are killed en-route to delivering medicines in clearly marked vehicles – this is not coincidence," <!-- check: msf_pr.txt -->

- Publisher: Médecins Sans Frontières (MSF). Press release for the report "No Safe Place to Heal". Published 13 Jul 2026.
- URL: https://www.msf.org/destruction-healthcare-ukraine-deliberate-and-calculated (report page: https://www.msf.org/report-no-safe-place-heal-ukraine)
- The third quote is from Robin Meldrum, MSF country coordinator for Ukraine.

### F8. Movement is blocked or dangerous near the front line, for ambulances, patients and aid teams [M3] [M10] [M11]

> "Access to health care in Ukraine was constrained by widespread contamination caused by landmines and unexploded ordnance, which obstructed the safe movement of patients, ambulances, and medical supplies, particularly in rural and front-line areas." <!-- check: shcc2025_ua.txt -->

- Source: SHCC Ukraine brief [M3].

> "Yet the expanded use of combat drones, with ranges now capable of striking up to 15 km from the front line, has created greater access challenges in reaching the most affected people in the front-line areas." <!-- check: ocha_acc25.txt -->

- Publisher: UN OCHA, "Ukraine: Humanitarian Access Snapshot (March - April 2025)", on ReliefWeb. Published 8 May 2025.
- URL: https://reliefweb.int/report/ukraine/ukraine-humanitarian-access-snapshot-march-april-2025-enuk

> "Three humanitarians have been killed, and 10 injured in 56 incidents from January to April 2026." <!-- check: un_315516.txt -->

- Publisher: United Nations in Ukraine, statement by the Humanitarian Coordinator a.i. for Ukraine, Bernadette Castel-Hollingsworth. Published 14 May 2026.
- URL: https://ukraine.un.org/en/315516-humanitarians-must-be-protected-while-safely-delivering-aid-those-need

### F9. Red Cross ambulance-safety guidance says that choosing alternative routes needs updated, shared information, and that situational awareness is hard to keep during urgent care [M12] [M13]

> "It is difficult to ensure situational awareness at all times when dealing with a patient in need of urgent help." <!-- check: tarrs_raw.txt -->

> "This is easier said than done and implies an information management system is put in place that allows for gathering, storing, updating and sharing updated information." <!-- check: tarrs_raw.txt -->

- Publisher: Norwegian Red Cross (Health Care in Danger), "Training Manual for Ambulance and Pre-Hospital Response in Risk Situations" (TARRS). © 2025. The PDF metadata says 19 Sep 2025.
- URL: https://www.rodekors.no/globalassets/_rapporter/diverse/health-care-in-danger-hcid/2025_tarrs_training-manual.pdf
- Context: the second quote is the manual's comment on "By using alternative routes" to avoid checkpoints when responding to an emergency call.

> "With regard to security and access for ambulances in risk situations, the use of GPS can also enable the dispatch centre to monitor whether an ambulance is near an area that has not been secured, and also monitor when and for how long the ambulance is halted at a checkpoint." <!-- check: icrc4173.txt -->

- Publisher: ICRC (Health Care in Danger), "Ambulance and pre-hospital services in risk situations". © ICRC, November 2013. Prepared by the Norwegian Red Cross.
- URL: https://www.icrc.org/chi/assets/files/publications/icrc-002-4173.pdf
- Gap: no source found gives a statistic for how often teams move without current route information. These sources set out the need for that information. "Sent blind" remains the plan's own framing.

### F10. Romania: drones and drone debris have fallen on populated parts of Galați. One area was evacuated, and emergency-inspectorate teams worked on the scene [M14] [M15]

> "Initial investigations have revealed a possible explosive charge on board." <!-- check: mapn_6755.txt -->

> "In accordance with procedures in force, the area is being temporarily evacuated for the citizens’ safety." <!-- check: mapn_6755.txt -->

- Publisher: Romanian Ministry of National Defence (MApN), Information and Public Relations Directorate, press release. Published 25 Apr 2026.
- URL: https://english.mapn.ro/cpresa/6755_Press-Release
- Context: the drone debris fell in the Bariera Traian area of Galați. The same release says the General Inspectorate for Emergency Situations was told to set up population alert measures in Grindu and Isaccea, Tulcea County.

> "A drone entered the Romanian airspace, was tracked by radar systems as far as the Southern area of Galați municipality, and crashed onto the roof of a residential apartment building, the impact causing a fire." <!-- check: mapn_6785.txt -->

> "Specialized teams from the General Inspectorate for Emergency Situations and other Ministry of Internal Affairs structures, the Romanian Intelligence Service and the Romanian Police are operating at the scene." <!-- check: mapn_6785.txt -->

- Publisher: MApN, press release. Published 29 May 2026.
- URL: https://english.mapn.ro/cpresa/6785_press-release
- No harm to Romanian civil-protection or medical responders was found in official sources. Use F10 only to show that Romanian emergency teams work at sites with possible unexploded payloads. Do not use it as a claim of casualties among responders.

---

## Suggested replacement paragraph (86 words, counted with `wc -w`, including the bold lead-in and the citation markers)

**Medical teams are sent blind.** WHO has verified more than 3,000 attacks on health care in Ukraine since February 2022. About 20% hit ambulances and other health vehicles, and nearly 1 in 3 of those caused casualties [M1]. In 2025, emergency medical services were attacked at least 110 times, mostly during rescue work and "double-tap" strikes [M3]. A Ukrainian NGO verified 92 double-tap incidents that killed at least 20 rescuers and injured 108 [M7]. Red Cross guidance says choosing alternative routes needs updated, shared information [M12].

Notes:
- "Rescuers" here is shorthand for Truth Hounds' "emergency responders", who are mainly SES / DSNS staff.
- Optional extra sentence (+14 words): "Since 2022, 233 health workers and patients have been killed in these attacks [M2]."
- The plan's "(OPEN)" tag on incident statistics can be removed. The tag can stay on any claim about how often teams lack route information, because no figure for that was found.

---

## Bibliography

- **M1** WHO Regional Office for Europe. "3000 attacks on health care in Ukraine verified by WHO since full-scale invasion." News release, 8 May 2026. https://www.who.int/europe/news/item/08-05-2026-3000-attacks-on-health-care-in-ukraine-verified-by-who-since-full-scale-invasion (read 29 Nov 2026)
- **M2** World Health Organization. "Attacks on Ukraine's health care increased by 20% in 2025." News release, 23 Feb 2026. https://www.who.int/news/item/23-02-2026-attacks-on-ukraine-s-health-care-increased-by-20-in-2025 (read 29 Nov 2026)
- **M3** Safeguarding Health in Conflict Coalition / Insecurity Insight. "Ukraine: Violence Against Health Care in Conflict 2025" (Care in the Crosshairs country brief). 2026; PDF metadata 2 Jun 2026. https://www.insecurityinsight.org/wp-content/uploads/2026/04/2025-SHCC-Ukraine.pdf (read 29 Nov 2026)
- **M4** Safeguarding Health in Conflict Coalition / Insecurity Insight. "Care in the Crosshairs: Violence Against Health Care in Conflict 2025." Annual report, 2026; PDF metadata 1 Jun 2026. https://www.insecurityinsight.org/wp-content/uploads/2026/04/2025-SHCC-Annual-Report.pdf (read 29 Nov 2026)
- **M5** United Nations in Ukraine. "Extensive Civilian Harm from Russian Attacks This Spring." Press release on the OHCHR / HRMMU periodic report (1 Mar–31 May 2024), 3 Jul 2024. https://ukraine.un.org/en/node/273037 (read 29 Nov 2026)
- **M6** Human Rights Watch. "World Report 2026: Ukraine." 9 Jan 2026. https://www.hrw.org/world-report/2026/country-chapters/ukraine (read 29 Nov 2026)
- **M7** Truth Hounds. "Calculated Harm: Attacks on Emergency Responders in Ukraine" (24 Feb 2022–31 Oct 2025). Case page dated 5 May 2026; PDF metadata 10 Jul 2026. https://truth-hounds.org/wp-content/uploads/2026/07/calculated-harm-attacks-on-emergency-responders-in-ukraine.pdf (read 29 Nov 2026)
- **M8** Truth Hounds. "Armed Attacks Resulting in Harm to Emergency Responders in Ukraine: Updated Datasets (November 2025 – May 2026)." PDF metadata 14 Jul 2026. https://truth-hounds.org/wp-content/uploads/2026/07/armed-attacks-resulting-in-harm-to-emergency-responders-in-ukraine-updated-datasets.pdf (read 29 Nov 2026)
- **M9** Médecins Sans Frontières. "The destruction of healthcare in Ukraine is deliberate and calculated" (press release for "No Safe Place to Heal"), 13 Jul 2026. https://www.msf.org/destruction-healthcare-ukraine-deliberate-and-calculated (read 29 Nov 2026)
- **M10** UN OCHA. "Ukraine: Humanitarian Access Snapshot (March - April 2025)." ReliefWeb, 8 May 2025. https://reliefweb.int/report/ukraine/ukraine-humanitarian-access-snapshot-march-april-2025-enuk (read 29 Nov 2026)
- **M11** United Nations in Ukraine. Humanitarian Coordinator a.i. Bernadette Castel-Hollingsworth condemns attacks impacting humanitarians delivering vital aid. Statement, 14 May 2026. https://ukraine.un.org/en/315516-humanitarians-must-be-protected-while-safely-delivering-aid-those-need (read 29 Nov 2026)
- **M12** Norwegian Red Cross (Health Care in Danger). "Training Manual for Ambulance and Pre-Hospital Response in Risk Situations" (TARRS). 2025. https://www.rodekors.no/globalassets/_rapporter/diverse/health-care-in-danger-hcid/2025_tarrs_training-manual.pdf (read 29 Nov 2026)
- **M13** ICRC (Health Care in Danger). "Ambulance and pre-hospital services in risk situations." November 2013. https://www.icrc.org/chi/assets/files/publications/icrc-002-4173.pdf (read 29 Nov 2026)
- **M14** Romanian Ministry of National Defence. Press release, 25 Apr 2026. https://english.mapn.ro/cpresa/6755_Press-Release (read 29 Nov 2026)
- **M15** Romanian Ministry of National Defence. Press release, 29 May 2026. https://english.mapn.ro/cpresa/6785_press-release (read 29 Nov 2026)

---

## UNVERIFIED (not used above)

These appeared only in search-engine summaries or secondary media. Their primary text was not fetched and checked, so keep them out of the plan.

- WHO SSA dashboard (extranet.who.int/ssa) raw totals and transport breakdowns. The dashboard itself was not fetched. The WHO figures above come from WHO press releases.
- Physicians for Human Rights figures on Ukraine. No PHR page was fetched.
- ICRC "Health Care in Danger" global statistics. No figure was fetched. Only the 2013 ambulance report (M13) was read.
- An OSCE-attributed claim of "over 90 Ukrainian medics killed by double-tap strikes" (Yahoo headline).
- An earlier Truth Hounds count of "at least 36 double-tap strikes" from Feb 2022 to Aug 2024 (United24 and Kyiv Independent).
- HRW "Hunted From Above" (June 2025, Kherson): 45 drone attacks, including on ambulances. Seen only in a search summary.
- Galați, 29 May 2026: "two people injured" (a woman and a child) and "220 evacuated" on 25 Apr 2026. Seen only in Romanian media summaries (digi24, liga.net), not in the MApN English text fetched.
- A UN News figure of "3,205 attacks" (Aug 2026). Seen in a search summary, not fetched.
- A figure of "582 attacks in 2025" from a LinkedIn post.
- The DSNS / SES own website statements on rescuers killed. These were not fetched directly. The SES totals in F6 come through Truth Hounds.
