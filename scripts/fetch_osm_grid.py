#!/usr/bin/env python3
"""Phase 1: fetch Sabah's power grid from OpenStreetMap (Overpass) and filter it.

Pipeline
  1. Boundary resolution (tiny query): find the Sabah admin relation id.
  2. Fetch that relation's geometry and build a Sabah polygon (+ ~5 km buffer).
  3. Core query (inside Sabah area) and buffer query (within 5 km of the border),
     run sequentially, politely.
  4. Clip every feature to Sabah + buffer, label where it really is, filter and
     write data/osm_sabah_grid.geojson (target < ~2 MB).
  5. Print counts / coverage only (never raw features).

Requires: Python 3.9+, shapely (pip install shapely). Everything else is stdlib.
Usage: python3 scripts/fetch_osm_grid.py [--reuse-raw] [--endpoint URL]
Data (c) OpenStreetMap contributors, ODbL 1.0.

Caveat that applies to every number this script prints: lengths are MAPPED
WAY-KILOMETRES (geographic length of OSM ways), not circuit-kilometres. A way
tagged circuits=2 is counted once. Coverage figures describe what OSM contains,
not what physically exists.
"""
import argparse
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

from shapely.geometry import LineString, MultiLineString, Point, mapping
from shapely.ops import linemerge, polygonize, unary_union

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "osm_sabah_grid.geojson"
DEFAULT_ENDPOINT = "https://overpass.private.coffee/api/interpreter"
USER_AGENT = "sabah-grid-atlas/0.1 (educational static atlas; sequential requests)"

BUFFER_M = 5000
# 1 deg latitude ~ 111.32 km. At Sabah's latitudes (4-7 N) a degree of longitude is
# 0.99-0.995 of that, so a degree-space buffer is within ~1% of 5 km. Approximation.
BUFFER_DEG = BUFFER_M / 111_320.0
MIN_KV = 33.0
SIMPLIFY_DEG = 0.0003      # ~30 m
MIN_GEN_MW = 1.0
SLIVER_KM = 0.05           # ignore <50 m of "other side" geometry when labelling

SABAH_SELECTOR = 'rel["boundary"="administrative"]["admin_level"="4"]["name"="Sabah"]'


# ----------------------------- Overpass I/O -----------------------------
def overpass(query, endpoint, tries=3):
    """POST one query; back off on 429/5xx/network errors. One request at a time."""
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(endpoint, data=data, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=420) as r:
                body = r.read()
            try:
                return json.loads(body)
            except ValueError:
                # Overpass reports some server faults as HTTP 200 + an HTML page.
                m = re.search(rb"Error</strong>:\s*([^<]+)", body)
                last = RuntimeError("server returned HTML error: "
                                    + (m.group(1).decode(errors="replace").strip() if m else body[:120].decode(errors="replace")))
                wait = 30 * (i + 1)
        except urllib.error.HTTPError as e:
            last = e
            wait = int(e.headers.get("Retry-After", 30 * (i + 1))) if e.code in (429, 503, 504) else None
            if wait is None:
                raise SystemExit(f"Overpass HTTP {e.code}: not retrying")
        except Exception as e:  # noqa: BLE001
            last, wait = e, 30 * (i + 1)
        print(f"  attempt {i+1} failed: {last}; waiting {wait}s", file=sys.stderr)
        time.sleep(wait)
    raise SystemExit(f"Overpass failed after {tries} tries: {last}")


def q_resolve():
    return f"[out:json][timeout:60];\n{SABAH_SELECTOR};\nout ids tags;"


def q_boundary(rid):
    return f"[out:json][timeout:180];\nrel({rid});\nout geom;"


def q_core(rid):
    return f"""[out:json][timeout:300][maxsize:536870912];
rel({rid});map_to_area->.sabah;
(
  nwr["power"~"^(plant|substation|generator)$"](area.sabah);
  way["power"~"^(line|cable)$"](area.sabah);
);
out geom tags;"""


def q_buffer(rid):
    return f"""[out:json][timeout:300][maxsize:536870912];
rel({rid});way(r)->.border;
(
  way["power"~"^(line|cable)$"](around.border:{BUFFER_M});
  nwr["power"~"^(plant|substation)$"](around.border:{BUFFER_M});
);
out geom tags;"""


