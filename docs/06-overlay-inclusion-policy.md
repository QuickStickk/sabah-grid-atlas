# Phase 3: curated-overlay inclusion policy and result

Status: policy approved with amendments 20 Dec 2026 and implemented in `data/curated_overlays.json` (commit `7c28a55`). This page describes the **actual result**. Build with `scripts/build_curated_overlays.py`; check with `scripts/validate_curated_overlays.py`. Per-plant evidence and the one operational exception live in `data/evidence_registry.json`, which also feeds `scripts/build_feature_ledger.py`; edit it there, then rebuild both (`scripts/test_generated_files.py` fails if a generated file is stale).

**Central principle.** The 155 default-visible records are not 155 independently verified assets. They are **10 historically evidenced plant matches** (listed as existing in SE-RAMP 2040, 2021/22), **1 interconnection with independent operating evidence** (Lawas-Mengalong) and **144 OSM-mapped infrastructure candidates**. Legend and popups must keep that distinction visible.

## Result in numbers

| Set | Count |
|---|---|
| OSM inventory (`data/osm_sabah_grid.geojson`) | 290 (33 plants, 112 substations, 145 lines/cables) |
| OSM-derived records, **default-visible** | **155** |
| OSM-derived records, conditional (all `default_visible: false`) | **51** |
| Inventory-only OSM features (no record, kept in GeoJSON and ledger) | **84** |
| Supplemental (non-inventory) records, all in the off-by-default Projects layer | **3** |
| **Total records** | **209** |

The **default map shows 155 records**; the 3 supplemental records appear only when the Projects layer is switched on. The 140 `power=generator` features were dropped at extraction (`generator_dropped_small_unrated_or_ambiguous` = 140) and are not in the GeoJSON.

| Group | Inventory | Default | Conditional | Inventory only |
|---|---|---|---|---|
| Plants | 33 | 10 | 16 | 7 |
| Substations | 112 | 35 | 14 | 63 |
| Lines and cables | 145 | 110 | 21 | 14 |
| **Total** | **290** | **155** | **51** | **84** |

## Layers

| Layer | Records | Default |
|---|---|---|
| `plants_se_ramp_listed` | 10 | on |
| `substations_hv` | 35 | on |
| `lines_275kv` | 14 | on |
| `lines_132kv` | 95 | on |
| `interconnection_sabah_sarawak` | 1 | on |
| `plants_unmatched_gas` | 2 | off |
| `plants_small_solar_unverified` | 14 | off |
| `substations_66kv` | 3 | off |
| `substations_ppu_named` | 9 | off |
| `substations_tag_conflict` | 2 | off |
| `lines_66kv` | 7 | off |
| `context_buffer_lines` | 12 | off |
| `network_labuan` | 2 | off |
| `projects_ssml` | 3 | off |

## Status enum and dates

Enum: `Operational`, `Under_Construction`, `Planned`, `Proposed`, `Historical`, `Unverified`.

- OSM-only lines and substations, including all 66 kV: `Unverified`.
- The ten SE-RAMP plant matches: `Unverified`, `status_as_of` "2021/2022" (year-only evidence, no invented day or month). Not `Operational` (no current evidence) and not `Historical` (no evidence of closure).
- **The one exception: Lawas-Mengalong tie** (`way/1573388797`, OSM name "Lawas-Mengalong"): `Operational`, because Sarawak Energy independently confirms operation (S29, release dated 24 Jan 2026: power exchange began 13 Dec 2025, up to 50 MW at publication). Evidence confidence stays **Medium** (the match rests on the OSM name and location). No other OSM feature without independent status evidence may be `Operational`.
- SSML Phase 1A: `Under_Construction` (project/loan start reported Sept 2025; over 30% complete as reported 29 Nov 2026 by Bernama, physical installation start unconfirmed). Phase 1B: `Planned` (funding pending as reported 30 Nov 2026).
- `status_as_of` is the date of the status evidence; `geometry_as_of` is the date of the geometry (OSM records: 2026-12-19). They are never merged.

## Record schema

