# Phase 3: curated-overlay inclusion policy

Status: **approved with amendments, 20 Dec 2026; implemented the same day** in `data/curated_overlays.json` (see "Phase 3 outcome" at the end). Counts come from `data/osm_sabah_grid.geojson` (290 features: 33 plants, 112 substations, 145 lines/cables; Geofabrik snapshot 2026-12-19) and are read-only.

**Central principle.** The 155 default features are not 155 independently verified assets. They are **10 historically evidenced plant matches** and **145 OSM-mapped infrastructure candidates**. Legend and popups must make that distinction obvious. All 290 original features stay in the GeoJSON and `docs/feature_ledger.md` whether or not they get a record.

## Counts

| Group | Inventory | Default | Conditional (separate layer) | Inventory only |
|---|---|---|---|---|
| Plants | 33 | 10 | 16 | 7 |
| Substations | 112 | 35 | 14 | 63 |
| Lines and cables | 145 | 110 | 21 | 14 |
| **Total** | **290** | **155** | **51** | **84** |

Plus 6 new records outside the inventory: 1 BESS, 3 SSML nodes (2 new markers; Mengalong references the existing OSM feature), 2 SSML schematic links. The 140 `power=generator` features are not in the 290 and none are proposed.

## Status enum and date fields

Enum: `Operational`, `Under_Construction`, `Planned`, `Proposed`, `Historical`, `Unverified`.

| Case | `status` | Note |
|---|---|---|
| OSM-only lines and substations, all 66 kV | `Unverified` | |
| 10 SE-RAMP plant matches | `Unverified` | `status_basis`: SE-RAMP listed as existing 2021/22 (S01, C28). Not `Operational` (no current evidence); not `Historical` (no evidence of closure) |
| Lahad Datu BESS | `Operational` | TNB Sustainability Statement 2025 p.89 (S28) |
| SSML Phase 1A | `Under_Construction` | Project/loan start reported Sept 2025; physical start unconfirmed, stated in the record |
| SSML Phase 1B | `Planned` | Funding pending as reported 30 Nov 2026 |

Use `status_as_of` (date of the status evidence) and `geometry_as_of` (date of the geometry), never a single `as_of`. Example: an OSM line has `geometry_as_of` 2026-12-19 and `status_as_of` null. Year-only evidence is written `2021/2022`, never given an invented day or month.

## Record schema (final)

`id`, `name`, `type`, `layer`, `default_visible`, `status`, `status_basis`, `status_as_of`, `data_source` (`OSM_Geometry` | `Schematic_Reported` | `Schematic_Connector` | `Approximate`), `geometry_as_of`, `evidence_confidence`, `coordinate_accuracy_m` (nullable), `coordinate_note`, `source_ids`, `source_url`, plus `osm_ref` for OSM-derived records. Optional: `note`, `voltage_kv`, `area_location`, `osm_tags` (a few OSM tags, ODbL), `geometry` (supplemental point only), `endpoints`, `geocoding`. `Schematic_Connector` is reserved for straight illustrative SSML links labelled "Visual connector — not a route alignment." `source_url` is the primary source for the record's status, or the OSM object page for OSM-only records. Layers (with `default_visible` and legend text) are defined once at the top of the JSON; a record's `default_visible` equals its layer's.

## Plants (33): 10 / 16 / 7

