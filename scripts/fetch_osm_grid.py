#!/usr/bin/env python3
"""Phase 1: extract Sabah + W.P. Labuan power-grid features from OpenStreetMap.

Data sources (same filtering / clipping / reporting for both):
  --source pbf       (default) local Geofabrik Malaysia-Singapore-Brunei extract, read
                     with pyosmium. Use --download to fetch it into data/raw/ (gitignored).
  --source overpass  live Overpass API (kept, but untested against a working server).

Scope: Sabah (ISO3166-2 MY-12) and W.P. Labuan (MY-15) admin_level=4 boundaries, each
resolved explicitly, plus a 5 km buffer. SEPARATELY, a >=132 kV way that physically crosses
from Sabah into Sarawak (MY-13) keeps its Sarawak part up to 40 km from the Sabah-Sarawak
shared border (or, with --tie-way-ids, only the pinned corridor ways do). That zone is
clipped to Sarawak's own polygon, so it can never include Brunei, Kalimantan or anything
around Labuan. It is cross-border CONTEXT only: those networks are NOT mapped.

Gaps are never silent: ways with unresolved node locations are skipped and counted, missing
relation member ways are counted, boundary gaps abort the run, and the final report states
INCOMPLETE vs NO_GAPS_DETECTED_IN_EXTRACT. Downloads go to .part, are MD5-checked against
Geofabrik's sidecar, and are marked UNVERIFIED if that sidecar cannot be fetched.

Requires: Python 3.9+, shapely, osmium (pyosmium). Everything else is stdlib.
Usage:    python3 scripts/fetch_osm_grid.py [--download] [--pbf PATH]
Data (c) OpenStreetMap contributors, ODbL 1.0.

All lengths are MAPPED WAY-KILOMETRES (geographic length of OSM ways), not
circuit-kilometres, and describe what OSM contains, not what physically exists.
Voltages are as TAGGED in OSM; nothing here verifies them against SESB/ECoS.
"""
import argparse
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import shapely
from shapely import make_valid
from shapely.geometry import LineString, MultiLineString, Point, Polygon, mapping
from shapely.ops import linemerge, polygonize_full, unary_union

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "osm_sabah_grid.geojson"
PBF_URL = "https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf"
DEFAULT_PBF = RAW_DIR / "malaysia-singapore-brunei-latest.osm.pbf"
OVERPASS_DEFAULT = "https://overpass.private.coffee/api/interpreter"
USER_AGENT = "sabah-grid-atlas/0.1 (educational static atlas; sequential requests)"

KM_PER_DEG = 111.32
BUFFER_KM = 5.0        # general buffer around Sabah+Labuan
TIE_BUFFER_KM = 40.0   # extended clip for >= TIE_KV ways that touch the general buffer
TIE_KV = 132.0
MIN_KV = 33.0
SIMPLIFY_DEG = 0.0003  # ~30 m
MIN_GEN_MW = 1.0
SLIVER_KM = 0.05
BORDER_TOL_DEG = 0.001   # ~110 m: how close two admin boundaries must be to count as shared

# Degree-space buffers: within ~1% of the stated km at Sabah's latitudes (4-7 N).
BUFFER_DEG = BUFFER_KM / KM_PER_DEG
TIE_BUFFER_DEG = TIE_BUFFER_KM / KM_PER_DEG

# Study regions. Selection prefers the ISO3166-2 tag, falls back to name. Exactly one
# relation must match each region or the run aborts (never guess).
REGIONS = {
    "sabah": {"iso": "MY-12", "names": {"Sabah"}},
    "labuan": {"iso": "MY-15", "names": {"Labuan", "Wilayah Persekutuan Labuan",
                                         "W.P. Labuan", "Federal Territory of Labuan"}},
}
# Context-only regions: used to say WHERE cross-border tie geometry may be kept. Never
# part of the study area and never mapped. Sarawak is the only one: the Lawas tie runs
# Sabah -> Sarawak, so Brunei and Kalimantan are deliberately NOT context regions.
CONTEXT_REGIONS = {"sarawak": {"iso": "MY-13", "names": {"Sarawak"}}}
POWER_VALUES = {"plant", "substation", "generator", "line", "cable"}


def region_of(tags):
    """Region key if these tags describe a study or context admin_level=4 boundary."""
    if tags.get("boundary") != "administrative" or tags.get("admin_level") != "4":
        return None, None
    allr = {**REGIONS, **CONTEXT_REGIONS}
    for key, r in allr.items():
        if tags.get("ISO3166-2") == r["iso"]:
            return key, "iso"
    for key, r in allr.items():
        if tags.get("name") in r["names"] or tags.get("name:en") in r["names"]:
            return key, "name"
    return None, None


def choose_region_relations(candidates):
    """candidates: list of (region, how, rel_id). Exactly one relation per study region
    (else abort). A context region (Sarawak) is optional: if absent, tie context is
    disabled with a warning; if ambiguous, abort."""
    out = {}
    for key in list(REGIONS) + list(CONTEXT_REGIONS):
        c = [x for x in candidates if x[0] == key]
        iso = [x for x in c if x[1] == "iso"]
        pick = iso if iso else c
        if key in CONTEXT_REGIONS and not pick:
            print(f"WARNING: context region '{key}' not found; Sabah-Sarawak tie context disabled")
            continue
        if len(pick) != 1:
            raise SystemExit(f"region '{key}': expected exactly 1 boundary relation, "
                             f"found {[x[2] for x in pick]}")
        out[key] = (pick[0][2], pick[0][1])
    return out


# ============================ tag parsing ============================
def parse_voltage_parts(raw):
    """(all kV, explicit-unit kV, unit_ambiguous, partly_unparsed). 'explicit' means the
    value is >= 1000 (volts) or carries a unit; a bare number < 1000 is ambiguous."""
    if not raw:
        return [], [], False, False
    allv, explicit, ambiguous, unparsed = [], [], False, False
    for part in re.split(r"[;,]", str(raw)):
        m = re.fullmatch(r"([\d.]+)\s*(kv|v)?", part.strip().lower())
        if not m:
            unparsed = True
            continue
        x, unit = float(m.group(1)), m.group(2)
        if unit == "kv":
            kv, ex = x, True
        elif unit == "v" or x >= 1000:
            kv, ex = x / 1000.0, True
        else:
            kv, ex, ambiguous = x, False, True
        allv.append(kv)
        if ex:
            explicit.append(kv)
    return sorted(set(allv)), sorted(set(explicit)), ambiguous, unparsed


def parse_voltages(raw):
    """All voltages in kV, '132000;275000' -> [132.0, 275.0]; plus (ambiguous, unparsed) flags."""
    allv, _, amb, unp = parse_voltage_parts(raw)
    return allv, amb, unp


def voltage_props(raw):
    """The gate/max voltage uses EXPLICIT values when any exist, so a stray bare number
    such as the '433' in '11000;433' (almost certainly volts) cannot promote a 11 kV
    distribution substation to '433 kV'. With no explicit value, the ambiguous max is
    used and flagged (voltage_max_basis='ambiguous_only')."""
    allv, explicit, amb, unp = parse_voltage_parts(raw)
    vmax = max(explicit) if explicit else (max(allv) if allv else None)
    return allv, {"voltage_raw": raw, "voltages_kv": allv, "voltage_max_kv": vmax,
                  "voltage_max_basis": "explicit" if explicit else ("ambiguous_only" if allv else None),
                  "voltage_unit_ambiguous": amb, "voltage_partly_unparsed": unp,
                  # True only when every listed voltage had an explicit/unambiguous unit.
                  # Still "as tagged in OSM", never verified against a utility source.
                  "voltage_tag_clean": bool(allv) and not amb and not unp}


def parse_output_mw(raw):
    """(MW or None, status) status in ok|unit_missing|unparsed|absent. A bare number is
    NOT converted: OSM's default unit is W but mappers often mean MW."""
    if not raw:
        return None, "absent"
    m = re.fullmatch(r"\s*([\d.]+)\s*(gwp?|mwp?|kwp?|wp?)?\s*", str(raw).lower())
    if not m:
        return None, "unparsed"
    if not m.group(2):
        return None, "unit_missing"
    u = m.group(2).rstrip("p")   # 'MWp' (peak) treated as MW; peak vs nameplate AC is not distinguished
    return float(m.group(1)) * {"gw": 1000, "mw": 1, "kw": 1e-3, "w": 1e-6}[u], "ok"


