# 02. Electricity generation

Per-feature detail for all 33 OSM plants is in `docs/feature_ledger.md` (generated). This page gives findings.

## Verified fleet (SE-RAMP 2040 map, 2021 data; Historical)

Source: S01, "Electricity Sector Overview" map labels. The PDF text extraction interleaves labels, so each row's attribution is **Medium** confidence.

| Plant (S01 label) | Type | MW label | Owner type |
|---|---|---|---|
| Sepangar Bay (SBPC) | CCGT gas | 100.0 | IPP |
| Ranhill Powertron I (RPI) | CCGT gas | 190.0 | IPP |
| Ranhill Powertron II (RPII) | CCGT gas | 190.0 | IPP |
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

1. **Existence matches (12 of 33 plants)**: Tenom Pangi, Rugading, Teluk Salut, Sepangar Bay, SPR, Kimanis, Kubota, Tawau, Sandakan, Patau-Patau, Serudong, Tadau LSS get an independent "existing" listing in S01 (status Operational, 2021/2022). Note one is the relation "Ranhill Powertron I & II", which may duplicate the Teluk Salut and Rugading polygons.
2. **Capacity discrepancies**: OSM vs S01 label: Tenom Pangi 72.56 vs 66.9; Kubota 64 vs 55.0; Tawau 32.7 vs 22.0; Sandakan 36 vs 53.4; Patau-Patau 103.4 vs 70.9. Do **not** publish an OSM capacity for these until reconciled; show "capacity unverified" or the S01 value with its year.
3. **Not plants**: "Sabah Electricity Sdn. Bhd." and "Pencawang Elektrik SESB" are polygons tagged `power=plant` with no source or output. By name they look like a corporate/substation site (Unverified; reclassify candidate).
4. **Small solar and hybrid island stations (about 17 features)**: nine "Stesen Solar Hibrid Pulau/Kampung ..." stations (SESB-operated per OSM), three named 1 to 1.7 MW solar plants (Keningau, Papar, Kuala Penyu), two Labuan LSS (10 MW, 5 MW) and four unnamed PV polygons. S01 confirms off-grid island/rural SESB stations exist (C06) but names none; **all Unverified**.
5. **Missing from OSM as plants**: the FiT mini-hydro, biomass and biogas plants and the Tawau Canopy plant listed in S01 do not appear by name in the 33. Whether they are mapped under other names is Unverified.
6. **Fuel mix** (S01, 2021, Historical): gas 86%, diesel/MFO 6.7%, renewables 7.3% (C11). OSM has 8 gas plants of 33, which says nothing about energy share.

## Why zero generators were retained

`power=generator` features are tiny: individual machines on a plant, or panels. The extraction keeps generators only if tagged output is at least 1 MW and parseable.

Result of scanning the 2026-12-19 PBF (C29): **140 generators in the study area, all solar PV**: 120 with output tag `yes` (no number), 16 below 1 MW, 4 with no source or output; 136 carry `generator:method=photovoltaic`; none have a name. They are rooftop or unrated PV, so dropping them is correct for a transmission-scale atlas. This is an **OSM tagging fact**, not a script bug.

Consequence: **the 33 plants are the useful generation layer**; large units inside gas/hydro plants are not mapped as generators in OSM.

## Storage

- **Lahad Datu BESS, 100 MW / 400 MWh**: Operational. 50 MW in service July 2025, full output Aug 2025, officially launched Dec 2025 (C25, S11 excerpt, S13). Still not mapped as a power feature in the extract (C29, scan truncated, treat as "not found").
- **ECoS BESS RFP3** (2 x 100 MW at Segaliud and Kalumpang): Planned per the earlier pass, **not re-verified** (C26).
- Kimanis ~100 MW engine plant: **Unverified** (C27; vendor press release only).

## Planned generation (SE-RAMP 2023 plan; Proposed / Planned; schedule slipped)

S01 lists Upper Padas hydro (180 MW, 2029) and a 357 MW new-hydro group tied to PMU Upper Padas by 2030, plus short-term diesel/gas plant-ups of 2023-2025. These are 2023 **Proposed** items. I found no 2026 source confirming construction for any of them. Do not draw them as plants, or label "Proposed (SE-RAMP 2023)".

## Gaps

See `docs/00-research-gaps.md` G01-G04: current (2025-26) fleet table; SESB annual report; per-plant primary sources (SESB/ECoS/IPP); Tawau Canopy and FiT plant mapping.