- **Default 10**: Tenom Pangi, Sepangar Bay, SPR, Kimanis, Kubota, Tawau, Sandakan, Patau-Patau, Serudong, Tadau LSS. Sources S01, C28. Name-level match, confidence Medium. Shows "SE-RAMP listed a plant here in 2021/22". Must not imply current operation, that the OSM capacity is right (five disagree with S01; show S01's value with its year), or a surveyed polygon.
- **Conditional 16**
  - Rugading and Teluk Salut (2): "OSM-mapped gas plant, unmatched". Must not be matched to Ranhill Powertron I/II or given a verified capacity (G04).
  - 14 named small solar/hybrid, optional layer, off by default. Shows "an OSM contributor mapped a solar site here". Must not imply existence, capacity or grid connection (G03).
- **Inventory only 7**: the "Ranhill Powertron I & II" relation (possible duplicate of the two polygons), "Sabah Electricity Sdn. Bhd.", "Pencawang Elektrik SESB", 4 unnamed solar polygons (one in the buffer).
- Small solar/hybrid total is **18** = 9 hybrid-island + 3 named solar + 2 Labuan LSS + 4 unnamed (14 conditional + 4 inventory only).

## Substations (112): 35 / 14 / 63

- **Default 35**: tagged 275 kV (5) or 132 kV (30), including 7 unnamed, labelled **"Unnamed OSM-mapped substation, role unverified"**. PMU-named sites add "name indicates main intake substation" (S01 glossary, C14). Sources: S18 tags, S20 s1.2.1. Must not imply SESB ownership (S20 s1.2.2: distribution can operate at 132 kV and below), a plant-yard versus transmission role, or any voltage ratio or capacity.
- **Conditional 14**
  - 66 kV (3), own layer, dashed or hatched: "OSM-tagged 66 kV; unverified" (G10).
  - PPU-named (9), off by default: "named main distribution substation"; no capacity or ownership implied.
  - Tag conflicts (2): `way/562731234` (132 kV, `substation=distribution`) and `way/1289261852` (132 kV cable termination, not a normal substation). Shown only with a "tag conflict" flag.
- **Inventory only 63**: 46 local "Pencawang", 2 cable terminations at 66 kV, 4 other 33 kV-tagged, 11 untagged unnamed. Matches the scope rule against street-level distribution.
- Unnamed high-voltage candidates total 9: 7 default, 2 conditional (the two tag conflicts above).

## Lines and cables (145): 110 / 21 / 14

- **Default 110**: 275 kV (15 = 14 in Sabah + Lawas-Mengalong tie `way/1573388797`), 132 kV in Sabah (95 = 94 lines + 1 cable). Solid. Shows "OSM-mapped line". Must not imply circuit count (known for 12 ways only), that mapped length is network length, or corridor sharing.
  - The tie carries "power exchange began 13 Dec 2025; up to 50 MW as reported 24 Jan 2026" (S29). Length: 18.0 km is OSM way length in Sarawak, 31 km (SE-RAMP design) vs 34 km (S36) is unresolved, 326 km / 881 towers is the regional expansion and is never the line length.
- **Conditional 21**
  - 66 kV (7): same unverified layer as the substations.
  - **Buffer/context (12; 1 at 275 kV, 11 at 132 kV)**: off by default, labelled "regional context, not confirmed Sabah infrastructure".
  - **Labuan (2)**: own **Labuan network layer** (Labuan is within project scope; ST retains oversight there, S33).
- **Inventory only 14**: 33 kV (11 lines, 3 cables), likely feeders (doc 04).

## New records outside the inventory

- **Lahad Datu BESS** (`Approximate`, `Operational`). A geocoder hit for the town centre does not locate the facility; use a point only if the result identifies the facility or a defensible site, else omit the point and keep the fact in text. `coordinate_accuracy_m` is `null` with `coordinate_note` unless a measurement exists. Not in OSM (0 of 528 power features).
- **SSML** (Phase 1A `Under_Construction`, Phase 1B `Planned`), two separate schematic links, three nodes:
  - Mengalong: reference OSM PMU Mengalong `way/1285211558`; no duplicate marker.
  - Upper Padas: only if a defensible point is found; otherwise a coarse reported-endpoint marker labelled as such, or omit.
  - Tawau: do **not** reuse the OSM 132 kV Tawau substation. Use a separately geocoded locality marker, `Approximate`, "terminal site unknown".
  - Links are straight dashed visual connectors. Legend text: "visual connector, not a route alignment". No computed length, no waypoints, no continuous 330 km line.
- **Not proposed**: ECoS BESS RFP3 sites, Kimanis engine plant (unverified, G14).

## Other decisions

- Records for OSM features reference `osm_ref` and do not copy geometry (keeps OSM-derived data inside the ODbL GeoJSON). The 84 inventory-only features get no record.
- Extra fields: `evidence_confidence`, `coordinate_accuracy_m`, `coordinate_note`, `status_basis`.
- **Geocoding:** `nominatim.openstreetmap.org` approved for a small number of manual one-off lookups only, never as a runtime dependency. Requirements: at most 1 request/second, an identifying generic User-Agent (no personal details), attribution, cache results, no bulk use. A bounding box is not a positional-accuracy measurement.
- Conditional layers are off by default; the default map shows the 155 plus the new records.

## Phase 3 outcome (20 Dec 2026)

- **Records: 209** = 155 default OSM-derived + 51 conditional OSM-derived (all `default_visible: false`) + 3 supplemental. 84 inventory-only features have no record. The 140 `power=generator` features were already dropped by the extraction (`generator_dropped_small_unrated_or_ambiguous` 140) and are not in the GeoJSON.
- **Geocoding** (`data/geocoding_log.json`, S37): 9 manual Nominatim queries, sequential, generic User-Agent, results cached in the log.
  - **Lahad Datu BESS: omitted.** 3 queries, 0 results; not in OSM. The fact (100 MW / 400 MWh, operational since August 2025, S28 p.89) stays in documentation only, with no map record and no guessed point.
  - **Upper Padas: omitted.** 4 queries, 0 results.
  - **Tawau: locality marker** (town-centre `place=city` node 676458200), `Approximate`, `coordinate_accuracy_m` null, labelled "terminal site unknown"; it is not the OSM 'Tawau' 132 kV substation.
  - **Mengalong:** references the existing OSM PMU Mengalong (`way/1285211558`); no duplicate marker.
- **SSML:** Phase 1A (`Under_Construction`, physical start unconfirmed) and Phase 1B (`Planned`, funding pending as reported 30 Nov 2026) are separate no-geometry project records in the off-by-default `projects_ssml` layer. **No connector is drawn** because each would need two defensible endpoints and Upper Padas is missing. Sources disagree on the Phase 1B end (S25 Tawau, S06 PMU Kalumpang); the record says so.
- **Interconnection tie** (`way/1573388797`, OSM name "Lawas-Mengalong") is the one OSM feature with status `Operational`, on S29 evidence dated 24 Jan 2026 (Medium).
