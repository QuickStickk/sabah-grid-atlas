# 02. Electricity generation

Per-feature detail for all 33 OSM plants is in `docs/feature_ledger.md` (generated). This page gives findings.

## Plants listed as existing in SE-RAMP 2040 (map labels, 2021/22 data; historically evidenced)

Source: S01, "Electricity Sector Overview" map labels. The PDF text extraction interleaves labels, so each row's attribution is **Medium** confidence.

| Plant (S01 label) | Type | MW label | Owner type |
|---|---|---|---|
| Sepangar Bay (SBPC) | CCGT gas | 100.0 | IPP |
| Ranhill Powertron I (RPI) | CCGT gas | 190.0 | IPP (site not named in S01) |
| Ranhill Powertron II (RPII) | CCGT gas | 190.0 | IPP (site not named in S01) |
| Kimanis (KPSB) | CCGT gas | 285.0 | IPP |
| SPR | CCGT gas | 100.0 | IPP |
| Tenom Pangi HEP | Hydro | 66.9 (ambiguous label) | SESB |
| SESB SJ Patau2 (Labuan) | CCGT/OCGT gas | 70.9 | SESB |
| SESB SJ Sandakan (GT Batu Sapi, GT Gantisan) | Gas turbines / diesel | 53.4 (ambiguous) | SESB |
| SESB SJ Kubota | Diesel | 55.0 | SESB |
| SESB SJ Tawau | Diesel | 22.0 (ambiguous) | SESB |
| SESB SJ Tawau Canopy | Diesel | 8.6 | SESB |
| LSS Tadau (Suria 2.0 + Lumina 48.0) | Solar | 50 | IPP, excluded from dependable capacity |
| Mini-hydro, biomass, biogas FiT plants | Renewable | 0.5 to 10.98 each | IPP |
| Serudong (33), Libaran (30), TSH biomass (10) | Re-commissioned in 2022 | n/a | not in the 1,179 MW |

"Dependable" capacity is what a plant can reliably deliver, usually below nameplate. **OSM `plant:output:electricity` is a contributor's number with no stated basis**, so differences from S01 are expected, not errors (see below).

## OSM vs the fleet: findings

1. **Name-level existence matches (10 of 33 plants)**: Tenom Pangi, Sepangar Bay, SPR, Kimanis, Kubota, Tawau, Sandakan, Patau-Patau, Serudong, Tadau LSS have a matching "existing" listing in S01 (listed as existing in 2021/22; not confirmed as operating now). In `data/curated_overlays.json` their status is `Unverified` with `status_as_of` "2021/2022"; the generated ledger shows the same, with "2021/2022" in its "Evidence as of" column. These are matched by plant name only, so each is Medium confidence.
   **Powertron sites (C40).** Table 36 (S44) and the operator (S45) identify Powertron I at Teluk Salut (way/399307649) and II at Rugading (way/399307612). Both stay optional and Unverified for present operation. The local S18 PBF confirms relation/16204619 contains these two ways. It adds no third plant. The 33 OSM objects are an inventory, not a fleet count.
2. **Capacity discrepancies**: OSM vs S01 label: Tenom Pangi 72.56 vs 66.9; Kubota 64 vs 55.0; Tawau 32.7 vs 22.0; Sandakan 36 vs 53.4; Patau-Patau 103.4 vs 70.9. Do **not** publish an OSM capacity for these until reconciled; show "capacity unverified" or the S01 value with its year.
3. **Not plants**: "Sabah Electricity Sdn. Bhd." and "Pencawang Elektrik SESB" are polygons tagged `power=plant` with no source or output. By name they look like a corporate/substation site (Unverified; reclassify candidate).
4. **Small solar and hybrid island stations (18 features)**: nine "Stesen Solar Hibrid Pulau/Kampung ..." stations (SESB-operated per OSM), three named 1 to 1.7 MW solar plants (Keningau, Papar, Kuala Penyu), two Labuan LSS (10 MW, 5 MW) and four unnamed PV polygons. S01 confirms off-grid island/rural SESB stations exist (C06) but names none; **all Unverified**.
5. **Missing from OSM as plants**: the FiT mini-hydro, biomass and biogas plants and the Tawau Canopy plant listed in S01 do not appear by name in the 33. Whether they are mapped under other names is Unverified.
6. **Fuel mix** (S01, 2021, Historical): gas 86%, diesel/MFO 6.7%, renewables 7.3% (C11). OSM has 8 gas plants of 33, which says nothing about energy share.