def bare_number(raw):
    m = re.fullmatch(r"\s*([\d.]+)\s*", str(raw or ""))
    return float(m.group(1)) if m else None


def source_of(tags):
    """plant:source, else generator:source; 'unknown' only if neither exists."""
    for key in ("plant:source", "generator:source"):
        if tags.get(key):
            return tags[key], key
    return "unknown", None


KEEP_TAGS = ["name", "name:en", "operator", "power", "circuits", "cables", "frequency",
             "location", "plant:source", "plant:method", "plant:output:electricity",
             "generator:source", "generator:method", "generator:output:electricity",
             "substation", "ref", "start_date", "construction", "proposed", "wikidata"]


def slim(tags):
    return {k: tags[k] for k in KEEP_TAGS if k in tags}


# ============================ geometry ============================
def hav_km(a, b):
    (lo1, la1), (lo2, la2) = a, b
    p = math.pi / 180
    h = (math.sin((la2 - la1) * p / 2) ** 2
         + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def line_parts(g):
    """Every non-degenerate LineString inside any shapely geometry (LineString,
    MultiLineString, GeometryCollection, nested). Points/polygons contribute nothing."""
    if g is None or g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g] if len(g.coords) >= 2 and g.length > 0 else []
    if hasattr(g, "geoms"):
        return [p for sub in g.geoms for p in line_parts(sub)]
    return []


def only_lines(g):
    """Reduce an intersection result to LineString / MultiLineString, or None."""
    parts = line_parts(g)
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    merged = linemerge(parts)
    return merged if merged.geom_type in ("LineString", "MultiLineString") else MultiLineString(parts)


def geom_length_km(g):
    """Haversine length of all line parts of any geometry (0 for points/polygons)."""
    total = 0.0
    for p in line_parts(g):
        c = list(p.coords)
        total += sum(hav_km(c[i][:2], c[i + 1][:2]) for i in range(len(c) - 1))
    return total


def round_geom(g, nd=5):
    """GeoJSON-ready dict; handles Multi*, GeometryCollection and nested coords."""
    def r(c):
        return [round(v, nd) for v in c] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    m = mapping(g)
    if m["type"] == "GeometryCollection":
        return {"type": "GeometryCollection", "geometries": [round_geom(s, nd) for s in g.geoms]}
    return {"type": m["type"], "coordinates": r(m["coordinates"])}


def way_latlon(m):
    return [(p["lon"], p["lat"]) for p in (m.get("geometry") or []) if p]


def assemble_multipolygon(members):
    """Polygonal geometry from OSM-style relation members (role outer/inner, ways with
    geometry). Handles holes, several outer rings, and islands inside holes by applying
    rings in descending area: outer = union, inner = difference.
    Returns (geometry or None, info dict)."""
    outer, inner = [], []
    for m in members:
        if m.get("type") != "way":
            continue
        pts = way_latlon(m)
        if len(pts) < 2:
            continue
        (inner if m.get("role") == "inner" else outer).append(LineString(pts))
    info = {"outer_ways": len(outer), "inner_ways": len(inner), "outer_rings": 0,
            "inner_rings": 0, "unclosed_or_invalid_pieces": 0}
    rings = []
    for role, lines in (("outer", outer), ("inner", inner)):
        if not lines:
            continue
        polys, cuts, dangles, invalid = polygonize_full(unary_union(lines))
        faces = list(polys.geoms)
        info[f"{role}_rings"] = len(faces)
        info["unclosed_or_invalid_pieces"] += len(cuts.geoms) + len(dangles.geoms) + len(invalid.geoms)
        rings += [(f.area, role, f) for f in faces]
    if not any(r[1] == "outer" for r in rings):
        return None, info
    geom = Polygon()
    for _, role, f in sorted(rings, key=lambda r: -r[0]):
        geom = geom.union(f) if role == "outer" else geom.difference(f)
    geom = make_valid(geom) if not geom.is_valid else geom
    return (None if geom.is_empty else geom), info


def facility_polygon(el):
    """Reconstruct a facility footprint polygon, or None (nodes, open ways, bad rings)."""
    t = el["type"]
    if t == "way":
        pts = way_latlon(el)
        if len(pts) >= 4 and pts[0] == pts[-1]:
            g = Polygon(pts)
            g = g if g.is_valid else make_valid(g)
            return g if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty else None
    if t == "relation":
        g, _ = assemble_multipolygon(el.get("members", []))
        return g if g is not None and g.geom_type in ("Polygon", "MultiPolygon") else None
    return None


def element_points(el):
    if el["type"] == "node":
        return [(el["lon"], el["lat"])]
    if el["type"] == "way":
        return way_latlon(el)
    pts = []
    for m in el.get("members", []):
        if m["type"] == "node" and "lon" in m:
            pts.append((m["lon"], m["lat"]))
        pts += way_latlon(m)
    return pts


