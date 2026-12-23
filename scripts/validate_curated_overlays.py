#!/usr/bin/env python3
"""Validate data/curated_overlays.json against the policy. Run: python3 -I scripts/validate_curated_overlays.py"""
import collections, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
doc = json.loads((ROOT / "data/curated_overlays.json").read_text(encoding="utf-8"))
feats = json.loads((ROOT / "data/osm_sabah_grid.geojson").read_text(encoding="utf-8"))["features"]
src_txt = (ROOT / "docs/SOURCES.md").read_text(encoding="utf-8")
src_ids = set(re.findall(r"^\| (S\d+) \|", src_txt, re.M))
STATUS = {"Operational", "Under_Construction", "Planned", "Proposed", "Historical", "Unverified"}
DS = {"OSM_Geometry", "Schematic_Reported", "Schematic_Connector", "Approximate"}
REQ = ["id", "name", "type", "layer", "status", "status_basis", "status_as_of", "data_source", "geometry_as_of",
       "evidence_confidence", "coordinate_accuracy_m", "coordinate_note", "source_ids", "source_url", "default_visible"]
err = []
EXPECT_LAYERS = {"plants_se_ramp_listed": 10, "substations_hv": 35, "lines_275kv": 14, "lines_132kv": 95,
    "interconnection_sabah_sarawak": 1, "plants_unmatched_gas": 2, "plants_small_solar_unverified": 14,
    "substations_66kv": 3, "substations_ppu_named": 9, "substations_tag_conflict": 2, "lines_66kv": 7,
    "context_buffer_lines": 12, "network_labuan": 2, "projects_ssml": 3}
DATE = re.compile(r"^(\d{4}-\d{2}-\d{2}|\d{4}/\d{4})$")
by_ref = collections.Counter(f["properties"]["osm_ref"] for f in feats)
recs = doc["records"]
osm = [r for r in recs if "osm_ref" in r]
supp = [r for r in recs if "osm_ref" not in r]
for r in recs:
    for k in REQ:
        if k not in r: err.append(f"{r.get('id')}: missing {k}")
if err:
    sys.exit("\n".join(err))
for r in recs:
    if r["status"] not in STATUS: err.append(f"{r['id']}: bad status")
    if r["data_source"] not in DS: err.append(f"{r['id']}: bad data_source")
    if r["layer"] not in doc["layers"]: err.append(f"{r['id']}: unknown layer")
    elif r["default_visible"] != doc["layers"][r["layer"]]["default_visible"]: err.append(f"{r['id']}: visibility != layer")
    if type(r["default_visible"]) is not bool: err.append(f"{r['id']}: visibility must be boolean")
    if not isinstance(r["status_basis"], str) or not r["status_basis"].strip():
        err.append(f"{r['id']}: missing evidence basis")
    if r["evidence_confidence"] not in ("Low", "Medium", "High"):
        err.append(f"{r['id']}: bad confidence")
    if not isinstance(r["source_ids"], list) or not r["source_ids"] or not all(isinstance(s, str) for s in r["source_ids"]):
        err.append(f"{r['id']}: expected nonempty list of source IDs")
        continue
    if r["layer"] == "plants_unmatched_gas" and (
            r["status_as_of"] != "2022/2023" or not {"S44", "S45"}.issubset(r["source_ids"])):
        err.append(f"{r['id']}: missing Powertron identity evidence")
    if "capacity" in r:
        c = r["capacity"]
        if (not isinstance(c, dict) or r["type"] != "power_plant" or c.get("year") != 2022 or c.get("source_id") != "S44"
                or "S44" not in r["source_ids"] or any(type(c.get(k)) not in (float, int) or c[k] <= 0
                                                       for k in ("installed_mw", "dependable_mw"))):
            err.append(f"{r['id']}: bad historical capacity")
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
    if r["status"] == "Under_Construction" and not any(s in r["source_ids"] for s in ("S46", "S06")): err.append(f"{r['id']}: UC without source")
refs = [r["osm_ref"] for r in osm]
if "relation/16204619" in refs: err.append("Powertron group cannot be counted as a plant")
if len(refs) != len(set(refs)): err.append("duplicate osm_ref")
if len({r["id"] for r in recs}) != len(recs): err.append("duplicate id")
if any(("geometry" in r and r["geometry"]) for r in osm): err.append("osm record has geometry")
mk = [json.dumps(r["geometry"]) for r in supp if r.get("geometry")]
if len(mk) != len(set(mk)): err.append("duplicate marker")
for r in supp:
    if r["type"] in ("connector",) or (r.get("geometry") and r["geometry"]["type"] != "Point"):
        err.append(f"{r['id']}: non-point supplemental geometry (no connectors expected)")
    if re.search(r"\b\d+\s*km\b.*calculated|waypoint:", json.dumps(r)): err.append(f"{r['id']}: route detail")
import datetime
def okdate(v):
    if v is None: return True
    if not isinstance(v, str) or not DATE.match(v): return False
    if "/" in v: a, b = map(int, v.split("/")); return b == a + 1
    try: datetime.date.fromisoformat(v); return True
    except ValueError: return False
for r in recs:
    for k in ("status_as_of", "geometry_as_of"):
        if not okdate(r[k]): err.append(f"{r['id']}: bad {k} {r[k]!r}")
ids = {r["id"] for r in recs}
for r in supp:
    ep = r.get("endpoints") or {}
    if ep.get("end_record_id") and ep["end_record_id"] not in ids: err.append(f"{r['id']}: endpoint record unresolved")
    for k in ("start_osm_ref", "end_osm_ref"):
        if ep.get(k) and by_ref[ep[k]] != 1: err.append(f"{r['id']}: {k} unresolved")
    if r["layer"] != "projects_ssml" or r["default_visible"]: err.append(f"{r['id']}: supplemental must be in off-by-default projects layer")
if len(recs) != 209: err.append(f"total records {len(recs)} != 209")
if len(osm) != 206 or len(supp) != 3: err.append("osm/supp split wrong")
if sum(r["default_visible"] for r in recs) != 155: err.append("default-visible != 155")
if sum(not r["default_visible"] for r in osm) != 51: err.append("conditional OSM != 51")
if len(feats) - len(osm) != 84: err.append("inventory-only != 84")
lc = collections.Counter(r["layer"] for r in recs)
if dict(lc) != EXPECT_LAYERS: err.append(f"layer counts differ: {dict(lc)}")
if set(doc["layers"]) != set(EXPECT_LAYERS): err.append("layer definitions differ")
ex = [r["id"] for r in osm if r["status"] != "Unverified"]
if ex != ["osm-way-1573388797"]: err.append(f"unexpected non-Unverified OSM records: {ex}")
else:
    t = next(r for r in osm if r["osm_ref"] == "way/1573388797")
    if (t["status"] != "Operational" or t["status_as_of"] != "2026-01-24"
            or t["evidence_confidence"] != "Medium" or "S29" not in (t["source_ids"] or [])):
        err.append("tie exception wrong")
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