## Why zero generators were retained

`power=generator` features are tiny: individual machines on a plant, or panels. The extraction keeps generators only if tagged output is at least 1 MW and parseable.

Result of scanning the 2026-12-19 PBF (C29): **140 `power=generator` features in the study area**. **136** are tagged `generator:method=photovoltaic` (120 with output tag `yes` and no number, 16 below 1 MW). The **other 4 are unclassified**: no generating source and no output tag (three carry only `power=generator`; one adds operator tags; no `generator:source`, `generator:method` or output). None of the 140 has a name. The 136 PV-method features are small or unrated PV, so dropping them is correct for a transmission-scale atlas; the 4 unclassified ones cannot be called PV or anything else. This is an **OSM tagging fact**, not a script bug.

The retained inventory cannot tell us whether a larger machine was omitted, left unrated or mapped under another tag.

## What the MW figures mean

ST’s 2022 Table 36 (S44, C39) separates equipment capacity from what the system could count on. These are name-based comparisons. A figure can change with the year, measurement basis or grouping of units.

| Plant | Installed MW | Dependable MW |
|---|---:|---:|
| Kubota | 64 | 45 |
| Tawau | 44 | 22.90 |
| Tawau Canopy | 14.25 | 6.21 |
| Sandakan | 58 | 54.35 |
| Teluk Salut | 208.64 | 190 |
| Rugading | 214.80 | 190 |
| Sepanggar Bay | 124.40 | 100 |
| Kimanis | 285 | 285 |
| SPR | 108.20 | 100 |

Kubota’s mapped 64 MW happens to equal the installed figure. The tag does not specify its basis. Do not use it as real-time output or carry 2022 dependable capacity forward to 2026. Tawau Canopy remains a separate table entry without a mapped match.

## Storage

- **Lahad Datu BESS, 100 MW / 400 MWh**: **Operational since August 2025**, per the TNB Sustainability Statement 2025 ("officially operational since August 2025", providing peak-period reserve and East Coast stability; S28, printed p.89, read directly). An InvestSabah excerpt (S11) gives 50 MW in July 2025 and an official launch in December 2025, which is consistent with a ceremony after operation began; the dates are not reconciled by a single primary source. A scan of the PBF's power features (528) found none tagged or keyworded as battery/storage (0), so this scan found no matching OSM feature. Phase 3 geocoding (S37, `data/geocoding_log.json`) found no defensible location, so it has **no map record**. It remains a documented operational facility; the atlas shows no point for it and does not guess one (G16, C32).
- **ECoS RFP3, Planned.** Each of PMU Segaliud and PMU Kalumpang is listed for 100 MW / 200 MWh (S47, C26). Procurement alone establishes no award or construction.
- **Kimanis Power (Dua), Under construction as reported on 18 Nov 2026** (S48, C41). RAM reports 86.6% progress at end October on this 100 MW gas project. End December was a revised target. Keep the 285 MW plant separate. Whether the vendor’s engine order (S12, C27) serves Power Dua is Unverified.

## Planned generation (SE-RAMP 2023 plan; Proposed / Planned; schedule slipped)

S01 lists Upper Padas hydro (180 MW, 2029) and a 357 MW new-hydro group tied to PMU Upper Padas by 2030, plus short-term diesel/gas plant-ups of 2023-2025. These are 2023 **Proposed** items. The dated list alone does not establish construction. Do not draw them as plants, or label "Proposed (SE-RAMP 2023)".

## Gaps

See `docs/00-research-gaps.md` G01-G04: current (2025-26) fleet table; SESB annual report; per-plant primary sources (SESB/ECoS/IPP); Tawau Canopy and FiT plant mapping.
