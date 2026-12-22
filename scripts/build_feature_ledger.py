#!/usr/bin/env python3
"""Build docs/feature_ledger.md from data/osm_sabah_grid.geojson.

Prints nothing but counts. The ledger lists every OSM feature next to what an
independent source says (if anything). The annotations below are the ONLY place
where research conclusions about individual plants live; each cites a SOURCES.md
id. Substations carry two SEPARATE columns: "Voltage tag vs 66 kV threshold" (from the OSM voltage
tag, using the ECoS Sabah Distribution Code threshold, S20) and "Name-indicated
role" (from SE-RAMP's glossary terms PMU/PPU, S01). Neither column establishes
asset ownership, function or the real voltage of an individual site.
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# osm_ref -> (status, independent evidence, discrepancy / note)
PLANTS = {
    "way/320403769": ("Operational", "S01 SE-RAMP 2040 map: 'SESB Tenom Pangi HEP' (existing, 2021)",
                      "OSM 72.56 MW vs a 66.9 MW label near it in SE-RAMP (label attribution ambiguous; nameplate vs dependable unknown)"),
    "way/399307612": ("Unverified", "S01 lists IPPs 'RPI' and 'RPII' (CCGT gas, 190.0 MW each) but no site names",
                      "OSM operator tag says 'Ranhill Powertron II'; match of this polygon to S01 'RPII' is inferred, not established. Not treated as a verified 190 MW plant"),
    "way/399307649": ("Unverified", "S01 lists IPPs 'RPI' and 'RPII' (CCGT gas, 190.0 MW each) but no site names",
                      "OSM operator tag says 'Ranhill Powertron'; match to S01 'RPI' is inferred, not established. Not treated as a verified 190 MW plant"),
    "relation/16204619": ("Unverified", "none",
                          "Relation 'Ranhill Powertron I & II' may duplicate the Teluk Salut and Rugading polygons; S01 label-to-site match unresolved"),
    "way/399307648": ("Operational", "S01: IPP 'SBPC' CCGT gas 100.0 MW", ""),
    "way/562298161": ("Operational", "S01: IPP 'SPR' CCGT gas 100.0 MW", "Full name of SPR not stated in S01"),
    "way/562298162": ("Operational", "S01: IPP 'KPSB' CCGT gas 285.0 MW",
                      "OSM operator 'Petronas' unverified; S01 names KPSB. A separate ~100 MW engine plant at Kimanis is reported by a vendor press release (S12) with no construction status: Unverified"),
    "way/562662602": ("Operational", "S01: 'SESB SJ Kubota' (diesel; 55.0 MW label)", "OSM 64 MW vs S01 55.0 MW; basis (nameplate/dependable) unknown"),
    "way/947011953": ("Operational", "S01: 'SESB SJ Tawau' (22.0 MW label)", "OSM 32.7 MW vs 22.0 MW; label attribution ambiguous"),
    "way/1088825442": ("Operational", "S01: 'SESB SJ Sandakan' (GT Batu Sapi & GT Gantisan, diesel 53.4 MW label)",
                       "OSM 36 MW / 'oil' vs 53.4 MW; S01 lists two gas turbines at two sites"),
    "way/1139085569": ("Operational", "S01: 'SESB SJ Patau2' CCGT/OCGT gas 70.9 MW label (Labuan)",
                       "OSM 103.4 MW vs 70.9 MW; basis unknown"),
    "way/1139085568": ("Operational", "S01 note 5: Serudong (33 MW) recommissioned in 2022", "OSM has no output tag"),
    "relation/15446327": ("Operational", "S01: LSS Tadau 50 MW (Suria 2.0 + Lumina 48.0)", ""),
}
UNVERIFIED_NOTE = "no independent source retrieved in this research pass"


def voltage_class(p):
    """Position of the OSM voltage tag relative to the 66 kV threshold in the ECoS Sabah
    Distribution Code s1.2.1 (SESB's Transmission System = 66 kV and above, owned and
    operated by SESB). s1.2.2 lets another distributor run a distribution system at
    132 kV and below, so the tag alone says nothing about ownership or system role."""
    kv = p.get("voltage_max_kv")
    if kv is None:
        return "No voltage tag"
    if kv >= 66:
        return f"OSM tag at or above 66 kV threshold ({kv:g} kV)"
    return f"OSM tag below 66 kV threshold ({kv:g} kV)"


def name_role(p):
    """Role suggested by the NAME only (S01 glossary). Unnamed or generic
    'Pencawang' sites get no role beyond 'substation, role not established'."""
    n = (p.get("name") or "").strip().lower()
    sub = str(p.get("substation"))
    if "termination" in sub:
        return "OSM tag says cable termination (not a full substation)", "OSM tag only"
    if n.startswith("pmu ") or n.startswith("pencawang masuk utama"):
        return "Name indicates PMU (main intake)", "S01 glossary: PMU = Pencawang Masuk Utama"
    if n.startswith("ppu ") or n.startswith("pencawang pembahagian utama") or n.startswith("pencawang pembahagi utama"):
        return "Name indicates PPU (main distribution)", "S01 glossary: PPU = Pencawang Pembahagian Utama"
    if n.startswith("pencawang") or n.startswith("pencanwang"):
        return "Name indicates a local 'Pencawang' (PE/PP); ratio and ownership not established", "Name only"
    return "Role not established", "None"


def main():
    fc = json.loads((ROOT / "data/osm_sabah_grid.geojson").read_text(encoding="utf-8"))
    by = collections.defaultdict(list)
    for f in fc["features"]:
        by[f["properties"]["kind"]].append(f["properties"])
    out = ["# Feature ledger: OSM claims vs independent sources",
           "",
           "Generated by `scripts/build_feature_ledger.py` from `data/osm_sabah_grid.geojson` (do not hand-edit).",
           "Status vocabulary: Operational / Under construction / Planned / Proposed / Historical / Unverified.",
           "An `Operational` here means an independent source lists the facility as existing in the source's year (see the S-id). It does not validate OSM coordinates, capacity or voltage.",
           "",
           f"## Plants ({len(by['plant'])})", "",
           "| OSM ref | OSM name | OSM source / output | Region | Status | Independent evidence | Discrepancy / note |",
           "|---|---|---|---|---|---|---|"]
    for p in sorted(by["plant"], key=lambda p: p["osm_ref"]):
        st, ev, note = PLANTS.get(p["osm_ref"], ("Unverified", "none", UNVERIFIED_NOTE))
        out.append(f"| {p['osm_ref']} | {p.get('name', '(unnamed)')} | {p.get('source')} / {p.get('plant:output:electricity')} | "
                   f"{p['area_location']} | {st} | {ev} | {note} |")
    out += ["", f"## Substations ({len(by['substation'])})", "",
            "Two independent columns. **Voltage tag vs 66 kV threshold** compares the OSM voltage tag with the ECoS Sabah Distribution Code (S20) definition of SESB's Transmission System (66 kV and above, owned and operated by SESB, s1.2.1); s1.2.2 allows another distributor to operate a distribution system at 132 kV and below, so a tag at or above 66 kV does not show ownership or system role. **Name-indicated role** comes only from the name (SE-RAMP glossary, S01). Neither establishes ownership, function or the true voltage of an individual site; OSM `substation=*` values are shown but not trusted.",
            "", "| OSM ref | Name | Tagged kV (raw) | OSM substation= | Voltage tag vs 66 kV threshold | Name-indicated role | Basis |", "|---|---|---|---|---|---|---|"]
    counts = collections.Counter()
    for p in sorted(by["substation"], key=lambda p: (-(p.get("voltage_max_kv") or 0), p.get("name") or "~", p["osm_ref"])):
        vc = voltage_class(p)
        r, b = name_role(p)
        counts[("voltage", vc.split(" (")[0])] += 1
        counts[("name", r.split(" (")[0])] += 1
        out.append(f"| {p['osm_ref']} | {p.get('name', '(unnamed)')} | {p.get('voltage_raw')} | {p.get('substation')} | {vc} | {r} | {b} |")
    out += ["", "Substation counts: "
            + "; ".join(f"{k[1]} = {v}" for k, v in sorted(counts.items(), key=lambda kv: (kv[0][0], -kv[1])))
            + ".", ""]
    out += ["", f"## Lines ({len(by['line'])})", "",
            "Per-way routes have no independent source in this pass. SESB's Transmission System is 66 kV and above by the ECoS Distribution Code (S20 s1.2.1); 66 kV ways are OSM-derived and individually unverified until a utility source confirms them. Counts by tagged maximum voltage:", "",
            "| Max tagged kV | Ways | Named | With operator | With circuits |", "|---|---|---|---|---|"]
    g = collections.defaultdict(list)
    for p in by["line"]:
        g[p.get("voltage_max_kv")].append(p)
    for kv in sorted(g, key=lambda k: -(k or 0)):
        v = g[kv]
        out.append(f"| {kv} | {len(v)} | {sum(1 for p in v if p.get('name'))} | {sum(1 for p in v if p.get('operator'))} | {sum(1 for p in v if p.get('circuits'))} |")
    (ROOT / "docs/feature_ledger.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in by.items()}, {f'{a}:{b}': v for (a, b), v in counts.items()})


if __name__ == "__main__":
    sys.exit(main())