def pick_relation(resolved):
    rels = [e for e in resolved.get("elements", []) if e["type"] == "relation"]
    if not rels:
        raise SystemExit("boundary resolution found no Sabah relation")
    if len(rels) > 1:
        iso = [r for r in rels if r.get("tags", {}).get("ISO3166-2") == "MY-12"]
        if len(iso) != 1:
            raise SystemExit(f"ambiguous Sabah relations: {[r['id'] for r in rels]}")
        rels = iso
    return rels[0]["id"]


# ----------------------------- boundary -----------------------------
def build_boundary(rel_json):
    """Polygon of the admin relation from its outer member ways. Returns (geom, n_dangling)."""
    rel = next(e for e in rel_json["elements"] if e["type"] == "relation")
    lines = []
    for m in rel.get("members", []):
        if m["type"] == "way" and m.get("role") in ("outer", "") and m.get("geometry"):
            pts = [(p["lon"], p["lat"]) for p in m["geometry"] if p]
            if len(pts) >= 2:
                lines.append(LineString(pts))
    merged = linemerge(unary_union(lines))
    polys = list(polygonize(merged))
    if not polys:
        raise SystemExit("could not assemble a Sabah polygon from boundary ways")
    geom = unary_union(polys)
    dangling = 0 if merged.geom_type == "LineString" and merged.is_ring else None
    return geom, dangling


# ----------------------------- tag parsing -----------------------------
def parse_voltages(raw):
    """All voltages in kV from an OSM voltage tag, e.g. '132000;275000' -> [132.0, 275.0].
    Returns (sorted kV list, ambiguous, unparsed). Bare numbers < 1000 are treated
    as kV (e.g. '33') but flagged ambiguous because OSM's unit is volts."""
    if not raw:
        return [], False, False
    vals, ambiguous, unparsed = [], False, False
    for part in re.split(r"[;,]", str(raw)):
        part = part.strip()
        m = re.fullmatch(r"([\d.]+)\s*(kv|v)?", part.lower())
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


def parse_output_mw(raw):
    """Returns (MW or None, status). status: ok | unit_missing | unparsed | absent.
    OSM's default unit is W, but mappers often mean MW for a bare number, so a bare
    number is NOT converted; callers decide how to treat 'unit_missing'."""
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
    """Generation source from plant:source, else generator:source (never silently 'unknown'
    when either exists). Returns (value, tag_used)."""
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


