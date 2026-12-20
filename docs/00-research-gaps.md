# 00. Research gaps (kept separate from verified findings)

Findings are in docs 01-05 and `docs/SOURCES.md`. This page lists only what is **not** established. Phase 2 was one session of research; these are open, not failures.

| ID | Gap | Why it matters | Suggested next step |
|---|---|---|---|
| G01 | Current (2025-26) generation fleet and dependable MW. All plant sizes are 2021 (S01) | OSM capacities disagree with S01 for 5 plants (doc 02) and may be nameplate | SESB/ECoS annual report or ECoS statistics; Energy Commission "Malaysia Energy Statistics" if it covers Sabah |
| G02 | Per-plant primary sources (SESB/IPP) for the 12 matched plants | Existence rests on one map | IPP and SESB web pages; ECoS licence register |
| G03 | 17 small solar / hybrid-island / FiT features are all Unverified; Tawau Canopy and FiT mini-hydro/biomass not found in OSM | Might be real small plants or mapping junk | SESB hybrid-island page; SEDA/ECoS FiT list |
| G04 | The "Ranhill Powertron I & II" relation vs Teluk Salut and Rugading polygons may be duplicates | Double counting 380 MW | Inspect relation members in OSM |
| G05 | Legal commencement date and instrument for Sabah electricity regulation; whether Act 447 still applies in Sabah | Governance text | Sabah State Gazette / ECoS legal page |
| G06 | Cause of the Sept 2025 outage (CLAUDE.md "storm" vs "landslide/tower") and a 2026 tower collapse at Ranau that may be a separate incident | Fact in the explainer | SESB statement; read S07/S08 in full |
| G07 | No SESB list of transmission lines (voltages, circuits, lengths) | 145 OSM line features can't be validated per way | Request SESB/ECoS single-line summary (public parts only; no internal SLDs) |
| G08 | Kolopis-Segaliud length (S01 label "255km" is garbled) and Lawas-Mengalong OSM 18 km vs 24+7 km design | Data labels | S10 PDF (fetch failed), SESB press page |
| G09 | SESB financial/technical statistics: subsidy, losses, customer counts, feeder counts | Educational context | SESB annual report; S01 tables not extracted |
| G10 | **66 kV in Sabah**: 7 line ways and 5 substations tagged 66 kV with no source | Scope rule mentions 66 kV | Ask SESB/ECoS; check if mis-tag of 33 or 132 kV |
| G11 | Not verified: SSU terminology; PE vs "Pencawang Elektrik" at SESB | Terminology | SESB documents |
| G12 | Household connection rules (DB, RCCB, supply limits); frequency 50 Hz not sourced | Explainer last mile | ST/ECoS wiring guideline (found in search, not read) |
| G13 | SSML: actual construction start/progress, Kalumpang-Tawau section, primary source (SESB/ECoS/ministry) | Under construction label rests on a column | SESB or Ministry press release |
| G14 | ECoS BESS RFP3 and Kimanis ~100 MW engine plant not re-verified | Planned/Unverified labels | ECoS notices; vendor/SESB statement |
| G15 | SE-RAMP page numbers not recorded (extractor dropped them) | Citation rigor | Open the PDF and add pages to SOURCES.md |
| G16 | OSM BESS: scan output truncated; Lahad Datu BESS not confirmed absent | Overlay needs an `Approximate` marker if absent | Re-run scan printing counts only |
| G17 | OSM completeness vs the real grid is UNKNOWN; PBF integrity UNVERIFIED | Cannot say how much of the grid is mapped | Compare with SESB facility list when found |

Web research limits: one source (S10) failed to load; several are search excerpts only (marked in SOURCES.md). No subagents were used.
