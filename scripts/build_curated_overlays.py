#!/usr/bin/env python3
"""Build data/curated_overlays.json from the approved policy (docs/06-overlay-inclusion-policy.md).

Reads data/osm_sabah_grid.geojson (properties only; geometry is never copied) and
data/evidence_registry.json (per-plant evidence and the one operational exception).
Run:  python3 -I scripts/build_curated_overlays.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEOJSON = ROOT / "data" / "osm_sabah_grid.geojson"
REGISTRY = ROOT / "data" / "evidence_registry.json"
OUT = ROOT / "data" / "curated_overlays.json"

GEOM_AS_OF = "2026-12-19"  # Geofabrik PBF snapshot date (S18)
S01_URL = ("https://ecos.gov.my/sites/default/files/uploads/downloads/2023-09/"
           "SABAH%20ENERGY%20ROADMAP%20AND%20MASTER%20PLAN%202040%20%28SE-RAMP%202040%29.pdf")
S25_URL = "https://www.sabahbarunews.com/segerakan-projek-southern-link-fasa-1b-bernilai-rm1-4-bilion-armizan"
S06_URL = ("https://www.theborneopost.com/2026/06/28/ssml-strengthening-energy-security-"
           "building-more-resilient-grid-for-sabah/")

S44_URL = "https://www.st.gov.my/sites/default/files/2026-05/Maklumat-Prestasi-%26--Statistik-Industri-Pembekalan-Elektrik-Malaysia-2022.pdf#page=67"
S46_URL = "https://www.bernama.com/en/general/news.php?id=2641293"

TAG_CONFLICT = {"way/562731234", "way/1289261852"}

LAYERS = {
    "plants_se_ramp_listed": ("Plants listed in SE-RAMP 2040 (2021/22)", True,
        "Name-matched to plants SE-RAMP 2040 lists as existing in 2021/22. Not confirmation of current operation."),
    "substations_hv": ("OSM-mapped 132/275 kV substations", True,
        "OSM-tagged 132 or 275 kV. Role and ownership unverified."),
    "lines_275kv": ("OSM-mapped 275 kV lines", True, "Solid = OSM geometry. Status unverified."),
    "lines_132kv": ("OSM-mapped 132 kV lines", True, "Solid = OSM geometry. Status unverified."),
    "interconnection_sabah_sarawak": ("Sabah-Sarawak 275 kV interconnection (Lawas-Mengalong)", True,
        "OSM way named 'Lawas-Mengalong'. Power exchange began 13 Dec 2025; up to 50 MW as reported 24 Jan 2026 (S29)."),
    "plants_unmatched_gas": ("Powertron sites (2022–23 evidence)", False,
        "Rugading and Teluk Salut match historical records by name. Current operation unverified."),
    "plants_small_solar_unverified": ("Small solar / hybrid-island sites (OSM only)", False,
        "An OSM contributor mapped a solar site here. Existence, capacity and grid connection unverified."),
    "substations_66kv": ("OSM-tagged 66 kV substations (unverified)", False,
        "OSM voltage tag only; no utility source confirms a 66 kV asset at these sites."),
    "substations_ppu_named": ("Substations named PPU (main distribution)", False,
        "Name indicates a main distribution substation (S01 glossary). Capacity and ownership unknown."),
    "substations_tag_conflict": ("OSM substations with conflicting tags", False,
        "132 kV tag combined with a distribution or cable-termination substation tag."),
    "lines_66kv": ("OSM-tagged 66 kV lines (unverified)", False,
        "OSM voltage tag only; no utility source confirms a 66 kV asset on these lines."),
    "context_buffer_lines": ("Regional context lines (buffer zone)", False,
        "Outside the Sabah boundary (buffer). Regional context, not confirmed Sabah infrastructure."),
    "network_labuan": ("Labuan network", False,
        "Labuan is in project scope; ST retains regulatory oversight there (S33)."),
    "projects_ssml": ("Projects: Sabah Southern Madani Link (SSML)", False,
        "Reported project endpoints only. No route alignment is shown or implied. If a connector is ever "
        "drawn it must be labelled 'Visual connector \u2014 not a route alignment.'"),
}


def load_features():
    geo = json.loads(GEOJSON.read_text(encoding="utf-8"))
    meta = geo["metadata"]
    if (meta.get("osm_extract_timestamp", "")[:10] != GEOM_AS_OF or
            meta.get("pbf_sha256") != "b3e1ac357f244b9e90b59fbb63886bd958233bd6b747b3ae3d6a45bcffbcb753"):
        raise ValueError("Snapshot changed. Review S18, geometry dates and site labels before rebuilding.")
    return [f["properties"] for f in geo["features"]]


def osm_url(ref):
    return f"https://www.openstreetmap.org/{ref}"


def base(p, layer, rtype, name, default):
    ref = p["osm_ref"]
    tags = {k: p[k] for k in ("voltage_raw", "circuits", "operator", "substation", "plant:source",
                              "location", "ref") if p.get(k) not in (None, "")}
    if p["power"] == "line" or p["power"] == "cable":
        cnote = "OSM contributor-mapped geometry, not surveyed; simplified in data/osm_sabah_grid.geojson."
    elif p.get("coord_method") == "representative_point":
        cnote = ("OSM contributor-mapped polygon, not surveyed; marker is a representative point of the "
                 "polygon, not a site boundary.")
    else:
        cnote = "OSM contributor-mapped point, not surveyed."
    return {
        "id": "osm-" + ref.replace("/", "-"),
        "name": name,
        "type": rtype,
        "layer": layer,
        "default_visible": default,
        "status": "Unverified",
        "status_basis": "OSM tag only (S18); no independent source retrieved for this feature.",
        "status_as_of": None,
        "data_source": "OSM_Geometry",
        "geometry_as_of": GEOM_AS_OF,
        "evidence_confidence": "Low",
        "coordinate_accuracy_m": None,
        "coordinate_note": cnote,
        "source_ids": ["S18"],
        "source_url": osm_url(ref),
        "osm_ref": ref,
        "voltage_kv": p.get("voltages_kv") or None,
        "area_location": p["area_location"],
        "osm_tags": tags,
    }


def classify(p, reg):
    """Return (record|None, bucket) for one OSM feature, per docs/06-overlay-inclusion-policy.md."""
    ref, power, kv, area = p["osm_ref"], p["power"], p.get("voltage_max_kv"), p["area_location"]
    nm = p.get("name")
    exception = reg["operational_exception"]
    if power == "plant":
        plant = reg["plants"].get(ref, {})
        group = plant.get("curated_group")
        if group in ("se_ramp_listed", "unmatched_gas"):
            # Keep the existing optional layer ID for compatibility.
            listed = group == "se_ramp_listed"
            layer = "plants_se_ramp_listed" if listed else "plants_unmatched_gas"
            r = base(p, layer, "power_plant", nm, listed)
            sources = ["S01", "S18"] if listed else ["S44", "S45", "S18"]
            basis = ("SE-RAMP listed this plant in 2021/22 (S01)." if listed else plant["evidence"])
            if "capacity" in plant:
                r["capacity"] = plant["capacity"]
                if plant["capacity"]["source_id"] not in sources:
                    sources.append(plant["capacity"]["source_id"])
            r.update(status_basis=basis + " Current operation and output are unverified.",
                     status=plant["status"], status_as_of=plant["status_as_of"],
                     evidence_confidence="Medium", source_ids=sources,
                     source_url=S44_URL if "capacity" in plant else S01_URL,
                     note="Historical name match only. See the feature ledger for differences between sources.")
            return r, "default" if listed else "conditional"
        if group == "small_solar":
            r = base(p, "plants_small_solar_unverified", "power_plant", nm, False)
            r["note"] = "An OSM contributor mapped a solar site here. Existence, capacity and grid connection unverified (G03)."
            return r, "conditional"
        return None, "exclude"
    if power == "substation":
        iname = nm or "Unnamed OSM-mapped substation, role unverified"
        if ref in TAG_CONFLICT:
            r = base(p, "substations_tag_conflict", "substation", iname, False)
            r["note"] = ("Tag conflict: voltage tag 132 kV combined with substation="
                         + str(p.get("substation")) + ". Not shown as a normal transmission substation.")
            return r, "conditional"
        if kv in (275.0, 132.0):
            r = base(p, "substations_hv", "substation", iname, True)
            r["note"] = "Mapped high-voltage substation; role and ownership unverified."
            if nm and re.search(r"\bPMU\b|Masuk Utama", nm):
                r["note"] += " Name indicates a PMU (Pencawang Masuk Utama, main intake substation; S01 glossary, C14)."
                r["source_ids"] = ["S18", "S01"]
            return r, "default"
        if kv == 66.0 and not ("termination" in str(p.get("substation"))):
            r = base(p, "substations_66kv", "substation", iname, False)
            r["note"] = "OSM-tagged 66 kV; unverified (G10)."
            if nm and re.search(r"\bPMU\b", nm):
                r["note"] += " Name indicates a PMU (S01 glossary)."
                r["source_ids"] = ["S18", "S01"]
            return r, "conditional"
        if nm and re.search(r"\bPPU\b|Pembahagi\w* Utama", nm):
            r = base(p, "substations_ppu_named", "substation", iname, False)
            r["note"] = "Name indicates a main distribution substation (PPU; S01 glossary, C14). Capacity and ownership unknown."
            r["source_ids"] = ["S18", "S01"]
            return r, "conditional"
        return None, "exclude"
    # lines and cables
    rtype = "power_cable" if power == "cable" else "transmission_line"
    if ref == exception["osm_ref"]:
        r = base(p, "interconnection_sabah_sarawak", rtype, nm, True)
        r.update({k: v for k, v in exception.items() if k != "osm_ref"})
        return r, "default"
    if kv == 33.0:
        return None, "exclude"
    if kv == 66.0:
        r = base(p, "lines_66kv", rtype, f"OSM-mapped 66 kV {power} ({p['osm_ref']})", False)
        r["note"] = "OSM-tagged 66 kV; unverified (G10)."
        return r, "conditional"
    if kv in (275.0, 132.0):
        label = f"OSM-mapped {int(kv)} kV {power}" + (f" '{nm}'" if nm else "") + f" ({ref})"
        if area == "buffer_zone_outside_study_area":
            r = base(p, "context_buffer_lines", rtype, label, False)
            r["note"] = "Regional context outside the Sabah boundary; not confirmed Sabah infrastructure."
            return r, "conditional"
        if area == "inside_labuan":
            r = base(p, "network_labuan", rtype, label, False)
            r["note"] = "Labuan network layer."
            return r, "conditional"
        if area in ("inside_sabah", "crosses_study_area_boundary"):
            r = base(p, "lines_275kv" if kv == 275.0 else "lines_132kv", rtype, label, True)
            r["note"] = "OSM-mapped line; circuit count and ownership not established."
            return r, "default"
    return None, "exclude"


def supplemental():
    tawau = {
        "id": "supp-ssml-tawau-locality",
        "name": "Tawau (reported Phase 1B endpoint; terminal site unknown)",
        "type": "locality_marker",
        "layer": "projects_ssml",
        "default_visible": False,
        "status": "Planned",
        "status_basis": ("Phase 1B is reported as ending at Tawau; funding still awaited as reported 30 Nov "
                         "2026 (S25). The terminal substation site is not established; the June 2026 column "
                         "(S06) names PMU Kalumpang as the Phase 1B end, so the endpoint itself is disputed "
                         "between sources."),
        "status_as_of": "2026-11-30",
        "data_source": "Approximate",
        "geometry_as_of": "2026-12-20",
        "evidence_confidence": "Low",
        "coordinate_accuracy_m": None,
        "coordinate_note": ("Nominatim result for the town of Tawau (place=city node 676458200, town centre). "
                            "It is a locality marker only, not a substation or terminal site. No positional "
                            "accuracy is claimed; the result's bounding box is not an accuracy measure."),
        "source_ids": ["S25", "S06", "S37"],
        "source_url": S25_URL,
        "geometry": {"type": "Point", "coordinates": [117.8853310, 4.2435206]},
        "geocoding": {"log": "data/geocoding_log.json", "query": "Tawau", "osm_ref": "node/676458200",
                      "retrieved": "2026-12-20", "attribution": "\u00a9 OpenStreetMap contributors (ODbL), via Nominatim"},
        "note": "Locality marker, not the OSM 'Tawau' 132 kV substation.",
    }
    ssml_1a = {
        "id": "supp-ssml-phase-1a",
        "name": "SSML Phase 1A: Mengalong to Upper Padas (275 kV, about 60 km as reported)",
        "type": "project",
        "layer": "projects_ssml",
        "default_visible": False,
        "status": "Under_Construction",
        "status_basis": ("Project and federal soft-loan start reported as September 2025, target September "
                         "2028 (S25, S06). Bernama reported over 30% construction progress on 29 Nov 2026 (S46). "
                         "The physical installation start date is unconfirmed."),
        "status_as_of": "2026-11-30",
        "data_source": "Schematic_Reported",
        "geometry_as_of": None,
        "evidence_confidence": "Medium",
        "coordinate_accuracy_m": None,
        "coordinate_note": ("No geometry. The Upper Padas end could not be located defensibly by geocoder "
                            "(see geocoding log), so no connector is drawn. Start references the existing OSM "
                            "PMU Mengalong feature; no duplicate marker."),
        "source_ids": ["S25", "S06", "S46"],
        "source_url": S46_URL,
        "geometry": None,
        "endpoints": {"start_osm_ref": "way/1285211558", "end": None},
        "note": "Reported length is as reported, not a measured route. No alignment or waypoints are established.",
    }
    ssml_1b = {
        "id": "supp-ssml-phase-1b",
        "name": "SSML Phase 1B: Upper Padas to Tawau (275 kV, about 270 km as reported)",
        "type": "project",
        "layer": "projects_ssml",
        "default_visible": False,
        "status": "Planned",
        "status_basis": ("Funding (about RM1.4 billion) still awaited as reported on 30 Nov 2026, in remarks "
                         "by a political figure (S25). The utility CEO requested faster allocation on 29 Nov (S46)."),
        "status_as_of": "2026-11-30",
        "data_source": "Schematic_Reported",
        "geometry_as_of": None,
        "evidence_confidence": "Low",
        "coordinate_accuracy_m": None,
        "coordinate_note": ("No geometry. Upper Padas could not be located defensibly, so no connector is "
                            "drawn. The Tawau locality marker is a separate record."),
        "source_ids": ["S25", "S06", "S46"],
        "source_url": S25_URL,
        "geometry": None,
        "endpoints": {"start": None, "end_record_id": "supp-ssml-tawau-locality"},
        "note": ("Endpoint disagreement: the 30 Nov 2026 report (S25) says Phase 1B ends at Tawau; the 28 Jun 2026 column (S06) says PMU Kalumpang. "
                 "No alignment or waypoints are established. Do not combine with Phase 1A into a continuous 330 km line."),
    }
    return [tawau, ssml_1a, ssml_1b]


def main():
    feats = load_features()
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    recs, buckets = [], {"default": 0, "conditional": 0, "exclude": 0}
    for p in feats:
        r, b = classify(p, reg)
        buckets[b] += 1
        if r:
            recs.append(r)
    order = {"power_plant": 0, "substation": 1, "transmission_line": 2, "power_cable": 3}
    recs.sort(key=lambda r: (not r["default_visible"], order[r["type"]], r["layer"], r["osm_ref"]))
    recs += supplemental()
    doc = {
        "schema_version": "1.0",
        "title": "Sabah Grid Atlas curated overlays (2026 snapshot)",
        "generated_by": "scripts/build_curated_overlays.py",
        "policy": "docs/06-overlay-inclusion-policy.md",
        "disclaimer": ("Educational visualization compiled from public ECoS/SESB reports and OpenStreetMap. "
                       "Not official SESB engineering or survey GIS."),
        "attribution": "\u00a9 OpenStreetMap contributors (ODbL 1.0) for OSM-derived records",
        "osm_snapshot": {"date": GEOM_AS_OF, "source_id": "S18",
                         "geometry": "Not copied here; resolve osm_ref against data/osm_sabah_grid.geojson"},
        "note": ("The default-visible OSM-derived records are OSM-mapped infrastructure candidates plus ten "
                 "historically evidenced plant matches, not independently verified assets."),
        "date_formats": "status_as_of: YYYY-MM-DD, YYYY/YYYY (year-only evidence) or null (no status evidence)",
        "layers": {k: {"label": v[0], "default_visible": v[1], "description": v[2]} for k, v in LAYERS.items()},
        "records": recs,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("buckets", buckets, "records", len(recs))


if __name__ == "__main__":
    sys.exit(main())