def bbox_center(pts):
    """FALLBACK ONLY. Centre of the bounding box of all vertices: not a centroid, and may
    lie outside an irregular footprint. Returns (lon, lat, half_diagonal_m)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    lon, lat = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return round(lon, 5), round(lat, 5), round(hav_km((min(xs), min(ys)), (max(xs), max(ys))) * 500)


def facility_point(el):
    """(lon, lat, coord props). Preference: node -> as mapped; reconstructed polygon ->
    shapely representative_point() (guaranteed inside the footprint); else bbox_center.
    Even an exact OSM node is only 'where a mapper put it', not a surveyed position."""
    pts = element_points(el)
    base = {"coord_survey_grade": False, "geometry_reduced_from": el["type"]}
    if el["type"] == "node":
        return pts[0][0], pts[0][1], {**base, "coord_method": "osm_node", "coord_approximate": False,
                                      "coord_uncertainty_m": None}
    poly = facility_polygon(el)
    if poly is not None:
        rp = poly.representative_point()
        lon_min, lat_min, lon_max, lat_max = poly.bounds
        unc = round(hav_km((lon_min, lat_min), (lon_max, lat_max)) * 500)
        return round(rp.x, 5), round(rp.y, 5), {**base, "coord_method": "representative_point",
                                                "coord_approximate": True, "coord_uncertainty_m": unc}
    lon, lat, unc = bbox_center(pts)
    return lon, lat, {**base, "coord_method": "bbox_center_fallback", "coord_approximate": True,
                      "coord_uncertainty_m": unc}


# ============================ study area ============================
class Area:
    """Study area = Sabah + Labuan (+ general 5 km buffer). Kept SEPARATE from it is the
    Sabah-Sarawak tie zone: the part of SARAWAK (never Brunei/Kalimantan, never around
    Labuan) within TIE_BUFFER_KM of the Sabah-Sarawak shared border. Only a >=132 kV way
    that really crosses from Sabah into Sarawak (or one pinned via tie_way_ids) may use it."""

    def __init__(self, regions, context=None, buffer_deg=BUFFER_DEG, tie_deg=TIE_BUFFER_DEG,
                 tie_way_ids=None, border_tol_deg=BORDER_TOL_DEG):
        self.regions = regions
        self.study = unary_union(list(regions.values()))
        self.buffered = self.study.buffer(buffer_deg)
        self.sabah = regions.get("sabah")
        self.sarawak = (context or {}).get("sarawak")
        self.tie_way_ids = set(tie_way_ids) if tie_way_ids else None
        self.shared_border = self.tie_zone = None
        self.clip_hv = self.buffered
        if self.sabah is not None and self.sarawak is not None:
            border = self.sabah.boundary.intersection(self.sarawak.buffer(border_tol_deg))
            if not border.is_empty:
                self.shared_border = border
                self.tie_zone = self.sarawak.intersection(border.buffer(tie_deg))
                self.clip_hv = self.buffered.union(self.tie_zone)
        for g in (self.buffered, self.sabah, self.sarawak, *regions.values()):
            if g is not None:
                shapely.prepare(g)   # many point/line tests against big polygons

    def border_km(self):
        return geom_length_km(self.shared_border) if self.shared_border is not None else 0.0

    def tie_eligible(self, full, vmax, way_id):
        if vmax < TIE_KV or self.tie_zone is None:
            return False
        if self.tie_way_ids is not None:
            return way_id in self.tie_way_ids
        return full.intersects(self.sabah) and full.intersects(self.sarawak)

    def point_label(self, pt):
        for key, g in self.regions.items():
            if g.covers(pt):
                return f"inside_{key}"
        return "buffer_zone_outside_study_area" if self.buffered.covers(pt) else None


def classify_line(full, area, vmax, way_id=None):
    """Clip a way. Returns None if nothing usable remains, else a dict with the clipped
    line geometry, a geographic label and per-zone mapped way-km."""
    if not full.intersects(area.buffered):
        return None
    tie = area.tie_eligible(full, vmax, way_id)
    clip = area.clip_hv if tie else area.buffered
    kept = only_lines(full.intersection(clip))
    if kept is None:
        return None  # degenerate: touched the clip area at a point or along nothing usable
    km = {k: geom_length_km(kept.intersection(g)) for k, g in area.regions.items()}
    inside = geom_length_km(kept.intersection(area.study))
    outside = geom_length_km(kept.difference(area.study))
    if inside < SLIVER_KM:
        label = "buffer_zone_outside_study_area"
    elif outside < SLIVER_KM:
        label = "inside_" + max(km, key=km.get)
    else:
        label = "crosses_study_area_boundary"
    tie_km = geom_length_km(kept.difference(area.buffered)) if tie else 0.0
    return {"geom": kept, "label": label, "km_by_region": km, "km_inside_study": inside,
            "km_outside_study": outside, "tie_context_km": tie_km,
            "tie_context_region": "sarawak" if tie_km >= SLIVER_KM else None,
            "clipped": not clip.covers(full)}


# ============================ boundary assembly ============================
def build_region_geometries(boundary_elements, picks):
    """boundary_elements: relation dicts with member ways' geometry. picks: region ->
    (relation id, how). Returns ({region: geom}, {region: info})."""
    by_id = {e["id"]: e for e in boundary_elements if e["type"] == "relation"}
    geoms, infos = {}, {}
    for key, (rid, how) in picks.items():
        geom, info = assemble_multipolygon(by_id[rid]["members"])
        if geom is None:
            raise SystemExit(f"could not assemble polygon for {key} (relation {rid}): {info}")
        info.update(relation_id=rid, matched_by=how, parts=len(getattr(geom, "geoms", [geom])),
                    holes=sum(len(p.interiors) for p in getattr(geom, "geoms", [geom])))
        geoms[key], infos[key] = geom, info
    return geoms, infos


# ============================ core build ============================
def build_dataset(raws, area, core_label="core_query"):
    """raws: {'core': {'elements': [...]}, 'buffer': {'elements': [...]}} in Overpass
    'out geom' element form. Returns (features, report)."""
    found = {}
    for e in raws["core"]["elements"]:
        found[(e["type"], e["id"])] = (e, core_label)
    for e in raws.get("buffer", {}).get("elements", []):
        found.setdefault((e["type"], e["id"]), (e, "buffer_query_only"))

    st = Counter()
    # (max kV, clean?) -> way-km. Unclean = ambiguous unit or partly unparsed tag.
    km_sabah, km_labuan, km_buf, km_tie = (defaultdict(float) for _ in range(4))
    ways = Counter()
    line_cov, plants_by_src, gen_by_src, sub_kv = Counter(), Counter(), Counter(), Counter()
    where, names, features = defaultdict(Counter), [], []
    tie_candidates = []
    no_voltage_km = [0.0]

    for (typ, eid), (el, found_via) in found.items():
        t = el.get("tags", {})
        p = t.get("power")
        if p not in POWER_VALUES:
            continue
        pts = element_points(el)
        if not pts:
            st["no_geometry"] += 1
            continue
        ident = {"osm_type": typ, "osm_id": eid, "osm_ref": f"{typ}/{eid}", "found_via": found_via}

        if p in ("line", "cable"):
            if typ != "way":
                continue
            st[f"{p}_ways_seen"] += 1
            kvs, vprops = voltage_props(t.get("voltage"))
            if not kvs:
                st["line_no_usable_voltage"] += 1
                if len(pts) >= 2:
                    nv = LineString(pts)
                    if nv.intersects(area.buffered):
                        st["line_no_usable_voltage_IN_STUDY_AREA"] += 1
                        no_voltage_km[0] += geom_length_km(nv.intersection(area.buffered))
                continue
            vmax = vprops["voltage_max_kv"]
            st["line_voltage_unit_ambiguous"] += vprops["voltage_unit_ambiguous"]
            st["line_voltage_partly_unparsed"] += vprops["voltage_partly_unparsed"]
            if vmax < MIN_KV:
                st["line_below_33kv"] += 1
                continue
            if len(pts) < 2:
                st["line_degenerate"] += 1
                continue
            full = LineString(pts)
            c = classify_line(full, area, vmax, eid)
            if c is None:
                st["line_dropped_outside_buffer_or_degenerate"] += 1
                continue
            kept = only_lines(c["geom"].simplify(SIMPLIFY_DEG, preserve_topology=True))
            if kept is None:
                st["line_dropped_after_simplify"] += 1
                continue
            key = (vmax, vprops["voltage_tag_clean"])
            where["line"][c["label"]] += 1
            km_sabah[key] += c["km_by_region"].get("sabah", 0.0)
            km_labuan[key] += c["km_by_region"].get("labuan", 0.0)
            km_buf[key] += max(c["km_outside_study"] - c["tie_context_km"], 0.0)
            km_tie[key] += c["tie_context_km"]
            if c["tie_context_region"]:
                tie_candidates.append({"osm_ref": f"way/{eid}", "name": t.get("name"), "ref": t.get("ref"),
                                       "voltage_raw": t.get("voltage"), "tie_km": round(c["tie_context_km"], 1),
                                       "pinned": bool(area.tie_way_ids)})
            ways[key] += 1
            st["line_clipped"] += c["clipped"]
            line_cov["total"] += 1
            line_cov["name"] += bool(t.get("name"))
            line_cov["operator"] += bool(t.get("operator"))
            line_cov["circuits"] += bool(t.get("circuits"))
            if t.get("name"):
                names.append(t["name"])
            features.append({"type": "Feature", "geometry": round_geom(kept), "properties": {
                **slim(t), **ident, "kind": "line", **vprops, "area_location": c["label"],
                "mapped_way_km_in_sabah": round(c["km_by_region"].get("sabah", 0.0), 2),
                "mapped_way_km_in_labuan": round(c["km_by_region"].get("labuan", 0.0), 2),
                "mapped_way_km_outside_study_area": round(c["km_outside_study"], 2),
                "tie_context_km": round(c["tie_context_km"], 2),
                "tie_context_region": c["tie_context_region"],
                "osm_way_km_total": round(geom_length_km(full), 2),
                "geometry_clipped": c["clipped"]}})
            continue

        if p not in ("plant", "substation", "generator"):
            continue
        lon, lat, coord = facility_point(el)
        loc = area.point_label(Point(lon, lat))
        if loc is None:
            st[f"{p}_dropped_outside_buffer"] += 1
            continue
        base = {**ident, **coord, "area_location": loc}
        geom = {"type": "Point", "coordinates": [lon, lat]}
        where[p][loc] += 1

        if p == "plant":
            src, used = source_of(t)
            plants_by_src[src] += 1
            if t.get("name"):
                names.append(t["name"])
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "plant", "source": src, "source_tag_used": used}})
        elif p == "substation":
            st["substation_seen"] += 1
            kvs, vprops = voltage_props(t.get("voltage"))
            vmax = vprops["voltage_max_kv"]
            if vmax is None:
                st["substation_no_usable_voltage"] += 1
                if not t.get("name"):
                    where[p][loc] -= 1
                    continue
            elif vmax < MIN_KV:
                st["substation_below_33kv"] += 1
                where[p][loc] -= 1
                continue
            sub_kv[(vmax if vmax is not None else "unknown", vprops["voltage_tag_clean"])] += 1
            if t.get("name"):
                names.append(t["name"])
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "substation", **vprops}})
        else:
            st["generator_seen"] += 1
            raw = t.get("generator:output:electricity")
            mw, status = parse_output_mw(raw)
            src, used = source_of(t)
            keep, note = False, "ok"
            if status == "ok" and mw >= MIN_GEN_MW:
                keep = True
            elif status == "unit_missing":
                st["generator_output_unit_missing"] += 1
                n = bare_number(raw)
                if n is not None and n >= MIN_GEN_MW and t.get("name"):
                    keep, note = True, "output_unit_missing_kept_for_review"
            elif status == "unparsed":
                st["generator_output_unparsed"] += 1
            if not keep:
                st["generator_dropped_small_unrated_or_ambiguous"] += 1
                where[p][loc] -= 1
                continue
            gen_by_src[src] += 1
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "generator", "source": src, "source_tag_used": used,
                "output_mw": mw, "output_raw": raw, "output_status": note}})

    report = dict(stats=st, km_sabah=km_sabah, km_labuan=km_labuan, km_buf=km_buf, km_tie=km_tie,
                  ways=ways, no_voltage_km=no_voltage_km[0], tie_candidates=tie_candidates, line_cov=line_cov, plants_by_src=plants_by_src,
                  gen_by_src=gen_by_src, sub_kv=sub_kv, where=where, names=names,
                  n_found=len(found),
                  n_buffer_only_query=sum(1 for v in found.values() if v[1] == "buffer_query_only"))
    return features, report


# ============================ PBF reader (pyosmium) ============================
def tags_dict(o):
    return {t.k: t.v for t in o.tags}


def pbf_header_info(path):
    import osmium
    r = osmium.io.Reader(str(path))
    try:
        h = r.header()
        return {"osmosis_replication_timestamp": h.get("osmosis_replication_timestamp", "") or None,
                "osmosis_replication_sequence_number": h.get("osmosis_replication_sequence_number", "") or None,
                "generator": h.get("generator", "") or None}
    finally:
        r.close()


def read_pbf(path, location_index="flex_mem"):
    """Read a PBF with pyosmium into Overpass-style element dicts, counting every gap.
    Returns (power_elements, boundary_elements, region_candidates, gaps).

    gaps never gets silently dropped: ways with unresolved node locations are SKIPPED
    (not partially kept) and recorded, as are relation member ways that are absent from
    the file. location_index is a pyosmium storage string, e.g. 'flex_mem' (default,
    RAM) or 'sparse_file_array,/path/to/idx' / 'dense_file_array,/path' (disk-backed)."""
    import osmium
    gaps = {"power_ways_skipped_missing_nodes": 0, "missing_node_refs_in_power_ways": 0,
            "boundary_member_ways_skipped_missing_nodes": 0, "missing_node_refs_in_boundary_ways": 0,
            "boundary_member_ways_absent_from_file": 0,
            "power_relation_member_ways_absent_or_skipped": 0,
            "skipped_power_ways": [],          # [{osm_ref, power, voltage, name, partial_points}]
            "boundary_gaps": [],               # [{region, relation_id, absent_way_ids, ...}] filled below
            "region_relation_versions": {}}
    # Pass A: relations only -> power relations + region boundary relations.
    rels, candidates, need_ways, rel_versions = {}, [], set(), {}
    for r in osmium.FileProcessor(str(path), osmium.osm.RELATION):
        tg = tags_dict(r)
        region, how = region_of(tg)
        if tg.get("power") in POWER_VALUES or region:
            members = [(m.type, m.ref, m.role) for m in r.members]
            rels[r.id] = (tg, members, region)
            if region:
                candidates.append((region, how, r.id))
                ts = r.timestamp.strftime("%Y-%m-%dT%H:%M:%SZ") if r.timestamp else None
                rel_versions[r.id] = {"version": r.version, "timestamp": ts}
            need_ways.update(ref for typ, ref, _ in members if typ == "w")
    # Pass B: nodes + ways, with node locations resolved.
    elements, way_geom, way_bad = [], {}, {}
    fp = osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations(location_index)
    for o in fp:
        if o.is_node():
            if o.tags.get("power") in POWER_VALUES:
                elements.append({"type": "node", "id": o.id, "lat": o.location.lat,
                                 "lon": o.location.lon, "tags": tags_dict(o)})
            continue
        is_power = o.tags.get("power") in POWER_VALUES
        if not (is_power or o.id in need_ways):
            continue
        geom, missing = [], 0
        for n in o.nodes:
            try:
                ok = n.location.valid()
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                geom.append({"lon": n.location.lon, "lat": n.location.lat})
            else:
                missing += 1
        if missing:
            way_bad[o.id] = missing
            if o.id in need_ways:
                gaps["missing_node_refs_in_boundary_ways"] += missing
            if is_power:
                gaps["power_ways_skipped_missing_nodes"] += 1
                gaps["missing_node_refs_in_power_ways"] += missing
                if len(gaps["skipped_power_ways"]) < 5000:
                    gaps["skipped_power_ways"].append({
                        "osm_ref": f"way/{o.id}", "power": o.tags.get("power"), "voltage": o.tags.get("voltage"),
                        "name": o.tags.get("name"), "missing_nodes": missing, "partial_points": geom})
            continue                      # skipped, never kept half-resolved
        way_geom[o.id] = geom
        if is_power:
            elements.append({"type": "way", "id": o.id, "tags": tags_dict(o), "geometry": geom})
    boundary = []
    for rid, (tg, members, region) in rels.items():
        mem, absent, bad, absent_ids, bad_ids = [], 0, 0, [], []
        for typ, ref, role in members:
            if typ != "w":
                continue
            if ref in way_geom:
                mem.append({"type": "way", "role": role, "geometry": way_geom[ref]})
            elif ref in way_bad:
                bad += 1
                bad_ids.append(ref)
            else:
                absent += 1
                absent_ids.append(ref)
        el = {"type": "relation", "id": rid, "tags": tg, "members": mem}
        if region:
            boundary.append(el)
            gaps["boundary_member_ways_skipped_missing_nodes"] += bad
            gaps["boundary_member_ways_absent_from_file"] += absent
            gaps["region_relation_versions"][rid] = rel_versions.get(rid)
            if bad or absent:
                gaps["boundary_gaps"].append({"region": region, "relation_id": rid,
                                              "member_ways_skipped_missing_nodes": bad,
                                              "member_ways_absent_from_file": absent,
                                              "absent_way_ids": sorted(absent_ids),
                                              "skipped_way_ids": sorted(bad_ids),
                                              "relation_version": rel_versions.get(rid)})
        if tg.get("power") in POWER_VALUES:
            gaps["power_relation_member_ways_absent_or_skipped"] += bad + absent
            elements.append(el)
    return elements, boundary, candidates, gaps


def assess_completeness(gaps, area, accepted_relation_ids=frozenset()):
    """Turn raw gap counts into an explicit verdict. A skipped power way counts as
    'near the study area' if any of its resolved nodes lies in the clip zone (a way with
    no resolved nodes cannot be placed and is counted as unlocatable)."""
    near, unlocatable = [], 0
    for w in gaps["skipped_power_ways"]:
        pts = w["partial_points"]
        if not pts:
            unlocatable += 1
            continue
        if any(area.clip_hv.covers(Point(p["lon"], p["lat"])) for p in pts):
            near.append(w)
    open_gaps = [g for g in gaps["boundary_gaps"] if g["relation_id"] not in accepted_relation_ids]
    study_bad = [g for g in open_gaps if g["region"] in REGIONS]
    ctx_bad = [g for g in open_gaps if g["region"] in CONTEXT_REGIONS]
    reasons = []
    if study_bad:
        reasons.append(f"Sabah/Labuan boundary members missing: {study_bad}")
    if near:
        reasons.append(f"{len(near)} power way(s) skipped for missing nodes lie near the study area")
    if unlocatable:
        reasons.append(f"{unlocatable} skipped power way(s) have no resolvable node (cannot be located)")
    if gaps["power_relation_member_ways_absent_or_skipped"]:
        reasons.append(f"{gaps['power_relation_member_ways_absent_or_skipped']} power-relation member way(s) "
                       "absent/skipped (facility footprints may be incomplete)")
    if ctx_bad:
        reasons.append(f"Sarawak (context) boundary incomplete: {ctx_bad}; tie zone may be wrong")
    return {"status": "INCOMPLETE" if reasons else "NO_GAPS_DETECTED_IN_EXTRACT",
            "reasons": reasons, "skipped_power_ways_near_study_area": near[:50],
            "skipped_power_ways_near_study_area_count": len(near),
            "skipped_power_ways_unlocatable": unlocatable,
            "note": "Only describes gaps inside this PBF. Features missing from OSM itself, or outside "
                    "the Geofabrik extract polygon, cannot be detected here."}


# ---------------------------------------------------------------------------------------
# Accepted boundary exceptions. An entry says: "for THIS exact PBF snapshot, these exact
# boundary member ways are absent from the extract, they were investigated (see docs/
# boundary_gap_investigation.md) and shown not to affect the study area". It is never a
# general waiver: evaluate_boundary_exceptions() rejects it unless the PBF hash, header
# timestamp, relation version and the exact set of absent ways all match, AND the user
# opted in with --accepted-absent-boundary-ways. Any other extract needs a fresh investigation.
# ---------------------------------------------------------------------------------------
ACCEPTED_BOUNDARY_EXCEPTIONS = [{
    "exception_id": "sabah-3879783-offshore-ring-2026-12-19",
    "relation_id": 3879783,
    "relation_name": "Sabah",
    "absent_way_ids": [1120240919, 1120240920],
    "applies_to_snapshot": {
        "pbf_file": "malaysia-singapore-brunei-261219.osm.pbf",
        "pbf_sha256": "b3e1ac357f244b9e90b59fbb63886bd958233bd6b747b3ae3d6a45bcffbcb753",
        "pbf_header_timestamp": "2026-12-19T21:20:56Z",
        "relation_version": 55,
    },
    "investigated_osm_versions": {
        "relation/3879783": {"version": 55, "timestamp": "2026-05-23T10:50:22Z", "members": 48},
        "way/1120240919": {"version": 5, "timestamp": "2026-05-23T10:50:22Z", "nodes": 1277,
                           "bbox_lon_lat": [114.1928, 7.5352, 115.0009, 8.3801]},
        "way/1120240920": {"version": 1, "timestamp": "2022-12-08T02:39:35Z", "nodes": 1988,
                           "bbox_lon_lat": [113.5902, 7.1782, 114.6381, 8.3689]},
        "common_tags": {"boundary": "administrative", "admin_level": "2", "border_type": "territorial",
                        "maritime": "yes"},
    },
    "source_urls": [
        "https://api.openstreetmap.org/api/0.6/way/1120240919/full.json",
        "https://api.openstreetmap.org/api/0.6/way/1120240919/history.json",
        "https://api.openstreetmap.org/api/0.6/way/1120240920/full.json",
        "https://api.openstreetmap.org/api/0.6/way/1120240920/history.json",
        "https://api.openstreetmap.org/api/0.6/relation/3879783.json",
        "https://api.openstreetmap.org/api/0.6/relation/3879783/history.json"],
    "investigated_utc": "2026-12-20",
    "evidence_doc": "docs/boundary_gap_investigation.md",
    "finding": "The two ways join end to end into one closed ring: a SEPARATE OFFSHORE OUTER RING in the "
               "OSM administrative relation. This is a statement about how OSM models the relation, not a "
               "confirmation of legal Sabah territory, and whether the ring encloses any land was not established.",
    "ring_area_km2_approx": 10050,
    "min_distance_to_main_polygon_km_approx": 175,
    "intersects_5km_study_buffer": False,
    "pbf_nodes_inside_ring_bbox": 0,
    "feature_comparison_38_vs_40_ways": {
        "extracted_features_with_38_way_polygon": 290, "extracted_features_with_40_way_polygon": 290,
        "features_added_or_removed": 0, "features_with_changed_label_km_or_geometry": 0,
        "sabah_sarawak_shared_border_km": {"38_ways": 177.1, "40_ways": 177.1},
        "tie_context_way": {"osm_ref": "way/1573388797", "tie_km_in_sarawak": 18.0, "changed": False},
        "sabah_polygon_area_km2_incl_territorial_sea": {"38_ways": 120339, "40_ways": 130389}},
    "limits": ["Only features present in the extract were compared; the extract has no data inside the ring, so "
               "any power feature mapped there cannot be assessed.",
               "OSM API data was read on 2026-12-20; all versions seen predate the PBF timestamp."],
}]


def evaluate_boundary_exceptions(gaps, accepted_way_ids, snapshot, registry=None):
    """Decide, per boundary gap, whether an investigated exception applies.
    snapshot: {'pbf_sha256', 'pbf_header_timestamp', 'pbf_file'}.
    Returns {'status': COMPLETE | COMPLETE_WITH_ACCEPTED_EXCEPTION | INCOMPLETE,
             'accepted': [applied records], 'rejected': [{gap, reasons}],
             'accepted_relation_ids': set, 'errors': [str]}.
    Nothing is accepted unless every condition holds; a mismatch means 'investigate again'."""
    registry = ACCEPTED_BOUNDARY_EXCEPTIONS if registry is None else registry
    accepted_way_ids = set(accepted_way_ids or ())
    out = {"accepted": [], "rejected": [], "accepted_relation_ids": set(), "errors": []}
    known = {w for e in registry for w in e["absent_way_ids"]}
    unknown = sorted(accepted_way_ids - known)
    if unknown:
        out["errors"].append(f"--accepted-absent-boundary-ways includes way id(s) {unknown} that were never "
                             "investigated; only investigated ways can be accepted")
    for gap in gaps["boundary_gaps"]:
        reasons = []
        entry = next((e for e in registry if e["relation_id"] == gap["relation_id"]), None)
        absent = sorted(gap.get("absent_way_ids", []))
        if gap.get("member_ways_skipped_missing_nodes"):
            reasons.append(f"{gap['member_ways_skipped_missing_nodes']} member way(s) present but with missing "
                           f"nodes {gap.get('skipped_way_ids')}: never acceptable")
        if entry is None:
            reasons.append(f"no investigated exception exists for relation {gap['relation_id']}")
        else:
            if absent != sorted(entry["absent_way_ids"]):
                reasons.append(f"absent member ways {absent} differ from the investigated set "
                               f"{sorted(entry['absent_way_ids'])}")
            if not set(absent) <= accepted_way_ids:
                reasons.append("not opted in: pass --accepted-absent-boundary-ways with exactly these way ids")
            snap = entry["applies_to_snapshot"]
            if snapshot.get("pbf_sha256") != snap["pbf_sha256"]:
                reasons.append("PBF SHA-256 differs from the investigated snapshot")
            if snapshot.get("pbf_header_timestamp") != snap["pbf_header_timestamp"]:
                reasons.append(f"PBF header timestamp {snapshot.get('pbf_header_timestamp')} differs from "
                               f"investigated {snap['pbf_header_timestamp']}")
            rv = (gap.get("relation_version") or {}).get("version")
            if rv != snap["relation_version"]:
                reasons.append(f"relation {gap['relation_id']} version {rv} differs from investigated "
                               f"{snap['relation_version']}")
        if reasons:
            out["rejected"].append({"relation_id": gap["relation_id"], "region": gap["region"],
                                    "absent_way_ids": absent, "reasons": reasons + (
                                        ["a fresh investigation is required"] if entry else [])})
        else:
            out["accepted"].append({**entry, "validated_against_this_run": {
                "pbf_sha256_matches": True, "pbf_header_timestamp_matches": True,
                "relation_version_matches": True, "absent_way_set_matches_exactly": True,
                "user_opted_in": True, "pbf_file_in_this_run": snapshot.get("pbf_file")}})
            out["accepted_relation_ids"].add(gap["relation_id"])
    if out["errors"] or out["rejected"]:
        out["status"] = "INCOMPLETE"
    else:
        out["status"] = "COMPLETE_WITH_ACCEPTED_EXCEPTION" if out["accepted"] else "COMPLETE"
    return out


COVERAGE_LIMITS = [
    "Infrastructure outside the Geofabrik extract coverage cannot be assessed.",
    "OSM mapping completeness relative to the real grid is UNKNOWN; counts describe what OSM contains.",
    "Boundary status concerns the administrative polygons used for clipping, not geographic or legal "
    "completeness of Sabah's territory."]


def coverage_statuses(decision, completeness, integrity):
    """The four separate completeness fields. They answer different questions and must not be merged."""
    boundary = decision["status"]
    if boundary == "INCOMPLETE" or completeness["status"] == "INCOMPLETE":
        extraction = "INCOMPLETE"
    else:
        extraction = "COMPLETE_WITHIN_SOURCE_COVERAGE"
    return {"boundary_coverage_status": boundary,
            "extraction_coverage_status": extraction,
            "pbf_integrity_status": "MD5_VERIFIED" if str(integrity.get("integrity", "")).startswith("MD5_VERIFIED")
            else "UNVERIFIED",
            "osm_mapping_completeness": "UNKNOWN"}


class DownloadError(RuntimeError):
    pass


def download_pbf(dest, url=PBF_URL, opener=urllib.request.urlopen, chunk=1 << 20, expected_sha256=None):
    """Download to dest.part, verify, then promote atomically.
      - interrupted/failed transfer or truncated size: .part deleted, dest untouched
      - published .md5 sidecar present: must match, else .part deleted + DownloadError
      - sidecar unavailable: loud warning; file is promoted but marked UNVERIFIED
      - expected_sha256 given and different: .part deleted + DownloadError, dest untouched
    Writes dest.meta.json with sha256, md5, size, Last-Modified and verification status."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    md5, sha = hashlib.md5(), hashlib.sha256()
    size = 0
    try:
        with opener(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=120) as r, \
                open(part, "wb") as out:
            meta = {"url": url, "last_modified": r.headers.get("Last-Modified"),
                    "content_length": r.headers.get("Content-Length")}
            while True:
                buf = r.read(chunk)
                if not buf:
                    break
                out.write(buf)
                md5.update(buf)
                sha.update(buf)
                size += len(buf)
        if meta["content_length"] and int(meta["content_length"]) != size:
            raise DownloadError(f"truncated download: got {size} of {meta['content_length']} bytes")
        if expected_sha256 and sha.hexdigest() != expected_sha256:
            raise DownloadError(f"SHA-256 mismatch: computed {sha.hexdigest()} expected {expected_sha256}")
        expected = None
        try:
            with opener(urllib.request.Request(url + ".md5", headers={"User-Agent": USER_AGENT}), timeout=60) as r2:
                expected = r2.read().split()[0].decode()
        except Exception as e:  # noqa: BLE001
            print("\n" + "!" * 72 + f"\n!! WARNING: could not fetch the MD5 checksum sidecar ({e}).\n"
                  "!! The PBF is UNVERIFIED: integrity is NOT confirmed. SHA-256 recorded below.\n"
                  + "!" * 72 + "\n", file=sys.stderr)
        if expected is not None and expected != md5.hexdigest():
            raise DownloadError(f"MD5 mismatch: computed {md5.hexdigest()} published {expected}")
        meta.update(md5=md5.hexdigest(), sha256=sha.hexdigest(), bytes=size,
                    integrity="MD5_VERIFIED" if expected is not None else "UNVERIFIED_NO_CHECKSUM",
                    md5_published=expected,
                    downloaded_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        import os
        os.replace(part, dest)
        meta_path = dest.with_name(dest.name + ".meta.json")
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return meta
    finally:
        if part.exists():
            part.unlink()      # never leave an incomplete/unverified .part behind


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


# ============================ Overpass path (untested live) ============================
def overpass(query, endpoint, tries=3):
    data = urllib.parse.urlencode({"data": query}).encode()
    last, wait = None, 30
    for i in range(tries):
        try:
            req = urllib.request.Request(endpoint, data=data, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=420) as r:
                body = r.read()
            try:
                return json.loads(body)
            except ValueError:
                m = re.search(rb"Error</strong>:\s*([^<]+)", body)
                last = RuntimeError("server returned HTML error: "
                                    + (m.group(1).decode(errors="replace").strip() if m else "unparseable"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 503, 504):
                raise SystemExit(f"Overpass HTTP {e.code}: not retrying")
            wait = int(e.headers.get("Retry-After", 30 * (i + 1)))
        except Exception as e:  # noqa: BLE001
            last = e
        wait = max(wait, 30 * (i + 1))
        print(f"  attempt {i+1} failed: {last}; waiting {wait}s", file=sys.stderr)
        time.sleep(wait)
    raise SystemExit(f"Overpass failed after {tries} tries: {last}")


def overpass_raws(endpoint):
    sel = ('(rel["boundary"="administrative"]["admin_level"="4"]["ISO3166-2"~"^MY-(12|15)$"];);')
    resolved = overpass(f"[out:json][timeout:60];\n{sel}\nout ids tags;", endpoint)
    cands = []
    for e in resolved.get("elements", []):
        key, how = region_of(e.get("tags", {}))
        if key:
            cands.append((key, how, e["id"]))
    picks = choose_region_relations(cands)
    ids = ",".join(str(v[0]) for v in picks.values())
    time.sleep(10)
    boundary = overpass(f"[out:json][timeout:180];\nrel(id:{ids});\nout geom;", endpoint)
    time.sleep(10)
    core = overpass(f"""[out:json][timeout:300][maxsize:536870912];
rel(id:{ids});map_to_area->.s;
(nwr["power"~"^(plant|substation|generator)$"](area.s);way["power"~"^(line|cable)$"](area.s););
out geom tags;""", endpoint)
    time.sleep(10)
    buf = overpass(f"""[out:json][timeout:300][maxsize:536870912];
rel(id:{ids});way(r)->.b;
(way["power"~"^(line|cable)$"](around.b:{int(BUFFER_KM * 1000)});
 nwr["power"~"^(plant|substation)$"](around.b:{int(BUFFER_KM * 1000)}););
out geom tags;""", endpoint)
    return picks, boundary["elements"], core, buf


# ============================ main ============================
def report_text(rep, area_info):
    st = rep["stats"]
    L = []
    L.append(f"unique elements considered: {rep['n_found']} "
             f"(only from buffer query: {rep['n_buffer_only_query']})")
    L.append("\nstats:")
    L += [f"  {k}: {v}" for k, v in sorted(st.items())]
    L.append("\nfeature labels (geometric; found_via is provenance only):")
    L += [f"  {k}: {dict(c)}" for k, c in rep["where"].items()]
    L.append("\nLines >= 33 kV by MAX tagged voltage. Units: mapped way-km (NOT circuit-km).")
    for clean, title in ((True, "TAGGED VOLTAGE WITH EXPLICIT UNITS (as tagged in OSM; unverified vs SESB/ECoS)"),
                         (False, "AMBIGUOUS-UNIT or PARTLY-UNPARSED voltage tags: NOT presented as transmission voltages")):
        rows = sorted((k for k in rep["ways"] if k[1] == clean), key=lambda k: -k[0])
        L.append(f"\n  {title}")
        L.append("   kV     ways  Sabah km  Labuan km  5km-buffer km  tie-context km")
        for k in rows:
            L.append(f"  {k[0]:>5g} {rep['ways'][k]:>6} {rep['km_sabah'][k]:>9.0f} {rep['km_labuan'][k]:>10.0f} "
                     f"{rep['km_buf'][k]:>14.0f} {rep['km_tie'][k]:>15.0f}")
        if not rows:
            L.append("   (none)")
    L.append(f"\nvoltage-less lines/cables inside study area+buffer (excluded, NOT counted above): "
             f"{st['line_no_usable_voltage_IN_STUDY_AREA']} ways, ~{rep['no_voltage_km']:.0f} way-km")
    lc = rep["line_cov"]
    L.append(f"\nline tag coverage (of {lc['total']} kept ways): name={lc['name']} "
             f"operator={lc['operator']} circuits={lc['circuits']}")
    L.append(f"plants by source: {dict(rep['plants_by_src'])}")
    L.append(f"generators kept by source: {dict(rep['gen_by_src'])}")
    L.append("substations kept by (max kV, tag_clean): "
             f"{ {str(k): v for k, v in sorted(rep['sub_kv'].items(), key=lambda x: str(x[0]))} }")
    return "\n".join(L)


def _windows_peak_working_set_mb():
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):        # PROCESS_MEMORY_COUNTERS
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    c = Counters(cb=ctypes.sizeof(Counters))
    if not kernel32.K32GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return c.PeakWorkingSetSize / (1024.0 * 1024.0)


def peak_rss_mb():
    """Peak resident memory in MB, or None if it cannot be read (diagnostic only)."""
    try:
        if sys.platform == "win32":
            return _windows_peak_working_set_mb()
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0   # KB on Linux
    except Exception:  # noqa: BLE001
        return None


def check_snapshot(out, pbf_sha256, replace):
    """Refuse to overwrite a dataset built from a different PBF unless explicitly asked."""
    if replace or not out.exists():
        return
    recorded = json.loads(out.read_text(encoding="utf-8")).get("metadata", {}).get("pbf_sha256")
    if recorded and recorded == pbf_sha256:
        return
    raise SystemExit(f"ABORT: {shown(out)} was built from PBF SHA-256 {recorded or '(not recorded)'}; this input is "
                     f"{pbf_sha256 or '(no PBF)'}. Nothing was written. Use --replace-snapshot only if you mean to "
                     "move to a new snapshot.")


def load_integrity(pbf, pbf_sha256=None):
    """Integrity record for the PBF: sidecar written by download_pbf, else 'unknown'."""
    side = pbf.with_name(pbf.name + ".meta.json")
    if side.exists():
        m = json.loads(side.read_text(encoding="utf-8"))
        if pbf_sha256 and m.get("sha256") != pbf_sha256:
            return {"integrity": "UNVERIFIED_RECORD_MISMATCH",
                    "note": "download record describes a different file; no published checksum applies"}
        return {"integrity": m.get("integrity", "UNKNOWN"), "md5_published": m.get("md5_published"),
                "last_modified": m.get("last_modified"), "downloaded_utc": m.get("downloaded_utc")}
    return {"integrity": "UNVERIFIED_NO_DOWNLOAD_RECORD",
            "note": "file was not fetched by this script; no published checksum was compared"}


def shown(path):
    try:
        return str(Path(path).relative_to(ROOT))
    except ValueError:
        return str(path)


def banner(lines, char="!"):
    w = max(len(x) for x in lines) + 6
    return "\n".join([char * w] + [f"{char*2} {x}" for x in lines] + [char * w])


def main():
    import time as _t
    t0 = _t.perf_counter()
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["pbf", "overpass"], default="pbf")
    ap.add_argument("--pbf", type=Path, default=DEFAULT_PBF)
    ap.add_argument("--download", action="store_true", help="fetch the Geofabrik PBF first")
    ap.add_argument("--pbf-url", default=PBF_URL,
                    help="URL used by --download. The default '-latest' file changes daily; to rebuild a "
                         "snapshot name its dated file, e.g. .../malaysia-singapore-brunei-261219.osm.pbf")
    ap.add_argument("--expected-sha256", default="", type=str.lower,
                    help="abort unless the PBF has this SHA-256 (does not by itself mark integrity verified)")
    ap.add_argument("--replace-snapshot", action="store_true",
                    help="allow overwriting a dataset that was built from a different PBF")
    ap.add_argument("--location-index", default="flex_mem",
                    help="pyosmium node-location cache: flex_mem (RAM, default) or e.g. "
                         "'sparse_file_array,data/raw/nodes.idx' / 'dense_file_array,PATH' (disk)")
    ap.add_argument("--tie-way-ids", default="",
                    help="comma-separated OSM way ids of the Sabah-Sarawak interconnection; when given, "
                         "ONLY these ways get the tie extension (a specifically identified corridor)")
    ap.add_argument("--allow-incomplete-boundary", action="store_true",
                    help="continue even if a Sabah/Labuan boundary member way is missing (NOT recommended)")
    ap.add_argument("--accepted-absent-boundary-ways", default="",
                    help="comma-separated way ids of boundary members that are absent from the PBF and "
                         "were specifically investigated (see ACCEPTED_BOUNDARY_EXCEPTIONS). Accepted ONLY "
                         "for the exact PBF hash/timestamp/relation version investigated; never general.")
    ap.add_argument("--report", type=Path, default=ROOT / "data" / "extraction_report.json")
    ap.add_argument("--endpoint", default=OVERPASS_DEFAULT)
    args = ap.parse_args()
    tie_ids = {int(x) for x in args.tie_way_ids.split(",") if x.strip()}
    accepted_ways = {int(x) for x in args.accepted_absent_boundary_ways.split(",") if x.strip()}
    decision = {"status": "NOT_ASSESSED", "accepted": [], "rejected": [], "accepted_relation_ids": set(),
                "errors": []}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    provenance, timings, gaps = {"fetched_or_processed_utc": stamp}, {}, None

    if args.expected_sha256 and args.source != "pbf":
        raise SystemExit("--expected-sha256 applies to --source pbf only")
    if args.source == "pbf":
        if args.download:
            print(f"downloading {args.pbf_url} ...")
            tt = _t.perf_counter()
            dl = download_pbf(args.pbf, args.pbf_url, expected_sha256=args.expected_sha256 or None)
            timings["download_s"] = round(_t.perf_counter() - tt, 1)
            print(f"downloaded {dl['bytes']/1e6:.0f} MB, integrity={dl['integrity']}")
        if not args.pbf.exists():
            raise SystemExit(f"{args.pbf} not found; run with --download (needs download.geofabrik.de)")
        tt = _t.perf_counter()
        sha = sha256(args.pbf)
        timings["sha256_s"] = round(_t.perf_counter() - tt, 1)
        if args.expected_sha256 and sha != args.expected_sha256:
            raise SystemExit(f"ABORT: PBF SHA-256 is {sha}, expected {args.expected_sha256}. Nothing was written.")
        check_snapshot(OUT, sha, args.replace_snapshot)
        integ = load_integrity(args.pbf, sha)
        print(f"reading {args.pbf.name} ({args.pbf.stat().st_size/1e6:.0f} MB), "
              f"location index = {args.location_index} ...")
        hdr = pbf_header_info(args.pbf)
        provenance.update(source="Geofabrik Malaysia-Singapore-Brunei extract (OSM PBF)",
                          pbf_file=args.pbf.name, pbf_bytes=args.pbf.stat().st_size, pbf_sha256=sha,
                          pbf_integrity=integ, pbf_header=hdr, location_index=args.location_index,
                          osm_extract_timestamp=hdr["osmosis_replication_timestamp"])
        if args.expected_sha256:
            provenance["expected_sha256"] = args.expected_sha256
        if not integ["integrity"].startswith("MD5_VERIFIED"):
            print(banner(["PBF INTEGRITY NOT CONFIRMED: " + integ["integrity"],
                          "No published MD5 was matched. Results below are UNVERIFIED input."]), file=sys.stderr)
        tt = _t.perf_counter()
        elements, boundary_els, cands, gaps = read_pbf(args.pbf, args.location_index)
        timings["read_pbf_s"] = round(_t.perf_counter() - tt, 1)
        picks = choose_region_relations(cands)
        raws, core_label = {"core": {"elements": elements}, "buffer": {"elements": []}}, "pbf_extract"
        decision = evaluate_boundary_exceptions(gaps, accepted_ways, {
            "pbf_sha256": sha, "pbf_header_timestamp": hdr["osmosis_replication_timestamp"],
            "pbf_file": args.pbf.name})
        for acc in decision["accepted"]:
            print(banner([f"ACCEPTED BOUNDARY EXCEPTION {acc['exception_id']}",
                          f"relation {acc['relation_id']}: absent ways {acc['absent_way_ids']} = a separate "
                          "offshore outer ring (see " + acc["evidence_doc"] + ")",
                          "Snapshot-specific. Does not mean the extract is complete outside its coverage."], "*"),
                  file=sys.stderr)
        open_study = [r for r in decision["rejected"] if r["region"] in REGIONS]
        if (open_study or decision["errors"]) and not args.allow_incomplete_boundary:
            raise SystemExit(banner(
                ["ABORT: Sabah/Labuan boundary members missing and no valid accepted exception applies"]
                + [f"relation {r['relation_id']} ({r['region']}): absent {r['absent_way_ids']}: "
                   + "; ".join(r["reasons"]) for r in open_study] + decision["errors"]
                + ["Use a complete extract, investigate afresh, or --allow-incomplete-boundary (NOT recommended)."]))
    else:
        check_snapshot(OUT, None, args.replace_snapshot)
        picks, boundary_els, core, buf = overpass_raws(args.endpoint)
        raws, core_label = {"core": core, "buffer": buf}, "core_query"
        ts = (core.get("osm3s") or {}).get("timestamp_osm_base")
        provenance.update(source=f"Overpass {args.endpoint}", osm_extract_timestamp=ts)

    tt = _t.perf_counter()
    geoms, infos = build_region_geometries(boundary_els, picks)
    regions = {k: g for k, g in geoms.items() if k in REGIONS}
    context = {k: g for k, g in geoms.items() if k in CONTEXT_REGIONS}
    area = Area(regions, context, tie_way_ids=tie_ids or None)
    timings["boundaries_s"] = round(_t.perf_counter() - tt, 1)
    print("\nboundary reconstruction:")
    for k, i in infos.items():
        print(f"  {k}: relation {i['relation_id']} (matched by {i['matched_by']}); "
              f"outer ways={i['outer_ways']} inner ways={i['inner_ways']}; "
              f"rings outer={i['outer_rings']} inner={i['inner_rings']}; parts={i['parts']} holes={i['holes']}; "
              f"unclosed/invalid pieces={i['unclosed_or_invalid_pieces']}")
        if i["unclosed_or_invalid_pieces"]:
            print(f"  WARNING: {k} boundary had unclosed/invalid pieces; check clipping near its edge")
    print(f"Sabah-Sarawak shared border identified: {area.border_km():.0f} km "
          f"({'tie zone ACTIVE' if area.tie_zone is not None else 'tie context DISABLED'}; "
          f"{'pinned to way ids ' + str(sorted(tie_ids)) if tie_ids else 'rule: >=132 kV way crossing Sabah->Sarawak'})")

    tt = _t.perf_counter()
    features, rep = build_dataset(raws, area, core_label)
    timings["filter_clip_s"] = round(_t.perf_counter() - tt, 1)
    completeness = (assess_completeness(gaps, area, decision["accepted_relation_ids"]) if gaps
                    else {"status": "NOT_ASSESSED_OVERPASS_SOURCE"})
    if gaps:
        statuses = coverage_statuses(decision, completeness, provenance["pbf_integrity"])
    else:
        statuses = {k: "NOT_ASSESSED" for k in ("boundary_coverage_status", "extraction_coverage_status",
                                                "pbf_integrity_status")}
        statuses["osm_mapping_completeness"] = "UNKNOWN"
    timings["total_s"] = round(_t.perf_counter() - t0, 1)
    peak = peak_rss_mb()
    perf = {"peak_rss_mb": None if peak is None else round(peak), "timings_s": timings, "location_index": args.location_index}

    meta = {**provenance, "license": "ODbL 1.0", "attribution": "(c) OpenStreetMap contributors",
            "regions": {k: {"relation_id": i["relation_id"], "matched_by": i["matched_by"]}
                        for k, i in infos.items()},
            **statuses, "coverage_limits": COVERAGE_LIMITS,
            "accepted_boundary_exceptions": [{k: e[k] for k in ("exception_id", "relation_id", "absent_way_ids",
                                                                 "evidence_doc")} for e in decision["accepted"]],
            "performance": perf,
            "scope": f"Sabah + W.P. Labuan admin_level=4 boundaries + {BUFFER_KM:g} km buffer. Separately, "
                     f">={TIE_KV:g} kV ways that cross from Sabah into Sarawak are kept inside Sarawak up to "
                     f"{TIE_BUFFER_KM:g} km of the Sabah-Sarawak border as tie context only (never around Labuan, "
                     "Brunei or Kalimantan). Sarawak/Brunei/Kalimantan networks are NOT mapped.",
            "filters": f"lines/cables >= {MIN_KV:g} kV (max tagged voltage); all plants; substations "
                       f">= {MIN_KV:g} kV or named without voltage; generators >= {MIN_GEN_MW:g} MW; "
                       f"geometry simplified ~{SIMPLIFY_DEG} deg",
            "notes": ["Voltages are as tagged in OSM; check voltage_tag_clean / voltage_unit_ambiguous / "
                      "voltage_partly_unparsed before presenting any voltage as a transmission voltage.",
                      "Facility points: representative_point() of a rebuilt footprint when possible, "
                      "else bbox_center fallback; OSM node positions are as mapped, not surveyed.",
                      "Lengths are mapped way-km, not circuit-km.",
                      "found_via is provenance only; area_location is the geographic label."]}
    fc = {"type": "FeatureCollection", "metadata": meta, "features": features}
    OUT.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8", newline="\n")
    size_mb = OUT.stat().st_size / 1e6

    kinds = Counter(f["properties"]["kind"] for f in features)
    audit = {"metadata": meta, "feature_counts": dict(kinds), "output_mb": round(size_mb, 3),
             "stats": dict(rep["stats"]), "labels": {k: dict(v) for k, v in rep["where"].items()},
             "mapped_way_km": [{"max_kv": k[0], "voltage_tag_clean": k[1], "ways": rep["ways"][k],
                                "sabah_km": round(rep["km_sabah"][k], 1), "labuan_km": round(rep["km_labuan"][k], 1),
                                "buffer_km": round(rep["km_buf"][k], 1), "tie_context_km": round(rep["km_tie"][k], 1)}
                               for k in sorted(rep["ways"], key=lambda k: (-k[0], k[1]))],
             "tie_context_ways": rep["tie_candidates"], "pbf_gaps": {k: v for k, v in (gaps or {}).items()
                                                                       if k != "skipped_power_ways"},
             "coverage_statuses": statuses, "coverage_limits": COVERAGE_LIMITS,
             "accepted_boundary_exceptions": decision["accepted"],
             "rejected_boundary_exceptions": decision["rejected"],
             "boundary_exception_errors": decision["errors"],
             "completeness": completeness, "boundaries": infos}
    args.report.write_text(json.dumps(audit, indent=1, default=str), encoding="utf-8", newline="\n")

    print(f"\nOSM extract timestamp: {provenance.get('osm_extract_timestamp') or 'NOT AVAILABLE in file header'}")
    print(report_text(rep, infos))
    print("\nSabah-Sarawak tie-context ways (candidates for --tie-way-ids pinning):")
    for c in rep["tie_candidates"]:
        print(f"  {c}")
    if not rep["tie_candidates"]:
        print("  (none found)")
    print("\nCOMPLETENESS FIELDS (separate questions, never merge them):")
    for k, v in statuses.items():
        print(f"  {k}: {v}")
    for acc in decision["accepted"]:
        print(f"  accepted exception: {acc['exception_id']} -> {acc['finding']}")
    for lim in COVERAGE_LIMITS:
        print(f"  LIMIT: {lim}")
    print("\nEXTRACTION COMPLETENESS (gaps inside the PBF):")
    if gaps:
        print({k: v for k, v in gaps.items() if k not in ("skipped_power_ways", "boundary_gaps")})
        print(f"  boundary gaps: {gaps['boundary_gaps']}")
    print(f"  verdict: {completeness['status']}")
    for r in completeness.get("reasons", []):
        print(f"   - {r}")
    if statuses["extraction_coverage_status"] == "INCOMPLETE":
        print(banner(["EXTRACTION INCOMPLETE - do not present this dataset as complete"]), file=sys.stderr)
    print(f"\nperformance: peak RSS {'not available' if peak is None else str(perf['peak_rss_mb']) + ' MB'}; timings {timings}")
    print(f"\nfeatures written: {dict(kinds)} total={len(features)}")
    print(f"output: {shown(OUT)} = {size_mb:.2f} MB; audit report: {shown(args.report)}")
    if size_mb > 2:
        print("WARNING: over the ~2 MB target; raise SIMPLIFY_DEG or tighten filters")
    probes = ["Sepangar", "Kimanis", "Segaliud", "Kolopis", "Lahad Datu", "Sandakan", "Tawau", "Tenom",
              "Kalumpang", "Lawas", "Mengalong", "Sipitang", "Ranau", "Beaufort", "Kota Kinabalu",
              "Telipok", "Kota Belud", "Keningau", "Kudat", "Pangi", "Labuan"]
    low = [n.lower() for n in rep["names"]]
    print("\nname-probe hits among kept named features (existence check only):")
    for p_ in probes:
        print(f"  {p_}: {sum(p_.lower() in n for n in low)}")


if __name__ == "__main__":
    main()
