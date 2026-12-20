#!/usr/bin/env python3
"""Phase 1: extract Sabah + W.P. Labuan power-grid features from OpenStreetMap.

Data sources (same filtering / clipping / reporting for both):
  --source pbf       (default) local Geofabrik Malaysia-Singapore-Brunei extract, read
                     with pyosmium. Use --download to fetch it into data/raw/ (gitignored).
  --source overpass  live Overpass API (kept, but untested against a working server).

Scope: Sabah (ISO3166-2 MY-12) and W.P. Labuan (MY-15) admin_level=4 boundaries, each
resolved explicitly, plus a 5 km buffer. Higher-voltage (>=132 kV) ways that touch the
buffer are kept out to a 40 km "tie" buffer so the Sabah-Sarawak (Lawas) interconnection
stays visible. That is cross-border CONTEXT only: the Sarawak/Brunei/Kalimantan
networks are NOT mapped by this dataset.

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
POWER_VALUES = {"plant", "substation", "generator", "line", "cable"}


def region_of(tags):
    """Region key if these tags describe a study-region admin_level=4 boundary."""
    if tags.get("boundary") != "administrative" or tags.get("admin_level") != "4":
        return None, None
    for key, r in REGIONS.items():
        if tags.get("ISO3166-2") == r["iso"]:
            return key, "iso"
    for key, r in REGIONS.items():
        if tags.get("name") in r["names"] or tags.get("name:en") in r["names"]:
            return key, "name"
    return None, None


def choose_region_relations(candidates):
    """candidates: list of (region, how, rel_id). One relation per region, else abort."""
    out = {}
    for key in REGIONS:
        c = [x for x in candidates if x[0] == key]
        iso = [x for x in c if x[1] == "iso"]
        pick = iso if iso else c
        if len(pick) != 1:
            raise SystemExit(f"region '{key}': expected exactly 1 boundary relation, "
                             f"found {[x[2] for x in pick]}")
        out[key] = (pick[0][2], pick[0][1])
    return out


# ============================ tag parsing ============================
def parse_voltages(raw):
    """All voltages in kV from an OSM voltage tag, '132000;275000' -> [132.0, 275.0].
    Returns (sorted kV list, unit_ambiguous, partly_unparsed). A bare number < 1000
    is read as kV (e.g. '33') but flagged ambiguous, since OSM's unit is volts."""
    if not raw:
        return [], False, False
    vals, ambiguous, unparsed = [], False, False
    for part in re.split(r"[;,]", str(raw)):
        m = re.fullmatch(r"([\d.]+)\s*(kv|v)?", part.strip().lower())
        if not m:
            unparsed = True
            continue
        x, unit = float(m.group(1)), m.group(2)
        if unit == "kv":
            kv = x
        elif unit == "v" or x >= 1000:
            kv = x / 1000.0
        else:
            kv, ambiguous = x, True
        vals.append(kv)
    return sorted(set(vals)), ambiguous, unparsed


def voltage_props(raw):
    kvs, amb, unp = parse_voltages(raw)
    return kvs, {"voltage_raw": raw, "voltages_kv": kvs,
                 "voltage_max_kv": max(kvs) if kvs else None,
                 "voltage_unit_ambiguous": amb, "voltage_partly_unparsed": unp,
                 # True only when every listed voltage had an explicit/unambiguous unit.
                 # Still "as tagged in OSM", never verified against a utility source.
                 "voltage_tag_clean": bool(kvs) and not amb and not unp}


def parse_output_mw(raw):
    """(MW or None, status) status in ok|unit_missing|unparsed|absent. A bare number is
    NOT converted: OSM's default unit is W but mappers often mean MW."""
    if not raw:
        return None, "absent"
    m = re.fullmatch(r"\s*([\d.]+)\s*(gw|mw|kw|w)?\s*", str(raw).lower())
    if not m:
        return None, "unparsed"
    if not m.group(2):
        return None, "unit_missing"
    return float(m.group(1)) * {"gw": 1000, "mw": 1, "kw": 1e-3, "w": 1e-6}[m.group(2)], "ok"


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
    """Sabah + Labuan polygons, the general buffer and the wider cross-border tie buffer."""

    def __init__(self, regions, buffer_deg=BUFFER_DEG, tie_deg=TIE_BUFFER_DEG):
        self.regions = regions
        self.study = unary_union(list(regions.values()))
        self.buffered = self.study.buffer(buffer_deg)
        self.tie = self.study.buffer(tie_deg)

    def point_label(self, pt):
        for key, g in self.regions.items():
            if g.covers(pt):
                return f"inside_{key}"
        return "buffer_zone_outside_study_area" if self.buffered.covers(pt) else None


