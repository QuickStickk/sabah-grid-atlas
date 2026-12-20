#!/usr/bin/env python3
"""Validate data/curated_overlays.json against the policy. Run: python3 -I scripts/validate_curated_overlays.py"""
import collections, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
doc = json.loads((ROOT / "data/curated_overlays.json").read_text())
feats = json.loads((ROOT / "data/osm_sabah_grid.geojson").read_text())["features"]
src_txt = (ROOT / "docs/SOURCES.md").read_text()
src_ids = set(re.findall(r"^\| (S\d+) \|", src_txt, re.M))
STATUS = {"Operational", "Under_Construction", "Planned", "Proposed", "Historical", "Unverified"}
DS = {"OSM_Geometry", "Schematic_Reported", "Schematic_Connector", "Approximate"}
REQ = ["id", "name", "type", "layer", "status", "status_basis", "status_as_of", "data_source", "geometry_as_of",
       "evidence_confidence", "coordinate_accuracy_m", "coordinate_note", "source_ids", "source_url", "default_visible"]
err = []
by_ref = collections.Counter(f["properties"]["osm_ref"] for f in feats)
recs = doc["records"]
osm = [r for r in recs if "osm_ref" in r]
supp = [r for r in recs if "osm_ref" not in r]
for r in recs:
    for k in REQ:
        if k not in r: err.append(f"{r.get('id')}: missing {k}")
    if r["status"] not in STATUS: err.append(f"{r['id']}: bad status")
    if r["data_source"] not in DS: err.append(f"{r['id']}: bad data_source")
    if r["layer"] not in doc["layers"]: err.append(f"{r['id']}: unknown layer")
    if r["default_visible"] != doc["layers"][r["layer"]]["default_visible"]: err.append(f"{r['id']}: visibility != layer")
    for s in r["source_ids"]:
        if s not in src_ids: err.append(f"{r['id']}: source {s} not in SOURCES.md")
    if not (r["source_url"] or "").startswith("https://"): err.append(f"{r['id']}: source_url")
    if r["coordinate_accuracy_m"] is not None and not r.get("coordinate_note"): err.append(f"{r['id']}: accuracy w/o note")
    if "geometry" in r and r["geometry"] and "osm_ref" in r: err.append(f"{r['id']}: copies geometry")
    if "osm_ref" in r:
        if by_ref[r["osm_ref"]] != 1: err.append(f"{r['id']}: osm_ref resolves {by_ref[r['osm_ref']]}x")
        if r["geometry_as_of"] != "2026-12-19": err.append(f"{r['id']}: geometry_as_of")
        if r["data_source"] != "OSM_Geometry": err.append(f"{r['id']}: data_source")
        if r["status_as_of"] == r["geometry_as_of"]: err.append(f"{r['id']}: status_as_of conflated with geometry_as_of")
        if r["status"] != "Unverified" and r["osm_ref"] != "way/1573388797": err.append(f"{r['id']}: OSM-only not Unverified")
    if r["status"] == "Under_Construction" and not any(s in r["source_ids"] for s in ("S25", "S06")): err.append(f"{r['id']}: UC without source")
refs = [r["osm_ref"] for r in osm]
if len(refs) != len(set(refs)): err.append("duplicate osm_ref")
if len({r["id"] for r in recs}) != len(recs): err.append("duplicate id")
if any(("geometry" in r and r["geometry"]) for r in osm): err.append("osm record has geometry")
mk = [json.dumps(r["geometry"]) for r in supp if r.get("geometry")]
if len(mk) != len(set(mk)): err.append("duplicate marker")
for r in supp:
    if r["type"] in ("connector",) or (r.get("geometry") and r["geometry"]["type"] != "Point"):
        err.append(f"{r['id']}: non-point supplemental geometry (no connectors expected)")
    if re.search(r"\b\d+\s*km\b.*calculated|waypoint:", json.dumps(r)): err.append(f"{r['id']}: route detail")
cnt = collections.Counter((r["default_visible"]) for r in osm)
print("OSM-derived records:", len(osm), "default", cnt[True], "conditional(off)", cnt[False])
print("Supplemental:", [(r["id"], r["type"], bool(r.get("geometry"))) for r in supp])
print("OSM refs resolving to exactly one feature:", sum(by_ref[x] == 1 for x in refs), "/", len(refs))
print("Inventory-only (no record):", len(feats) - len(osm), "of", len(feats))
print("status:", dict(collections.Counter(r["status"] for r in recs)))
print("layers:", dict(collections.Counter(r["layer"] for r in recs)))
print("source ids used:", sorted({s for r in recs for s in r["source_ids"]}))
print("total records:", len(recs))
print("ERRORS:", len(err)); [print(" ", e) for e in err[:30]]
sys.exit(1 if err else 0)
