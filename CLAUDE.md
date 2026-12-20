# Sabah Grid Atlas — context for Claude Code

## What this project is
A static, dated (Dec 2026) atlas of Sabah's electricity grid, from generation to the 240 V household socket. Two views:
1. **Grid map**: real OpenStreetMap geometry (solid lines) plus schematic/planned links (dashed), with plants, BESS and major substations.
2. **Source-to-Socket explainer**: clickable diagram of generation, step-up, 275/132 kV transmission, main intake substation, 33/11 kV distribution, 415/240 V last mile, and the household DB box.

Audience: curious Sabahans and students. Goal: accurate, educational, portfolio-quality. Hosted free on GitHub Pages from `main` / root. Zero backend, zero build step (plain `index.html`, `app.js`, `styles.css`, Leaflet or MapLibre).

Owner: Sabahan Chemical Engineering graduate (renewable energy major), not a power-systems specialist. Explain engineering reasoning plainly, flag uncertainty specifically, and tell the owner when something they assumed is wrong.

## Hard rules
- **Public sources only**: OSM, ECoS, SESB, SE-RAMP 2040, reputable news. Never add internal single-line diagrams, relay settings, or site/fence-line photos.
- **Never write coordinates from memory.** Match each plant/substation to an OSM feature or a geocoder result. If it cannot be matched, tag it `"Approximate"`.
- Every record in `data/curated_overlays.json` needs: `name`, `type`, `status` (`Operational` | `Planned` | `Under_Construction`), `data_source` (`OSM_Geometry` | `Schematic_Reported` | `Approximate`), `source_url`, `as_of` date.
- Do not label anything `Under_Construction` without a primary or news source saying construction is under way. Default to `Planned`.
- Real OSM geometry is drawn **solid**; schematic, planned or approximate geometry is drawn **dashed**. Never let the two look the same.
- Query OSM by the **Sabah administrative boundary area** (plus a small buffer so the Lawas tie shows). Do not use a lat/lon bounding box; it pulls in Brunei, Sarawak and Kalimantan.
- **Never load raw GeoJSON into context.** Write scripts that print counts and property keys only. Keep `data/osm_sabah_grid.geojson` under about 2 MB (filter to voltage >= 33 kV plus plants and substations, simplify geometry).
- **Verify before using SESB terminology.** PMU / PPU / SSU / P/E are TNB (Peninsular) naming; confirm SESB actually uses them (and what each means) before putting them in the explainer.
- Scope is generation, 275/132 kV, major 66/33 kV corridors and major substations. **Do not** map street-level 11 kV / 415 V poles and **do not** build a live outage scraper. The household journey is a schematic diagram only.
- Separate verified facts from planned or unverified items everywhere (docs, popups, README). If unsure, say so instead of asserting.

## Verified facts so far (re-verify if more than a few months old)
- **Kolopis–Segaliud 275 kV** is two circuits on one corridor. The Sept 2025 storm outage cut both and blacked out much of the east coast. The lesson is common-mode corridor risk, not a single line.
- **Sabah–Sarawak 275 kV interconnection** (Lawas–Mengalong) entered commercial operation 13 Dec 2025, carrying about 30–50 MW.
- **Lahad Datu BESS**: 100 MW / 400 MWh, SESB-procured, built by MSR-Green Energy, inaugurated 12 Dec 2025.
- **ECoS BESS RFP3**: 2 x 100 MW / 200 MWh at Segaliud and Kalumpang. Planned.
- **Sabah Southern Madani Link (SSML)**: about 330 km, 275 kV, Sipitang to Tawau, phased. Treat as `Planned` until a primary source confirms construction. Intermediate waypoints (Tenom, Kalumpang) are unconfirmed.
- **Sepangar Bay**: 100 MW CCGT, Kota Kinabalu.
- Sabah peak load is above roughly 1,000 MW. Any reserve-margin figure needs a cited source.

## Workflow (use /clear between phases to save Claude Pro quota)
1. **Phase 1: OSM data.** Write `scripts/fetch_osm_grid.py` (Overpass, Sabah area query for `power=plant|substation|line|generator`). Save raw output to `data/raw/` (gitignored). Write the filtered file to `data/osm_sabah_grid.geojson`. Print only counts, voltage breakdown and feature coverage. Report how much of the grid is really mapped before going further.
2. **Phase 2: Research.** Write `docs/01_generation_and_backbone.md` and `docs/02_distribution_to_household.md` from verified 2024–2026 sources. Log every source URL with access date in `docs/SOURCES.md`. Use at most 2 parallel subagents; they write to `docs/` and return a short summary only.
3. **Phase 3: Curated overlays.** Build `data/curated_overlays.json` per the rules above.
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