def classify_line(full, area, vmax):
    """Clip a way. Returns None if nothing usable remains, else a dict with the clipped
    line geometry, a geographic label and per-zone mapped way-km."""
    if not full.intersects(area.buffered):
        return None
    clip = area.tie if vmax >= TIE_KV else area.buffered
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
    return {"geom": kept, "label": label, "km_by_region": km, "km_inside_study": inside,
            "km_outside_study": outside,
            "km_beyond_5km_buffer": geom_length_km(kept.difference(area.buffered)),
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
            c = classify_line(full, area, vmax)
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
            km_buf[key] += max(c["km_outside_study"] - c["km_beyond_5km_buffer"], 0.0)
            km_tie[key] += c["km_beyond_5km_buffer"]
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
                "cross_border_tie_context_km": round(c["km_beyond_5km_buffer"], 2),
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
                  ways=ways, line_cov=line_cov, plants_by_src=plants_by_src,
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


def read_pbf(path):
    """Read a PBF with pyosmium into Overpass-style element dicts.
    Returns (power_elements, boundary_elements, region_candidates)."""
    import osmium
    # Pass A: relations only -> power relations + region boundary relations.
    rels, candidates, need_ways = {}, [], set()
    for r in osmium.FileProcessor(str(path), osmium.osm.RELATION):
        tg = tags_dict(r)
        region, how = region_of(tg)
        if tg.get("power") in POWER_VALUES or region:
            members = [(m.type, m.ref, m.role) for m in r.members]
            rels[r.id] = (tg, members, region)
            if region:
                candidates.append((region, how, r.id))
            need_ways.update(ref for typ, ref, _ in members if typ == "w")
    # Pass B: nodes + ways, with node locations resolved.
    elements, way_geom = [], {}
    fp = osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations()
    for o in fp:
        if o.is_node():
            if o.tags.get("power") in POWER_VALUES:
                elements.append({"type": "node", "id": o.id, "lat": o.location.lat,
                                 "lon": o.location.lon, "tags": tags_dict(o)})
        else:
            is_power = o.tags.get("power") in POWER_VALUES
            if is_power or o.id in need_ways:
                try:
                    geom = [{"lon": n.location.lon, "lat": n.location.lat} for n in o.nodes]
                except Exception:  # noqa: BLE001  (missing node in a regional extract)
                    continue
                way_geom[o.id] = geom
                if is_power:
                    elements.append({"type": "way", "id": o.id, "tags": tags_dict(o), "geometry": geom})
    boundary = []
    for rid, (tg, members, region) in rels.items():
        mem = [{"type": "way", "role": role, "geometry": way_geom[ref]}
               for typ, ref, role in members if typ == "w" and ref in way_geom]
        el = {"type": "relation", "id": rid, "tags": tg, "members": mem}
        if region:
            boundary.append(el)
        if tg.get("power") in POWER_VALUES:
            elements.append(el)
    return elements, boundary, candidates


def download_pbf(dest, url=PBF_URL):
    """Stream the Geofabrik extract to dest and verify against the published .md5."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    md5 = hashlib.md5()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        meta = {"url": url, "last_modified": r.headers.get("Last-Modified"),
                "content_length": r.headers.get("Content-Length")}
        while chunk := r.read(1 << 20):
            f.write(chunk)
            md5.update(chunk)
    try:
        req = urllib.request.Request(url + ".md5", headers={"User-Agent": USER_AGENT})
        expected = urllib.request.urlopen(req, timeout=60).read().split()[0].decode()
        if expected != md5.hexdigest():
            raise SystemExit(f"md5 mismatch: got {md5.hexdigest()} expected {expected}")
        meta["md5_verified"] = True
    except urllib.error.URLError:
        meta["md5_verified"] = False
    dest.with_suffix(dest.suffix + ".meta.json").write_text(json.dumps(meta))
    return meta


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
    lc = rep["line_cov"]
    L.append(f"\nline tag coverage (of {lc['total']} kept ways): name={lc['name']} "
             f"operator={lc['operator']} circuits={lc['circuits']}")
    L.append(f"plants by source: {dict(rep['plants_by_src'])}")
    L.append(f"generators kept by source: {dict(rep['gen_by_src'])}")
    L.append("substations kept by (max kV, tag_clean): "
             f"{ {str(k): v for k, v in sorted(rep['sub_kv'].items(), key=lambda x: str(x[0]))} }")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["pbf", "overpass"], default="pbf")
    ap.add_argument("--pbf", type=Path, default=DEFAULT_PBF)
    ap.add_argument("--download", action="store_true", help="fetch the Geofabrik PBF first")
    ap.add_argument("--endpoint", default=OVERPASS_DEFAULT)
    args = ap.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    provenance = {"fetched_or_processed_utc": stamp}

    if args.source == "pbf":
        if args.download:
            print(f"downloading {PBF_URL} ...")
            provenance["download"] = download_pbf(args.pbf)
        if not args.pbf.exists():
            raise SystemExit(f"{args.pbf} not found; run with --download (needs download.geofabrik.de)")
        print(f"reading {args.pbf.name} ({args.pbf.stat().st_size/1e6:.0f} MB) ...")
        hdr = pbf_header_info(args.pbf)
        provenance.update(source="Geofabrik Malaysia-Singapore-Brunei extract (OSM PBF)",
                          pbf_file=args.pbf.name, pbf_bytes=args.pbf.stat().st_size,
                          pbf_sha256=sha256(args.pbf), pbf_header=hdr,
                          osm_extract_timestamp=hdr["osmosis_replication_timestamp"])
        elements, boundary_els, cands = read_pbf(args.pbf)
        picks = choose_region_relations(cands)
        raws, core_label = {"core": {"elements": elements}, "buffer": {"elements": []}}, "pbf_extract"
    else:
        picks, boundary_els, core, buf = overpass_raws(args.endpoint)
        raws, core_label = {"core": core, "buffer": buf}, "core_query"
        ts = (core.get("osm3s") or {}).get("timestamp_osm_base")
        provenance.update(source=f"Overpass {args.endpoint}", osm_extract_timestamp=ts)

    regions, infos = build_region_geometries(boundary_els, picks)
    area = Area(regions)
    print("\nboundary reconstruction:")
    for k, i in infos.items():
        print(f"  {k}: relation {i['relation_id']} (matched by {i['matched_by']}); "
              f"outer ways={i['outer_ways']} inner ways={i['inner_ways']}; "
              f"rings outer={i['outer_rings']} inner={i['inner_rings']}; parts={i['parts']} holes={i['holes']}; "
              f"unclosed/invalid pieces={i['unclosed_or_invalid_pieces']}")
        if i["unclosed_or_invalid_pieces"]:
            print(f"  WARNING: {k} boundary had unclosed/invalid pieces; check clipping near its edge")

    features, rep = build_dataset(raws, area, core_label)
    fc = {"type": "FeatureCollection",
          "metadata": {
              **provenance, "license": "ODbL 1.0", "attribution": "(c) OpenStreetMap contributors",
              "regions": {k: {"relation_id": i["relation_id"], "matched_by": i["matched_by"]}
                          for k, i in infos.items()},
              "scope": f"Sabah + W.P. Labuan admin_level=4 boundaries, {BUFFER_KM:g} km buffer; "
                       f">={TIE_KV:g} kV ways touching that buffer are kept to {TIE_BUFFER_KM:g} km as "
                       "Sabah-Sarawak tie context only. Sarawak/Brunei/Kalimantan networks are NOT mapped.",
              "filters": f"lines/cables >= {MIN_KV:g} kV (max tagged voltage); all plants; substations "
                         f">= {MIN_KV:g} kV or named without voltage; generators >= {MIN_GEN_MW:g} MW; "
                         f"geometry simplified ~{SIMPLIFY_DEG} deg",
              "notes": ["Voltages are as tagged in OSM; check voltage_tag_clean / voltage_unit_ambiguous / "
                        "voltage_partly_unparsed before presenting any voltage as a transmission voltage.",
                        "Facility points: representative_point() of a rebuilt footprint when possible, "
                        "else bbox_center fallback; OSM node positions are as mapped, not surveyed.",
                        "Lengths are mapped way-km, not circuit-km.",
                        "found_via is query provenance only; area_location is the geographic label."]},
          "features": features}
    OUT.write_text(json.dumps(fc, separators=(",", ":")))
    size_mb = OUT.stat().st_size / 1e6

    print(f"\nOSM extract timestamp: {provenance.get('osm_extract_timestamp') or 'NOT AVAILABLE in file header'}")
    print(report_text(rep, infos))
    kinds = Counter(f["properties"]["kind"] for f in features)
    print(f"\nfeatures written: {dict(kinds)} total={len(features)}")
    print(f"output: {OUT.relative_to(ROOT)} = {size_mb:.2f} MB")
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
