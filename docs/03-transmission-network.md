# 03. Transmission network (275 kV and 132 kV)

## Verified structure

- Sabah's main grid is **275 kV and 132 kV** (C13, S01). Distribution is 33 and 11 kV.
- **Two halves:** a West Coast grid and an East Coast grid joined by the single 275 kV East-West Link (Kolopis-Segaliud) (C17, Operational, 2023 text). West Coast has surplus (+44% reserve), East Coast deficit (-55%) (C10), so the link carries power east.
- The East-West Link was being upgraded in 2023 (Segaliud-Dam Road 275 kV is named) so that East-Coast diesel can be phased out (S01).
- **Kolopis-Segaliud is two circuits** and both were lost in Sept 2025 (C18). Cause unverified (see doc 01).
- **Sabah-Sarawak 275 kV tie, Lawas-Mengalong**: Operational since 13 Dec 2025, up to 50 MW (C20). Design: 31 km double circuit (C19). In the dataset it appears as `way/1573388797`, 275 kV, 18.0 km of it in Sarawak (consistent with a 24 km Lawas-border leg only if the OSM way is part of it; not reconciled).
- **Southern Link / SSML** (C21-C24):
  - Phase 1A, Mengalong to Upper Padas, ~60 km: **Under construction** per a June 2026 engineering column (S06); a news excerpt says site installation was "scheduled to begin in July 2026" (S14). Completion 2028. Confidence Medium-Low; no SESB/ECoS primary read.
  - Phase 1B, Upper Padas to Kalumpang, ~270 km: **Planned**.
  - The 330 km total is 60 + 270, which ends at **Kalumpang**. S06 also says the corridor runs "Sipitang to Tawau". The Kalumpang-Tawau section is not described: **Unverified**. CLAUDE.md's "intermediate waypoints (Tenom, Kalumpang) unconfirmed" is now partly resolved: Upper Padas and Kalumpang are named as endpoints of phases in S06; Tenom is not named.
  - The 2023 plan (S01) was Phase 1 by 2024 and Phase 2 to Tawau by 2027 (C24): that schedule has slipped. Label the SSML dashed.

## What OSM shows (145 line features, mapped way-km, not circuit-km)

| Max tagged kV | Ways | Mapped km (Sabah) | Notes |
|---|---|---|---|
| 275 | 16 | ~411 | + 8 km in buffer, 18 km Sarawak tie context |
| 132 | 108 | ~968 | + 23 km in Labuan |
| 66 | 7 | ~19 | **No source supports 66 kV in Sabah** |
| 33 | 14 | ~46 | Distribution voltage per S01 |

Only 1 of 145 ways is named, 33 have an operator, 12 have circuits. Route-by-route verification is impossible with the sources found: no source gives a line list with lengths (gap G08).

### Corrections to assumptions

1. **66 kV**: CLAUDE.md scope mentions "major 66/33 kV corridors". S01 describes Sabah's grid as 275/132 kV transmission and 33/11 kV distribution and never gives 66 kV. OSM has 7 ways and 5 substations tagged 66 kV (e.g. "PMU Tuaran", "Inanam 2" 66;11 kV). They may be mis-tags (66 vs 33 or 132) or a legacy/local level. **Treat as Unverified and do not draw them as transmission.** I did not find the answer; asking SESB or ECoS is the next step.
2. **33 kV is distribution** in Sabah by S01. The 14 33 kV ways are feeders, outside the "transmission" scope; keep them only as a toggleable distribution context layer, if at all.
3. **Mapped length is not circuit length**, and the two Kolopis-Segaliud circuits may share towers. 411 km of 275 kV way is not the 275 kV network length.

## Substations: transmission vs distribution (112)

Rules (proposals; see `docs/feature_ledger.md` for each row). Glossary basis: C14, C15.

| Proposed role | Count | Basis |
|---|---|---|
| Transmission: PMU-named (5) or 275 kV tagged (4; Mengalong counted once) | 9 | name starts "PMU"/"Pencawang Masuk Utama" (S01 glossary) or tagged 275 kV. PMU Tuaran is tagged 66 kV (see below) |
| Transmission or generator grid connection (132 kV tagged) | 28 | tag only; includes plant-adjacent ones (Powertron, Rogading, SPR, Sepangar Bay Power, TNPG Pangi) that are probably the plants' grid-connection yards |
| Distribution | 68 | PPU names, 33 kV tags, and "Pencawang ..." with no voltage (customer/PE substations) |
| Cable terminations | 5 | `substation=*termination*` tags |
| Unknown (66 kV) | 2 | see above |

Facts and limits:
- Only **5 substations carry 275 kV**: Kimanis, Kolopis, PMU Mengalong, Segaliud (OSM tag `transition`, meaning unclear), plus one unnamed way. 275 kV substations are also tagged 132 kV (a 275/132 kV step-down).
- OSM `substation=distribution` is tagged on a 132 kV way (`way/562731234`): the OSM role tag and voltage tag disagree. Voltage wins for my proposal; flagged Unverified.
- Many named 132 kV sites are towns (Keningau, Kudat, Tawau, Semporna, Lahad Datu, etc.). These are consistent with PMUs ("PMUs at major towns", S01) but only three are labelled "PMU" in OSM. **I did not verify any single site's voltage or role against SESB.**
- 58 substations have no voltage tag; 46 of those say `distribution`. Almost all are "Pencawang ..." residential/commercial sites in Kota Kinabalu and Labuan. They are 11/0.415 kV distribution substations (inferred from naming; Unverified) and **should be excluded** from the atlas by the scope rule (no street-level 11 kV/415 V).

Recommendation for Phase 3: include the 275 kV set, 132 kV set (marked "tag-only") and PMU-named sites; exclude unnamed/untagged and customer "Pencawang" features.

## Protection and operation (explainer content, standard engineering; not Sabah-specific, Unverified for SESB)

N-1 means the grid survives the loss of one element; N-2 two. SE-RAMP states the Southern Link targets N-1 for source and N-2 for line security (S01 "Southern Link" slide). The East-West Link currently gives less than that, which is why Sept 2025 happened.

## Gaps

G07 (SESB transmission line list, voltages, circuits), G08 (route lengths), G10 (66 kV question), G11 (Kolopis-Segaliud length: S01 shows "255km" in a garbled map label; not used).