`id`, `name`, `type`, `layer`, `default_visible`, `status`, `status_basis`, `status_as_of`, `data_source` (`OSM_Geometry` | `Schematic_Reported` | `Schematic_Connector` | `Approximate`), `geometry_as_of`, `evidence_confidence`, `coordinate_accuracy_m` (nullable), `coordinate_note`, `source_ids`, `source_url`, plus `osm_ref` for OSM-derived records. Optional: `capacity` (S44 year, installed and dependable MW, source ID), `note`, `voltage_kv`, `area_location`, `osm_tags`, `geometry` (supplemental point only), `endpoints`, `geocoding`. OSM records never copy geometry; join to the GeoJSON by exact `osm_ref`. `Schematic_Connector` is reserved for straight illustrative SSML links, none of which exist at present.

## Inclusion rules by group

**Plants (33): 10 default, 16 conditional, 7 inventory only**
- Default: Tenom Pangi, Sepangar Bay, SPR, Kimanis, Kubota, Tawau, Sandakan, Patau-Patau, Serudong, Tadau LSS (S01, C28; name-level match, Medium). Shows "SE-RAMP listed a plant here in 2021/22". Does not imply current operation, a correct OSM capacity (five disagree with S01) or a surveyed polygon.
- Conditional: Rugading (Powertron II) and Teluk Salut (Powertron I), historical name matches (S44–45, 2022/2023, Medium, current operation Unverified). The optional layer keeps its original ID `plants_unmatched_gas`. Another layer holds 14 named small solar/hybrid sites (`plants_small_solar_unverified`; existence, capacity and grid connection unverified, G03).
- Inventory only: the "Ranhill Powertron I & II" relation grouping both ways (C40, no additional capacity), "Sabah Electricity Sdn. Bhd.", "Pencawang Elektrik SESB" and 4 unnamed solar polygons. (Small solar/hybrid total is 18 = 14 conditional + 4 inventory only.)

**Substations (112): 35 default, 14 conditional, 63 inventory only**
- Default: tagged 275 kV (5) or 132 kV (30), including 7 unnamed ("Unnamed OSM-mapped substation, role unverified"). Does not imply SESB ownership (S20 s1.2.2 allows distribution at 132 kV and below), a transmission role, or any ratio or capacity.
- Conditional: 66 kV (3, unverified, G10); PPU-named (9); tag conflicts (2: `way/562731234`, `way/1289261852`).
- Inventory only: 46 local "Pencawang", 2 cable terminations at 66 kV, 4 other 33 kV-tagged, 11 untagged unnamed.

**Lines and cables (145): 110 default, 21 conditional, 14 inventory only**
- Default: 275 kV (14), the Lawas-Mengalong tie (1), 132 kV in Sabah (95 = 94 lines + 1 cable). Solid OSM geometry. Does not imply circuit count, that mapped length is network length, or corridor sharing. The tie's length is not stated: SE-RAMP design 31 km vs 34 km in the Sarawak minister's speech (S36) is unresolved, and 326 km / 881 towers is the whole regional expansion.
- Conditional: 66 kV (7); buffer-zone context lines (12); Labuan network (2).
- Inventory only: 33 kV lines (11) and cables (3).

## Supplemental records (3, Projects layer, off by default)

- **Tawau locality marker** (`Approximate`, `Planned`): the town-centre `place=city` node from Nominatim (S37). It is not a substation or confirmed transmission endpoint; `coordinate_accuracy_m` is null.
- **SSML Phase 1A** and **Phase 1B**: project records with `geometry: null`. They are shown as information only. Sources disagree on the Phase 1B end: S25 says Tawau, S06 says PMU Kalumpang.

## What was omitted, and why

- **Lahad Datu BESS: no map record.** 3 queries, 0 results, and it is not in OSM. The fact (100 MW / 400 MWh, operational since August 2025, S28 p.89) stays in the documentation only.
- **Upper Padas: no marker.** 4 queries, 0 results.
- **SSML connectors: none.** Each would need two defensible endpoints and Upper Padas is missing. If a connector is ever added it must be labelled "Visual connector — not a route alignment." with no length, waypoints or continuous 330 km line.
- ECoS storage procurement (S47) and Kimanis Power Dua construction (S48) are documented without new geometry. No vendor identity assumed (G14).

## Geocoding rules (completed)

`nominatim.openstreetmap.org` was used for 9 manual one-off lookups only, never at runtime: sequential, generic User-Agent, results logged in `data/geocoding_log.json` with attribution. A town-centre result is not a facility location, and a bounding box is not a positional-accuracy measure.
