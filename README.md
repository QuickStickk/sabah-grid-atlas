# Sabah Grid Atlas

Interactive map and source-to-socket explainer of Sabah's electricity grid, from power plants to the household socket (nominal 230 V single-phase / 400 V three-phase). Built from OpenStreetMap and public ECoS/SESB reports. A dated static snapshot (December 2026).

> **Disclaimer:** Educational visualization compiled from public ECoS/SESB reports and OpenStreetMap. Not official SESB engineering or survey GIS.

## Status
Work in progress. Planned contents:

- **Grid map**: power plants, major substations, and 275 kV / 132 kV lines, mostly OpenStreetMap-mapped and unverified as utility assets. Solid lines are OpenStreetMap geometry; approximate markers are drawn differently. The Lahad Datu BESS is documented but has no map point (no defensible location found).
- **Source-to-Socket explainer**: clickable diagram of generation, step-up, transmission, substations, distribution and the household distribution board.
- **Research notes** in [`docs/`](docs/), with every source listed in [`docs/SOURCES.md`](docs/SOURCES.md).

## Scope
In: generation, 275/132 kV backbone, 66 kV assets (OSM-derived and individually unverified), major substations. Per the ECoS Sabah Distribution Code, 66 kV and above is transmission; 33 kV and 11 kV are distribution.
Out: street-level 11 kV / 400 V mapping and live outage data. The household journey is shown as a schematic only.

## Data and licensing
- Code, docs and diagrams: [MIT](LICENSE).
- OpenStreetMap-derived data (`data/osm_sabah_grid.geojson`): [ODbL 1.0](DATA_LICENSE.md). © OpenStreetMap contributors.

## Run locally
```bash
python -m http.server 8000
# open http://localhost:8000
```

## Built with
Leaflet or MapLibre GL JS, plain HTML/CSS/JS, and Claude Code.
