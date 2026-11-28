# Polaris — ROUTE-1 & ENGINE-1 Evaluation Statistics

This folder archives the reproducible validation and benchmark statistics generated on the compute laptop (`NVIDIA RTX 2000 Ada Generation Laptop GPU`, 8.6 GB VRAM) from local build outputs (`data/build/` is gitignored).

Every dataset is explicitly labelled (`REAL DATA` / `SCENARIO` / `SIMULATED` / `REPLAY`).

---

## 1. Sentinel-1 vs. Copernicus EMSR758 Pechea Flood (`REAL DATA`)

- **Data:** Copernicus Sentinel-1A GRD VV (2024-09-21, calibrated $\sigma^0$, water mode) evaluated against Copernicus EMS **EMSR758 AOI03 Pechea DEL v1** (`observedEventA`).
- **Full JSON:** [`s1_validation.json`](s1_validation.json)
- **Visual:** [`s1_pechea_slide.jpg`](s1_pechea_slide.jpg)

| Metric | Value |
|---|---|
| Valid AOI pixels | `946,310` (`1.47%` flooded = `13,933` pixels) |
| ROC AUC (water mode) | **`0.692`** |
| Mean water score (flooded vs. dry) | `0.358` vs. `0.161` |
| Dark water test ($\sigma^0 < -15\text{ dB}$) | **`51.7%`** flooded vs. **`20.2%`** dry (`2.56×` enrichment) |
| Galați city demo segments (Sept 2024) | `0.00` (city did not flood — honest null) |

| Score threshold | Precision | Recall | IoU |
|---|---:|---:|---:|
| `≥ 0.3` | `0.030` | `0.476` | `0.029` |
| `≥ 0.5` | `0.039` | `0.301` | `0.036` |
| `≥ 0.7` | `0.071` | `0.195` | `0.055` |

> **Operational takeaway:** Sentinel-1 water-mode AUC (`0.692`) is too noisy to block roads on its own; Polaris uses Sentinel-1 to **rank where drones look first**, while **Copernicus EMS is the authority**.

![Copernicus Sentinel-1 vs. EMSR758 Pechea Validation](s1_pechea_slide.jpg)

*Contains modified Copernicus Sentinel data [2024], processed by the Polaris team. Flood delineation: Copernicus Emergency Management Service © European Union, 2024 (EMSR758). Put both lines on any slide that shows this figure.*

---

## 2. LADI-v2 Road-Passability Benchmark on RescueNet (`REPLAY`, proxy imagery)

- **Model:** `MITLL/LADI-v2-classifier-small` on `NVIDIA RTX 2000 Ada Laptop GPU` (`cuda`).
- **Dataset:** RescueNet validation set (`449` aerial frames + pixel masks, Florida hurricane proxy, **CC BY-NC-ND** — frames unmodified, never used on commercial/business slides).
- **Full summary JSON:** [`ladi_summary.json`](ladi_summary.json)

| Metric | Value |
|---|---|
| Images scored | `449` |
| Exact 3-class accuracy (`CLEAR` / `BLOCKED` / `UNSURE`) | **`33.4%`** (`150 / 449`) |
| False `CLEAR` on `BLOCKED` roads | **`0 / 54`** (conservative bias toward `UNSURE`) |
| Total GPU runtime (`load + inference + mask scoring`) | `105.5 s` (`84.9 s` inference) |

**Confusion matrix (rows = RescueNet mask ground truth, columns = LADI-v2 predicted):**

| Actual \ Predicted | `CLEAR` | `BLOCKED` | `UNSURE` |
|---|---:|---:|---:|
| **`CLEAR`** | `8` | `25` | `199` |
| **`BLOCKED`** | **`0`** | `11` | `43` |
| **`UNSURE`** | `0` | `32` | `131` |

> **Operational takeaway:** Because LADI-v2 labels whole frames rather than individual streets and scored `33.4%` (mostly abstaining to `UNSURE`), the live demo replays verdicts from RescueNet masks (`precompute.py --from-masks`) and states this explicitly.

---

## 3. Galați Walk Graph & Evacuation Solver (`REAL DATA` network + `SCENARIO` shelters)

- **Walk graph (`walk_galati.pkl`):** OpenStreetMap pedestrian network clipped to Galați + Copernicus DEM GLO-30 node elevations with Tobler crowd-pace speed (`4.5 km/h` flat):
  - **`9,350` nodes**, **`12,876` edges**
- **Solver (`engine/engine.py`, NetworkX `min_cost_flow`):**
  - Warm solve latency: **`~7–11 ms`** (cold graph load: `~270–330 ms`) — well under the `< 1 s` acceptance target.
  - Observed route-verdict detours on Galați demo (`node_events.sample.jsonl` + `routes.geojson`), measured **before REG-1 (#38)**. Since #38, S3 sits inside the hazard polygon and takes no new arrivals without an L3 override, so `evac:S1` goes elsewhere; re-measure before quoting:
    - `evac:S1 → S3` (`120` people): `18.5 min` → **`19.7 min`** (+1.2 min detour around `R3` EMS `BLOCKED`, `route_ids: ["R1"]`)
    - `B03 → S2` (`22` people): `10.1 min` → **`11.7 min`** (+1.6 min detour around `R2` DRONE `BLOCKED`)

---

## 4. Local VLM Triage Notes (`SIMULATED`, advisory-only)

- **Model:** `HuggingFaceTB/SmolVLM-500M-Instruct` (`cuda`, `bfloat16`) via `verdict/vlm_triage.py`, cached in `verdict/triage_notes.json` for `UNSURE` RescueNet frames (`11553`, `12327`).
- **Role:** Advisory text only (`triage_note` on `UNSURE` segments); never overrides verdicts because compact VLMs can overstate road damage — keeping `UNSURE` under human officer review.