# ----------------------------- geometry helpers -----------------------------
def hav_km(a, b):
    (lo1, la1), (lo2, la2) = a, b
    p = math.pi / 180
    h = (math.sin((la2 - la1) * p / 2) ** 2
         + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def geom_length_km(g):
    if g.is_empty:
        return 0.0
    parts = g.geoms if hasattr(g, "geoms") else [g]
    return sum(hav_km(c[i], c[i + 1]) for p in parts if p.geom_type == "LineString"
               for c in [list(p.coords)] for i in range(len(c) - 1))


def element_points(el):
    """All (lon, lat) vertices of a node / way / relation ('out geom' form)."""
    if el["type"] == "node":
        return [(el["lon"], el["lat"])]
    if el["type"] == "way":
        return [(p["lon"], p["lat"]) for p in el.get("geometry", []) if p]
    pts = []
    for m in el.get("members", []):
        if m["type"] == "node" and "lon" in m:
            pts.append((m["lon"], m["lat"]))
        for p in m.get("geometry", []) or []:
            if p:
                pts.append((p["lon"], p["lat"]))
    return pts


def bbox_center(pts):
    """Centre of the bounding box of all vertices. NOT a true centroid and can lie
    outside an irregular or multipart footprint. Returns (lon, lat, half_diagonal_m)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    lon, lat = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    half_diag_m = hav_km((min(xs), min(ys)), (max(xs), max(ys))) * 500
    return round(lon, 5), round(lat, 5), round(half_diag_m)


def classify_point(pt, sabah, buffered):
    if sabah.covers(pt):
        return "inside_sabah"
    if buffered.covers(pt):
        return "buffer_zone_outside_sabah"
    return None


def classify_line(g, sabah, buffered):
    """Clip to Sabah+buffer; label by where the retained geometry really lies."""
    kept = g.intersection(buffered)
    if kept.is_empty:
        return None, None, 0.0, 0.0
    inside = geom_length_km(kept.intersection(sabah))
    outside = geom_length_km(kept.difference(sabah))
    if inside < SLIVER_KM:
        status = "buffer_zone_outside_sabah"
    elif outside < SLIVER_KM:
        status = "inside_sabah"
    else:
        status = "crosses_sabah_boundary"
    return kept, status, inside, outside


def round_geom(g, nd=5):
    m = mapping(g)

    def r(c):
        return [round(v, nd) for v in c] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return {"type": m["type"], "coordinates": r(m["coordinates"])}


# ----------------------------- core build -----------------------------
def build_dataset(raws, sabah):
    """raws: {'core': overpass json, 'buffer': overpass json}; sabah: shapely geometry.
    Returns (features, report dict)."""
    buffered = sabah.buffer(BUFFER_DEG)
    found = {}
    for e in raws["core"]["elements"]:
        found[(e["type"], e["id"])] = (e, "core_query")
    for e in raws["buffer"]["elements"]:
        found.setdefault((e["type"], e["id"]), (e, "buffer_query_only"))

    st = Counter()
    kv_inside = defaultdict(float)     # mapped way-km inside Sabah, by max voltage
    kv_buffer = defaultdict(float)     # mapped way-km in buffer zone outside Sabah
    kv_ways = Counter()
    line_cov = Counter()
    plants_by_src = Counter()
    gen_by_src = Counter()
    sub_kv = Counter()
    where = defaultdict(Counter)       # kind -> location status -> count
    names, features = [], []

    for (typ, eid), (el, found_via) in found.items():
        t = el.get("tags", {})
        p = t.get("power")
        pts = element_points(el)
        if not pts:
            st["no_geometry"] += 1
            continue
        ident = {"osm_type": typ, "osm_id": eid, "osm_ref": f"{typ}/{eid}", "found_via": found_via}

        if p in ("line", "cable") and typ == "way":
            st[f"{p}_ways_seen"] += 1
            kvs, amb, unp = parse_voltages(t.get("voltage"))
            if not kvs:
                st["line_no_usable_voltage"] += 1
                continue
            vmax = max(kvs)
            st["line_voltage_ambiguous_unit"] += amb
            st["line_voltage_partly_unparsed"] += unp
            if vmax < MIN_KV:
                st["line_below_33kv"] += 1
                continue
            if len(pts) < 2:
                st["line_degenerate"] += 1
                continue
            full = LineString(pts)
            kept, status, in_km, out_km = classify_line(full, sabah, buffered)
            if kept is None:
                st["line_dropped_outside_buffer"] += 1
                continue
            where["line"][status] += 1
            kv_inside[vmax] += in_km
            kv_buffer[vmax] += out_km
            kv_ways[vmax] += 1
            if status == "crosses_sabah_boundary":
                st["line_clipped_at_buffer"] += int(not buffered.covers(full))
            line_cov["total"] += 1
            line_cov["name"] += bool(t.get("name"))
            line_cov["operator"] += bool(t.get("operator"))
            line_cov["circuits"] += bool(t.get("circuits"))
            if t.get("name"):
                names.append(t["name"])
            kept = kept.simplify(SIMPLIFY_DEG, preserve_topology=True)
            props = {**slim(t), **ident, "kind": "line",
                     "voltage_raw": t.get("voltage"), "voltages_kv": kvs, "voltage_max_kv": vmax,
                     "sabah_location": status,
                     "mapped_way_km_in_sabah": round(in_km, 2),
                     "mapped_way_km_in_buffer_outside_sabah": round(out_km, 2),
                     "osm_way_km_total": round(geom_length_km(full), 2),
                     "geometry_clipped": not buffered.covers(full)}
            features.append({"type": "Feature", "properties": props, "geometry": round_geom(kept)})
            continue

        if p not in ("plant", "substation", "generator"):
            continue

        lon, lat, unc = bbox_center(pts)
        is_node = typ == "node"
        loc = classify_point(Point(lon, lat), sabah, buffered)
        if loc is None:
            st[f"{p}_dropped_outside_buffer"] += 1
            continue
        coord = {"coord_method": "osm_node" if is_node else "bbox_center",
                 "coord_approximate": not is_node,
                 "coord_uncertainty_m": 0 if is_node else unc,
                 "geometry_reduced_from": typ}
        base = {**ident, **coord, "sabah_location": loc}
        geom = {"type": "Point", "coordinates": [lon, lat]}

        if p == "plant":
            src, used = source_of(t)
            plants_by_src[src] += 1
            where["plant"][loc] += 1
            if t.get("name"):
                names.append(t["name"])
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "plant", "source": src, "source_tag_used": used}})

        elif p == "substation":
            st["substation_seen"] += 1
            kvs, amb, unp = parse_voltages(t.get("voltage"))
            vmax = max(kvs) if kvs else None
            if vmax is None:
                st["substation_no_usable_voltage"] += 1
                if not t.get("name"):
                    continue
            elif vmax < MIN_KV:
                st["substation_below_33kv"] += 1
                continue
            sub_kv[vmax if vmax is not None else "unknown"] += 1
            where["substation"][loc] += 1
            if t.get("name"):
                names.append(t["name"])
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "substation", "voltage_raw": t.get("voltage"),
                "voltages_kv": kvs, "voltage_max_kv": vmax}})

        elif p == "generator":
            st["generator_seen"] += 1
            raw = t.get("generator:output:electricity")
            mw, status = parse_output_mw(raw)
            src, used = source_of(t)
            keep, note = False, None
            if status == "ok" and mw >= MIN_GEN_MW:
                keep = True
            elif status == "unit_missing":
                st["generator_output_unit_missing"] += 1
                n = bare_number(raw)
                # Bare number: per OSM it is watts, but could be MW. Keep only if it
                # would be >= 1 MW read as MW AND the generator is named; flag it.
                if n is not None and n >= MIN_GEN_MW and t.get("name"):
                    keep, note = True, "output_unit_missing_kept_for_review"
            elif status == "unparsed":
                st["generator_output_unparsed"] += 1
            if not keep:
                st["generator_dropped_small_unrated_or_ambiguous"] += 1
                continue
            gen_by_src[src] += 1
            where["generator"][loc] += 1
            features.append({"type": "Feature", "geometry": geom, "properties": {
                **slim(t), **base, "kind": "generator", "source": src, "source_tag_used": used,
                "output_mw": mw, "output_raw": raw, "output_status": note or "ok"}})

    report = dict(stats=st, kv_inside=kv_inside, kv_buffer=kv_buffer, kv_ways=kv_ways,
                  line_cov=line_cov, plants_by_src=plants_by_src, gen_by_src=gen_by_src,
                  sub_kv=sub_kv, where=where, names=names,
                  n_found=len(found),
                  n_buffer_only_query=sum(1 for v in found.values() if v[1] == "buffer_query_only"))
    return features, report


# ----------------------------- main -----------------------------
def newest(label):
    files = sorted(RAW_DIR.glob(f"overpass_{label}_*.json"))
    if not files:
        raise SystemExit(f"no raw {label} file to reuse")
    return files[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--reuse-raw", action="store_true")
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    raws = {}
    if args.reuse_raw:
        for label in ("resolve", "boundary", "core", "buffer"):
            f = newest(label)
            raws[label] = json.loads(f.read_text())
            print(f"reused {f.name}")
        rid = pick_relation(raws["resolve"])
    else:
        print("1/4 resolving Sabah boundary relation ...")
        raws["resolve"] = overpass(q_resolve(), args.endpoint)
        rid = pick_relation(raws["resolve"])
        print(f"    relation id: {rid}")
        plan = [("boundary", q_boundary(rid)), ("core", q_core(rid)), ("buffer", q_buffer(rid))]
        for i, (label, q) in enumerate(plan, start=2):
            time.sleep(10)  # sequential and polite
            print(f"{i}/4 fetching {label} ...")
            raws[label] = overpass(q, args.endpoint)
        for label, js in raws.items():
            (RAW_DIR / f"overpass_{label}_{stamp}.json").write_text(json.dumps(js))

    sabah, _ = build_boundary(raws["boundary"])
    print(f"Sabah polygon: {sabah.geom_type}, ~{sabah.area * 111.32 * 111.32:.0f} km2 "
          "(rough, degree-space; sanity check only)")
    features, rep = build_dataset(raws, sabah)

    osm_ts = (raws["core"].get("osm3s") or {}).get("timestamp_osm_base", "unknown")
    fc = {"type": "FeatureCollection",
          "metadata": {
              "source": "OpenStreetMap via Overpass", "license": "ODbL 1.0",
              "attribution": "(c) OpenStreetMap contributors",
              "osm_base_timestamp": osm_ts, "fetched_utc": stamp,
              "endpoint": args.endpoint, "sabah_relation_id": rid,
              "area": "Sabah admin boundary (admin_level=4) + ~5 km buffer; features clipped to it",
              "filters": f"lines/cables >= {MIN_KV:g} kV (max of listed voltages); all plants; "
                         f"substations >= {MIN_KV:g} kV or named without voltage; generators >= "
                         f"{MIN_GEN_MW:g} MW; geometry simplified ~{SIMPLIFY_DEG} deg",
              "notes": ["Plant/substation/generator areas are reduced to the centre of their "
                        "bounding box (coord_approximate=true); not true centroids.",
                        "Line lengths are mapped way-km, not circuit-km.",
                        "found_via is query provenance only; sabah_location is the geographic label."]},
          "features": features}
    OUT.write_text(json.dumps(fc, separators=(",", ":")))
    size_mb = OUT.stat().st_size / 1e6

    # ---------- report: counts only ----------
    st = rep["stats"]
    print(f"\nOSM base timestamp: {osm_ts}")
    print(f"unique elements: {rep['n_found']} (returned only by buffer query: {rep['n_buffer_only_query']})")
    print("\nstats:")
    for k, v in sorted(st.items()):
        print(f"  {k}: {v}")
    print("\nfeature location labels (geometric, not query provenance):")
    for kind, c in rep["where"].items():
        print(f"  {kind}: {dict(c)}")
    print("\nLines >= 33 kV by MAX listed voltage. Units: mapped way-km (NOT circuit-km).")
    print("  kV   ways  way-km inside Sabah  way-km in 5 km buffer outside Sabah")
    for kv in sorted(rep["kv_ways"], reverse=True):
        print(f"  {kv:>5g} {rep['kv_ways'][kv]:>5} {rep['kv_inside'][kv]:>12.0f} {rep['kv_buffer'][kv]:>20.0f}")
    lc = rep["line_cov"]
    print(f"\nline tag coverage (of {lc['total']} kept ways): name={lc['name']} "
          f"operator={lc['operator']} circuits={lc['circuits']}")
    print("plants by source:", dict(rep["plants_by_src"]))
    print("generators kept by source:", dict(rep["gen_by_src"]))
    print("substations kept by max kV:", {str(k): v for k, v in sorted(rep["sub_kv"].items(), key=lambda x: str(x[0]))})
    kinds = Counter(f["properties"]["kind"] for f in features)
    print("\nfeatures written:", dict(kinds), f"total={len(features)}")
    print(f"output: {OUT.relative_to(ROOT)} = {size_mb:.2f} MB")
    if size_mb > 2:
        print("WARNING: over the ~2 MB target; raise SIMPLIFY_DEG or tighten filters")
    probes = ["Sepangar", "Kimanis", "Segaliud", "Kolopis", "Lahad Datu", "Sandakan", "Tawau", "Tenom",
              "Kalumpang", "Lawas", "Mengalong", "Sipitang", "Ranau", "Beaufort", "Kota Kinabalu",
              "Telipok", "Kota Belud", "Keningau", "Kudat", "Pangi"]
    low = [n.lower() for n in rep["names"]]
    print("\nname-probe hits among kept named features (existence check only):")
    for p_ in probes:
        print(f"  {p_}: {sum(p_.lower() in n for n in low)}")


if __name__ == "__main__":
    main()
