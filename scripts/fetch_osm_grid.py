#!/usr/bin/env python3
"""Phase 1: fetch Sabah's power grid from OpenStreetMap (Overpass) and filter it.

- Queries by the Sabah ADMINISTRATIVE BOUNDARY AREA (not a lat/lon bbox), plus a
  small buffer around the boundary so the Lawas (Sarawak) tie line shows.
- Saves the raw Overpass JSON to data/raw/ (gitignored).
- Writes data/osm_sabah_grid.geojson (voltage >= 33 kV lines/cables, plants,
  large generators, substations >= 33 kV), simplified, target < ~2 MB.
- Prints ONLY counts, voltage breakdown and coverage stats (never raw features).

Stdlib only. Usage:  python3 scripts/fetch_osm_grid.py [--reuse-raw] [--endpoint URL]
Data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "osm_sabah_grid.geojson"
DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
BUFFER_M = 5000          # buffer around the Sabah boundary
MIN_KV = 33.0
SIMPLIFY_DEG = 0.0003    # ~30 m Douglas-Peucker tolerance
MIN_GEN_MW = 1.0         # standalone generators below this are counted, not kept

# Area chosen by name + admin_level, so no hard-coded relation id.
SABAH = 'rel["boundary"="administrative"]["admin_level"="4"]["name"="Sabah"]'

QUERY_CORE = f"""
[out:json][timeout:300][maxsize:536870912];
{SABAH};
map_to_area->.sabah;
(
  nwr["power"~"^(plant|substation|generator)$"](area.sabah);
  way["power"~"^(line|cable)$"](area.sabah);
);
out geom tags;
"""

# Only lines/cables/plants/substations near the border (inside or outside Sabah).
QUERY_BUFFER = f"""
[out:json][timeout:300][maxsize:536870912];
{SABAH}->.sb;
way(r.sb)->.border;
(
  way["power"~"^(line|cable)$"](around.border:{BUFFER_M});
  nwr["power"~"^(plant|substation)$"](around.border:{BUFFER_M});
);
out geom tags;
"""


def overpass(query, endpoint, tries=3):
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                endpoint, data=data,
                headers={"User-Agent": "sabah-grid-atlas/0.1 (educational static atlas)"})
            with urllib.request.urlopen(req, timeout=400) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            last = e
            wait = 20 * (i + 1)
            print(f"  attempt {i+1} failed: {e}; retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit(f"Overpass failed: {last}")


# ---------- helpers ----------
def parse_kv(v):
    """Max voltage in kV from OSM 'voltage' ('132000', '275000;132000', '33 kV')."""
    if not v:
        return None
    best = None
    for part in re.split(r"[;,/]", str(v)):
        m = re.search(r"[\d.]+", part)
        if not m:
            continue
        x = float(m.group())
        if "kv" not in part.lower() and x >= 1000:
            x /= 1000.0
        best = x if best is None else max(best, x)
    return best


def parse_mw(v):
    if not v:
        return None
    m = re.search(r"([\d.]+)\s*(gw|mw|kw|w)?", str(v).lower())
    if not m:
        return None
    x = float(m.group(1))
    unit = m.group(2) or "w"
    return x * {"gw": 1000, "mw": 1, "kw": 1e-3, "w": 1e-6}[unit]


def hav_km(a, b):
    (lo1, la1), (lo2, la2) = a, b
    p = math.pi / 180
    h = (math.sin((la2 - la1) * p / 2) ** 2
         + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def length_km(coords):
    return sum(hav_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = dx * dx + dy * dy
    idx, dmax = 0, -1.0
    for i in range(1, len(pts) - 1):
        x0, y0 = pts[i]
        if norm == 0:
            d = math.hypot(x0 - x1, y0 - y1)
        else:
            t = max(0, min(1, ((x0 - x1) * dx + (y0 - y1) * dy) / norm))
            d = math.hypot(x0 - (x1 + t * dx), y0 - (y1 + t * dy))
        if d > dmax:
            idx, dmax = i, d
    if dmax > tol:
        return dp(pts[: idx + 1], tol)[:-1] + dp(pts[idx:], tol)
    return [pts[0], pts[-1]]


def geom_pts(el):
    """Return list of (lon, lat) for a way/relation/node element ('out geom')."""
    if el["type"] == "node":
        return [(el["lon"], el["lat"])]
    if el["type"] == "way":
        return [(p["lon"], p["lat"]) for p in el.get("geometry", []) if p]
    pts = []
    for m in el.get("members", []):
        for p in m.get("geometry", []) or []:
            if p:
                pts.append((p["lon"], p["lat"]))
    return pts


def centroid(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [round((min(xs) + max(xs)) / 2, 5), round((min(ys) + max(ys)) / 2, 5)]


KEEP_TAGS = ["name", "name:en", "operator", "power", "voltage", "circuits", "cables",
             "frequency", "location", "plant:source", "plant:method", "plant:output:electricity",
             "generator:source", "generator:method", "generator:output:electricity",
             "substation", "ref", "start_date", "construction", "proposed", "wikidata"]


def slim(tags):
    return {k: tags[k] for k in KEEP_TAGS if k in tags}


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--reuse-raw", action="store_true", help="skip fetch, use newest data/raw files")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raws = {}
    for label, q in (("core", QUERY_CORE), ("buffer", QUERY_BUFFER)):
        if args.reuse_raw:
            files = sorted(RAW_DIR.glob(f"overpass_{label}_*.json"))
            if not files:
                raise SystemExit(f"no raw {label} file to reuse")
            raws[label] = json.loads(files[-1].read_text())
            print(f"reused {files[-1].name}")
        else:
            print(f"fetching {label} ...")
            raws[label] = overpass(q, args.endpoint)
            (RAW_DIR / f"overpass_{label}_{stamp}.json").write_text(json.dumps(raws[label]))
            time.sleep(5)  # be polite between queries

    osm_ts = (raws["core"].get("osm3s") or {}).get("timestamp_osm_base", "unknown")
    core_ids = {(e["type"], e["id"]) for e in raws["core"]["elements"]}
    elements = {}
    for e in raws["core"]["elements"]:
        elements[(e["type"], e["id"])] = (e, False)
    for e in raws["buffer"]["elements"]:
        k = (e["type"], e["id"])
        if k not in elements:
            elements[k] = (e, True)   # only found via buffer

    stats = Counter()
    kv_len = defaultdict(float)
    kv_cnt = Counter()
    line_cov = Counter()
    plants_by_src = Counter()
    sub_kv = Counter()
    features = []
    names_seen = []

    for (typ, eid), (el, buf_only) in elements.items():
        t = el.get("tags", {})
        p = t.get("power")
        pts = geom_pts(el)
        if not pts:
            stats["no_geometry"] += 1
            continue
        base = {"osm_id": f"{typ}/{eid}", "in_buffer_only": buf_only}

        if p in ("line", "cable") and typ == "way":
            kv = parse_kv(t.get("voltage"))
            stats[f"{p}_total"] += 1
            if kv is None:
                stats["line_no_voltage_tag"] += 1
                continue
            if kv < MIN_KV:
                stats["line_below_33kv"] += 1
                continue
            L = length_km(pts)
            kv_len[kv] += L
            kv_cnt[kv] += 1
            line_cov["has_name"] += bool(t.get("name"))
            line_cov["has_operator"] += bool(t.get("operator"))
            line_cov["has_circuits"] += bool(t.get("circuits"))
            line_cov["total"] += 1
            if t.get("name"):
                names_seen.append(t["name"])
            simp = [[round(x, 5), round(y, 5)] for x, y in dp(pts, SIMPLIFY_DEG)]
            props = {**slim(t), **base, "voltage_kv": kv, "length_km": round(L, 2)}
            features.append({"type": "Feature", "properties": props,
                             "geometry": {"type": "LineString", "coordinates": simp}})

        elif p == "plant":
            src = t.get("plant:source", "unknown")
            plants_by_src[src] += 1
            stats["plant"] += 1
            if t.get("name"):
                names_seen.append(t["name"])
            features.append({"type": "Feature", "properties": {**slim(t), **base, "kind": "plant"},
                             "geometry": {"type": "Point", "coordinates": centroid(pts)}})

        elif p == "substation":
            kv = parse_kv(t.get("voltage"))
            stats["substation_total"] += 1
            if kv is None:
                stats["substation_no_voltage_tag"] += 1
                # keep named ones: voltage unknown but potentially major
                if not t.get("name"):
                    continue
            elif kv < MIN_KV:
                stats["substation_below_33kv"] += 1
                continue
            sub_kv[kv if kv is not None else "unknown"] += 1
            if t.get("name"):
                names_seen.append(t["name"])
            features.append({"type": "Feature",
                             "properties": {**slim(t), **base, "kind": "substation",
                                            "voltage_kv": kv},
                             "geometry": {"type": "Point", "coordinates": centroid(pts)}})

        elif p == "generator":
            stats["generator_total"] += 1
            mw = parse_mw(t.get("generator:output:electricity"))
            if mw is not None and mw >= MIN_GEN_MW:
                stats["generator_kept_>=1MW"] += 1
                features.append({"type": "Feature",
                                 "properties": {**slim(t), **base, "kind": "generator",
                                                "output_mw": round(mw, 3)},
                                 "geometry": {"type": "Point", "coordinates": centroid(pts)}})
            else:
                stats["generator_dropped_small_or_unrated"] += 1

    fc = {"type": "FeatureCollection",
          "metadata": {"source": "OpenStreetMap via Overpass", "license": "ODbL 1.0",
                       "attribution": "(c) OpenStreetMap contributors",
                       "osm_base_timestamp": osm_ts,
                       "fetched_utc": stamp,
                       "area": "Sabah admin boundary (admin_level=4) + 5 km buffer",
                       "filters": f"lines/cables >= {MIN_KV:g} kV; plants; substations >= {MIN_KV:g} kV "
                                  f"or named w/o voltage; generators >= {MIN_GEN_MW:g} MW; "
                                  f"geometry simplified {SIMPLIFY_DEG} deg; areas reduced to bbox-centre points"},
          "features": features}
    OUT.write_text(json.dumps(fc, separators=(",", ":")))
    size_mb = OUT.stat().st_size / 1e6

    # ---------- report (counts only) ----------
    print(f"\nOSM base timestamp: {osm_ts}")
    print(f"elements: core={len(raws['core']['elements'])} buffer={len(raws['buffer']['elements'])} "
          f"unique={len(elements)} (buffer-only={sum(1 for v in elements.values() if v[1])})")
    print("\nstats:")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")
    print("\nlines >= 33 kV by voltage (kV: segments, km):")
    for kv in sorted(kv_len, reverse=True):
        print(f"  {kv:g}: {kv_cnt[kv]} ways, {kv_len[kv]:.0f} km")
    print(f"\nline tag coverage (of {line_cov['total']}): name={line_cov['has_name']} "
          f"operator={line_cov['has_operator']} circuits={line_cov['has_circuits']}")
    print("\nplants by source:", dict(plants_by_src))
    print("substations kept by voltage kV:", {str(k): v for k, v in sorted(sub_kv.items(), key=lambda x: str(x[0]))})
    kinds = Counter(f["properties"].get("kind", "line") for f in features)
    print("\nfeatures written:", dict(kinds), f"total={len(features)}")
    print(f"output: {OUT.relative_to(ROOT)} = {size_mb:.2f} MB")
    if size_mb > 2:
        print("WARNING: over the ~2 MB target; raise SIMPLIFY_DEG or tighten filters")

    # Named-feature hits for known grid items (existence check only, no coordinates)
    probes = ["Sepangar", "Kimanis", "Segaliud", "Kolopis", "Lahad Datu", "Sandakan", "Tawau",
              "Tenom", "Kalumpang", "Lawas", "Mengalong", "Sipitang", "Ranau", "Beaufort",
              "Kota Kinabalu", "Telipok", "Kota Belud", "Keningau", "Kudat", "Pangi"]
    low = [n.lower() for n in names_seen]
    print("\nname-probe hits among kept named features:")
    for p_ in probes:
        print(f"  {p_}: {sum(p_.lower() in n for n in low)}")


if __name__ == "__main__":
    main()
