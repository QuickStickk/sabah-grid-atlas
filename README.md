# Sabah Grid Atlas

An interactive map and a "source to socket" explainer of Sabah's electricity grid, from power plants to the household socket (nominal 230 V single-phase / 400 V three-phase). It is a dated static snapshot (December 2026) built from OpenStreetMap and public ECoS/SESB reports, for curious Sabahans and students.

**Live site: https://quickstickk.github.io/sabah-grid-atlas/**

> **Disclaimer:** Educational visualization compiled from public ECoS/SESB reports and OpenStreetMap. Not official SESB engineering or survey GIS.

## The two views

- **Grid Map.** Plants, substations and 132/275 kV lines drawn from OpenStreetMap geometry (always solid lines). Layer toggles, search by name, and a details panel for every feature showing its status, geometry provenance, evidence confidence, coordinate note and sources. Each feature has a link such as `#feature=osm-way-1573388797`.
- **Source to Socket.** A clickable, explicitly schematic diagram of the chain from generation through step-up, 275/132 kV transmission, main intake substations, 33/11 kV distribution and the 400/230 V last mile to the household supply. Each stage says what the sources document and what is not verified. It is not a surveyed route.

## What the data is, and how far to trust it

The map keeps three kinds of information apart. A feature's operational status, the origin of its geometry and the strength of its evidence are shown separately and never merged.

| Kind | What it is | Examples here |
|---|---|---|
| **Source-backed fact** | A claim with a cited public source and date | Lawas-Mengalong 275 kV interconnection: power exchange began 13 Dec 2025 (Sarawak Energy release, 24 Jan 2026); Lahad Datu BESS 100 MW / 400 MWh operational since August 2025 (TNB, documented but **not** on the map, see below); SSML project status (news reports) |
| **Historically evidenced match** | A name match to dated SE-RAMP listings or ST and Ranhill records | 10 default plants and two optional Powertron sites. Shown as `Unverified` because that evidence is dated and name-level |
| **OSM-mapped candidate** | Geometry mapped by OpenStreetMap contributors. No utility source confirms its status, ownership or role | 144 default-visible lines and substations, plus 49 optional candidates |

Counts: 290 OSM features were extracted. 155 curated records are visible by default (10 SE-RAMP plant matches, the Lawas-Mengalong tie, 144 OSM-mapped candidates). 51 more are off by default (66 kV, regional context, Labuan, two historical Powertron matches, small solar and others). 84 are inventory-only and have no record. Three project records (SSML Phase 1A and 1B, and a Tawau town-centre marker) sit in an off-by-default Projects layer.

The optional Powertron sites are historical name matches from ST and Ranhill (2022–23). Their parent OSM relation groups both sites and adds no capacity. Eight plant drawers distinguish installed and dependable MW using ST’s 2022 statistics. The explainer also covers the 2008 voltage change, planned storage and reported project progress.

The full rules are in [`docs/06-overlay-inclusion-policy.md`](docs/06-overlay-inclusion-policy.md), and every claim is traced in [`docs/SOURCES.md`](docs/SOURCES.md). Open questions are in [`docs/00-research-gaps.md`](docs/00-research-gaps.md).

## Limitations

- **Not official.** It is not SESB engineering or survey GIS. Do not use it for planning, design, safety or work near live equipment.
- **Not live.** It is a snapshot. There is no live dashboard and no outage data, and it does not update itself.
- **OSM completeness is unknown.** The Geofabrik extract is dated 19 December 2026. Its MD5 matched the one Geofabrik publishes (checked 22 December 2026), which confirms the file, not what is mapped in it, and a feature that is missing may simply be unmapped.
- **Mapped is not verified.** A feature on the map is not proof that it exists, is energised or belongs to SESB. 66 kV features are OSM tags only.
- **No Lahad Datu BESS point.** The BESS is documented, but no defensible location was found, so it is not drawn.
- **No SSML route.** Only project information is shown. No alignment, connector or Upper Padas marker is drawn, because none could be located defensibly.
- **Scope.** Generation, the 275/132 kV backbone, 66 kV assets and major substations. No street-level 11 kV / 400 V mapping.

## The 2026 snapshot

- **OSM geometry:** 19 December 2026 (Geofabrik extract).
- **Supporting evidence** has its own source-specific dates, shown on each feature (for example SE-RAMP 2040 data from 2021/22, a Sarawak Energy release of 24 January 2026, SSML news up to 30 November 2026).
- The 19 December date applies to the map geometry only. It does not mean any asset's status was independently verified that day.

## Screenshots

