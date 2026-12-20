# Sabah Grid Atlas — context for Claude Code

## What this project is
A static, dated (Dec 2026) atlas of Sabah's electricity grid, from generation to the household socket (nominal 230 V single-phase / 400 V three-phase). Two views:
1. **Grid map**: real OpenStreetMap geometry (solid lines) plus schematic/planned links (dashed), with plants, BESS and major substations.
2. **Source-to-Socket explainer**: clickable diagram of generation, step-up, 275/132 kV transmission, main intake substation, 33/11 kV distribution, 400/230 V last mile, and the household DB box.

Audience: curious Sabahans and students. Goal: accurate, educational, portfolio-quality. Hosted free on GitHub Pages from `main` / root. Zero backend, zero build step (plain `index.html`, `app.js`, `styles.css`, Leaflet or MapLibre).

Owner: Sabahan Chemical Engineering graduate (renewable energy major), not a power-systems specialist. Explain engineering reasoning plainly, flag uncertainty specifically, and tell the owner when something they assumed is wrong.

## Hard rules
- **Public sources only**: OSM, ECoS, SESB, SE-RAMP 2040, reputable news. Never add internal single-line diagrams, relay settings, or site/fence-line photos.
- **Never write coordinates from memory.** Match each plant/substation to an OSM feature or a geocoder result. If it cannot be matched, tag it `"Approximate"`.
- Every record in `data/curated_overlays.json` needs: `id`, `name`, `type`, `layer`, `default_visible` (boolean), `status` (`Operational` | `Under_Construction` | `Planned` | `Proposed` | `Historical` | `Unverified`), `status_basis`, `status_as_of`, `data_source` (`OSM_Geometry` | `Schematic_Reported` | `Schematic_Connector` | `Approximate`), `geometry_as_of`, `evidence_confidence`, `coordinate_accuracy_m` (nullable), `coordinate_note`, `source_ids` (array of `docs/SOURCES.md` S-ids) and `source_url`; OSM-derived records also carry `osm_ref` and never copy geometry. `status_as_of` is the date of the status evidence (`YYYY-MM-DD`, `YYYY/YYYY` when the source gives only a year, or `null` when there is none); `geometry_as_of` is the date of the geometry (OSM records: PBF snapshot 2026-12-19). Never use one `as_of` for both and never invent a day or month a source does not give. `Schematic_Connector` is for straight illustrative SSML links only (visual connectors, not reported alignments; label "Visual connector — not a route alignment."). Use numeric `coordinate_accuracy_m` only for a defensible measurement, never from a geocoder bounding box. Full policy: `docs/06-overlay-inclusion-policy.md`; build/validate with `scripts/build_curated_overlays.py` and `scripts/validate_curated_overlays.py`.
- Status rules: OSM-only features (including all 66 kV) are `Unverified`. Do not use `Operational` for a plant matched only to dated SE-RAMP evidence; use `Unverified` with `status_basis` naming the evidence year. Do not use `Historical` merely because evidence is old.
- Do not label anything `Under_Construction` without a primary or news source saying construction is under way. Default to `Planned`.
- Real OSM geometry is drawn **solid**; schematic, planned or approximate geometry is drawn **dashed**. Never let the two look the same.
- Query OSM by the **Sabah administrative boundary area** (plus a small buffer so the Lawas tie shows). Do not use a lat/lon bounding box; it pulls in Brunei, Sarawak and Kalimantan.
- **Never load raw GeoJSON into context.** Write scripts that print counts and property keys only. Keep `data/osm_sabah_grid.geojson` under about 2 MB (filter to voltage >= 33 kV plus plants and substations, simplify geometry).
- **SESB terminology.** PMU (Pencawang Masuk Utama), PPU (Pencawang Pembahagian Utama), PE (Pencawang Elektrik) and PP (Pencawang Pembahagian) are used in SE-RAMP 2040's glossary, so they are not exclusively TNB/Peninsular terms; the glossary gives no voltage ranges. **SSU** has no evidence for Sabah (0 matches in SE-RAMP); do not use it without SESB evidence.
- Scope is generation, the 275/132 kV backbone, 66 kV assets (at or above SESB's 66 kV transmission threshold) and major substations. The ECoS Sabah Distribution Code defines SESB's Transmission System as **66 kV and above** and the Distribution System as below 66 kV (33 kV, 11 kV, 230 V, 400 V), so 66 kV stays in scope, but OSM 66 kV features are individually unverified until a utility source confirms them. Do not infer asset ownership or role from voltage alone. **Do not** map street-level 11 kV / 400 V poles and **do not** build a live outage scraper. The household journey is a schematic diagram only.
- Separate verified facts from planned or unverified items everywhere (docs, popups, README). If unsure, say so instead of asserting.
- Keep five concepts distinct: **operational status** (Operational / Under construction / Planned / Proposed / Historical / Unverified), **project status**, **geometry provenance** (OSM / schematic / approximate), **evidence confidence** and **coordinate accuracy**.
- Every new claim records source URL, publisher, publication date, access date, page/section and whether the source was read in full or as an excerpt (`docs/SOURCES.md`). Do not call a claim independently verified if it rests on a news excerpt or an inferred OSM tag.

## Verified facts so far (re-verify if more than a few months old; details and evidence in `docs/SOURCES.md`)
- **Supply standard**: nominal 230 V single-phase / 400 V three-phase, permitted variation +10% / -6%, frequency 50 Hz +/-1% (ECoS Sabah Distribution Code s5.4.3-5.4.4, and ST guidance). 240 V / 415 V were nominal until 31 Dec 2007 and 230/400 V apply from 1 Jan 2008: **owner-supplied; the dated source is not yet retrieved** (gap G12).
- **Regulator**: ECoS regulates electricity supply in Sabah from 3 Jan 2024. Suruhanjaya Tenaga retains regulatory oversight in W.P. Labuan (ST Annual Report 2024, printed p.122, section "SB and GSO Guidelines in Sabah and Labuan", read directly; the owner cited p.121; also consistent with an ST newsletter excerpt). The legislative or gazette instrument is unverified (G05).
- **Transmission definition**: 66 kV and above (ECoS Sabah Distribution Code s1.2.1, printed p.12); distribution is below 66 kV (s1.2.2), though another distributor may operate a distribution system at 132 kV and below, so voltage alone does not show ownership or role.
- **Kolopis-Segaliud 275 kV** is two circuits on one corridor. The Sept 2025 outage cut both and blacked out much of the east coast; The Star reports a landslide in Penampang brought down the tower (news description, **not a confirmed SESB technical finding**; do not say "storm"). The lesson is common-mode corridor risk, not a single line.
- **Nov 2026 Ranau tower collapse** is a **separate event** from Sept 2025: tower T313 beside Sungai Liwagu collapsed on 26 Nov 2026 after erosion and heavy rain (SESB's account), severing two circuits and cutting eight east-coast districts (about 150,000 consumers; SESB's own figure was 153,599). SESB reconnected one of the two circuits after 86 hours (The Star, 29-30 Nov 2026).
- **Sabah-Sarawak 275 kV interconnection** (Lawas-Mengalong): power exchange began 13 Dec 2025, up to 50 MW as reported on 24 Jan 2026, not necessarily the current limit; flow is Sarawak to Sabah, two-way flow a potential future capability (Sarawak Energy release dated 24 Jan 2026, full text read by the owner). The 326 km / 881-tower figure is the whole regional grid expansion, not the line length. The Sarawak minister's winding-up speech of 13 May 2024 (printed p.16 para 51, read directly by ChatGPT via web browser, not independently retrieved by Claude Code) says Lawas-Mengalong is a 275 kV, 34 km line, and an indexed excerpt of a Sarawak Energy release agrees; SE-RAMP's design says 31 km. The discrepancy is unresolved. Its Q4 2024 operating date was only a forecast.
- **Lahad Datu BESS**: 100 MW / 400 MWh, operational since August 2025 (TNB Sustainability Statement 2025, printed p.89, read directly); officially launched Dec 2025.
- **ECoS BESS RFP3**: 2 x 100 MW / 200 MWh at Segaliud and Kalumpang. Planned; not re-verified.
- **Sabah Southern Madani Link (SSML)**, 275 kV, about 330 km. Phase 1A: Mengalong-Upper Padas, about 60 km, project/loan commencement reported as September 2025, target September 2028 (news; Under construction); physical installation start is unconfirmed and one excerpt says July 2026, so give no precise start date. Phase 1B: Upper Padas-Tawau, about 270 km, funding pending as reported 30 Nov 2026 (remarks by Armizan; Planned). Do not invent an alignment or waypoints; older reports differ.
- **Sepangar Bay**: 100 MW CCGT, Kota Kinabalu.
- Sabah peak load is above roughly 1,000 MW. Any reserve-margin figure needs a cited source.

## Workflow (use /clear between phases to save Claude Pro quota)
1. **Phase 1: OSM data. DONE.** `scripts/fetch_osm_grid.py` extracts from a Geofabrik PBF (Overpass was not used for the final data) using the Sabah administrative boundary, with an accepted boundary exception recorded in `data/extraction_report.json`. Outputs: `data/osm_sabah_grid.geojson`, extraction report; the PBF and `data/raw/` are not committed. Status: boundary coverage COMPLETE_WITH_ACCEPTED_EXCEPTION, PBF integrity UNVERIFIED, OSM mapping completeness UNKNOWN. See `docs/boundary_gap_investigation.md`.
2. **Phase 2: Research. DONE (documentation pass applied).** `docs/00-research-gaps.md`, `docs/01-governance-and-operations.md`, `docs/02-electricity-generation.md`, `docs/03-transmission-network.md`, `docs/04-distribution-network.md`, `docs/05-source-to-socket.md`, the claim register `docs/SOURCES.md` and the generated `docs/feature_ledger.md` (`scripts/build_feature_ledger.py`). Open items are in `docs/00-research-gaps.md`.
3. **Phase 3: Curated overlays. DONE (data only).** `data/curated_overlays.json` (209 records) per `docs/06-overlay-inclusion-policy.md`; geocoder log in `data/geocoding_log.json`. The Lahad Datu BESS point and SSML Upper Padas/connectors are omitted because geocoding found no defensible location.
4. **Phase 4: Site.** `index.html`, `app.js`, `styles.css`: layer toggles, search, legend, side drawer, the explainer tab, the visible disclaimer banner and the OSM attribution footer. Serve with `python -m http.server 8000` and check for console and fetch errors.
5. **Phase 5: Polish and ship.** README screenshots, Pages check, dated "2026 snapshot" label.

Check the work before calling anything done: facts against sources, JSON against the schema, the site actually loaded in a browser.

## Licensing
- Code, docs and diagrams: **MIT** (`LICENSE`).
- `data/osm_sabah_grid.geojson` and any OSM-derived data: **ODbL 1.0** (`DATA_LICENSE.md`). Keep "© OpenStreetMap contributors" visible in the map footer and the README.

## Required disclaimer (site banner + README)
"Educational visualization compiled from public ECoS/SESB reports and OpenStreetMap. Not official SESB engineering or survey GIS."

## Git conventions
Small commits with clear messages. Do not commit `data/raw/` or secrets. Commit order: scaffolding, OSM script and data, research docs, curated overlays, site.