| Grid Map (desktop) | Grid Map (mobile) |
|---|---|
| ![Grid Map on a desktop screen with real OpenStreetMap tiles](docs/screenshots/grid-map-desktop.png) | ![Grid Map on a 375 px mobile screen](docs/screenshots/grid-map-mobile.png) |

| Source to Socket (desktop) | Source to Socket (mobile) |
|---|---|
| ![Source to Socket explainer on desktop](docs/screenshots/source-to-socket-desktop.png) | ![Source to Socket explainer on mobile](docs/screenshots/source-to-socket-mobile.png) |

These screenshots predate the mobile navigation and evidence updates. They were captured on 22 December 2026 in a headless browser with real OpenStreetMap tiles loaded (HTTP 200 for all requested tiles).

## Run locally

```bash
python -m http.server 8000
# open http://localhost:8000
```

Plain HTML, CSS and JavaScript with no build step and no backend. It uses vendored [Leaflet](https://leafletjs.com/) 1.9.4 (`vendor/leaflet/`, BSD-2-Clause). All paths are relative, so it also works from a sub-path such as a GitHub Pages project site. It is published on GitHub Pages from `main` (root) at https://quickstickk.github.io/sabah-grid-atlas/; CI (`.github/workflows/ci.yml`) only tests and never deploys. The basemap is the standard OpenStreetMap tile service, requested only while someone views the map; the provider is set in one constant (`TILES` in `app.js`).

## Browser tests

`tests/browser_checks.js` is an optional developer check, not part of the site: the site has no build step and no runtime dependency. The tested versions are **Node.js 22.23.5** and **Playwright 1.63.0**; other versions are untested. Install Playwright outside the repo (no `package.json` is added), then the matching Chromium with the globally installed `playwright` command:

```bash
npm install -g playwright@1.63.0
playwright install chromium
```

Start a local server from the repo root, then run the checks in a second terminal (the script runs at 1280 px and 375 px widths and writes screenshots to the optional second argument, prints a `SUMMARY: N passed, M failed` line, and exits 0 only if every check passed, otherwise 1):

```bash
python3 -m http.server 8000
```

```bash
NODE_PATH=$(npm root -g) node tests/browser_checks.js http://localhost:8000/ /tmp/atlas-shots
```

**Windows PowerShell** equivalent (same global Playwright install, so no `package.json` is needed on either system; `npm install -g playwright@1.63.0` and `playwright install chromium` are the same commands). Terminal 1:

```powershell
py -m http.server 8000
```

Terminal 2:

```powershell
$env:NODE_PATH = (npm root -g)
node tests/browser_checks.js http://localhost:8000/ "$env:TEMP\atlas-shots"
```

The Bash and PowerShell examples share the one global Playwright installation; `NODE_PATH` only tells Node where to find it.

These automated tests **stub the OpenStreetMap tiles** with a flat grey image so they never hit the tile servers. They do **not** replace the separate real-tile test (a manual or one-off check that real OSM tiles load, with attribution visible, which was run once for the Phase 5 screenshots).

## Data and licensing

- Code, documentation and diagrams: [MIT](LICENSE). Vendored Leaflet keeps its own licence (`vendor/leaflet/LICENSE`).
- OpenStreetMap-derived data (`data/osm_sabah_grid.geojson` and the OSM-derived parts of `data/curated_overlays.json`): [ODbL 1.0](DATA_LICENSE.md). © OpenStreetMap contributors.
- Regenerate or check the curated data with `python3 -I scripts/build_curated_overlays.py` and `python3 -I scripts/validate_curated_overlays.py`. Per-plant evidence is edited in `data/evidence_registry.json`.

## Rebuilding the OSM snapshot

`scripts/fetch_osm_grid.py --download` fetches Geofabrik's `-latest` file, which changes daily. The committed data comes from the dated 19 December 2026 file (Geofabrik may not keep it indefinitely):

```bash
python scripts/fetch_osm_grid.py --download \
  --pbf-url https://download.geofabrik.de/asia/malaysia-singapore-brunei-261219.osm.pbf \
  --pbf data/raw/malaysia-singapore-brunei-261219.osm.pbf \
  --expected-sha256 b3e1ac357f244b9e90b59fbb63886bd958233bd6b747b3ae3d6a45bcffbcb753 \
  --accepted-absent-boundary-ways 1120240919,1120240920
```

The script refuses to overwrite the committed data from a PBF with a different SHA-256 unless you pass `--replace-snapshot`. A rebuild also rewrites timestamps, performance figures and the integrity record, so review the diff before committing it.

## Built with

Leaflet 1.9.4, plain HTML/CSS/JS, OpenStreetMap data, and Claude Code.
