"""SYNTHETIC unit tests for fetch_osm_grid.py.

Hand-made inputs only. They check the code's logic; they say NOTHING about the real
OSM dataset, and passing them does not validate any extraction result.
Run from repo root:  python3 -I scripts/test_fetch_osm_grid.py
"""
import contextlib
import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shapely.geometry import GeometryCollection, LineString, MultiLineString, Point, box  # noqa: E402

import fetch_osm_grid as f  # noqa: E402

# Synthetic "Sabah" lon 116-117 lat 5-6; synthetic "Labuan" ~80 km west, outside Sabah's 5 km buffer.
SABAH = box(116.0, 5.0, 117.0, 6.0)
LABUAN = box(115.1, 5.2, 115.3, 5.4)
# Synthetic "Sarawak": east of Sabah, shares the x=117 border. Anything NOT in it (e.g. the strip
# south of lat 5, or north of lat 6.5) stands in for Brunei / Kalimantan.
SARAWAK = box(117.0, 4.0, 119.0, 6.5)
AREA = f.Area({"sabah": SABAH, "labuan": LABUAN}, {"sarawak": SARAWAK})


def way(i, tags, coords):
    return {"type": "way", "id": i, "tags": tags, "geometry": [{"lon": x, "lat": y} for x, y in coords]}


def node(i, lon, lat, tags):
    return {"type": "node", "id": i, "lon": lon, "lat": lat, "tags": tags}


def run(core, buffer_=(), area=AREA):
    return f.build_dataset({"core": {"elements": list(core)}, "buffer": {"elements": list(buffer_)}}, area)


def mem(role, x0, y0, x1, y1, split=False):
    """Closed rectangle as relation member(s); split=True gives four separate ways."""
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    g = lambda pts: [{"lon": x, "lat": y} for x, y in pts]  # noqa: E731
    if not split:
        return [{"type": "way", "role": role, "geometry": g(ring)}]
    return [{"type": "way", "role": role, "geometry": g(ring[i:i + 2])} for i in range(4)]


class BoundaryReconstruction(unittest.TestCase):
    def test_hole_is_subtracted(self):
        g, info = f.assemble_multipolygon(mem("outer", 0, 0, 10, 10, split=True) + mem("inner", 2, 2, 4, 4))
        self.assertAlmostEqual(g.area, 96.0)
        self.assertEqual((info["outer_rings"], info["inner_rings"], info["unclosed_or_invalid_pieces"]), (1, 1, 0))
        self.assertFalse(g.covers(Point(3, 3)))
        self.assertTrue(g.covers(Point(8, 8)))

    def test_multiple_outer_polygons(self):
        g, info = f.assemble_multipolygon(mem("outer", 0, 0, 4, 4) + mem("outer", 10, 10, 12, 12))
        self.assertEqual(g.geom_type, "MultiPolygon")
        self.assertAlmostEqual(g.area, 16 + 4)
        self.assertEqual(info["outer_rings"], 2)

    def test_island_inside_hole_is_restored(self):
        g, _ = f.assemble_multipolygon(mem("outer", 0, 0, 10, 10) + mem("inner", 2, 2, 8, 8)
                                       + mem("outer", 4, 4, 6, 6))
        self.assertAlmostEqual(g.area, 100 - 36 + 4)
        self.assertTrue(g.covers(Point(5, 5)))
        self.assertFalse(g.covers(Point(3, 3)))

    def test_hole_and_second_outer_together(self):
        g, _ = f.assemble_multipolygon(mem("outer", 0, 0, 10, 10) + mem("inner", 2, 2, 4, 4)
                                       + mem("outer", 20, 20, 22, 22))
        self.assertAlmostEqual(g.area, 96 + 4)

    def test_unclosed_outer_is_reported(self):
        members = mem("outer", 0, 0, 10, 10) + [{"type": "way", "role": "outer", "geometry": [
            {"lon": 50, "lat": 50}, {"lon": 51, "lat": 50}]}]
        g, info = f.assemble_multipolygon(members)
        self.assertGreater(info["unclosed_or_invalid_pieces"], 0)
        self.assertAlmostEqual(g.area, 100.0)

    def test_no_outer_gives_none(self):
        g, _ = f.assemble_multipolygon(mem("inner", 0, 0, 1, 1))
        self.assertIsNone(g)

    def test_region_selection(self):
        self.assertEqual(f.region_of({"boundary": "administrative", "admin_level": "4",
                                      "ISO3166-2": "MY-15", "name": "x"}), ("labuan", "iso"))
        self.assertEqual(f.region_of({"boundary": "administrative", "admin_level": "4",
                                      "name": "Sabah"}), ("sabah", "name"))
        self.assertEqual(f.region_of({"boundary": "administrative", "admin_level": "6",
                                      "name": "Sabah"}), (None, None))
        with self.assertRaises(SystemExit):
            f.choose_region_relations([("sabah", "iso", 1), ("sabah", "iso", 2), ("labuan", "iso", 3)])
        with self.assertRaises(SystemExit):
            f.choose_region_relations([("sabah", "iso", 1)])  # labuan missing


class Voltage(unittest.TestCase):
    def test_multi_voltage_preserved_and_max_derived(self):
        feats, _ = run([way(1, {"power": "line", "voltage": "132000;275000"}, [(116.2, 5.5), (116.4, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual((p["voltage_raw"], p["voltages_kv"], p["voltage_max_kv"]),
                         ("132000;275000", [132.0, 275.0], 275.0))
        self.assertTrue(p["voltage_tag_clean"])

    def test_ambiguous_and_unparsed_flags_on_features_and_report(self):
        feats, rep = run([
            way(1, {"power": "line", "voltage": "275"}, [(116.2, 5.5), (116.4, 5.5)]),
            way(2, {"power": "line", "voltage": "132000;abc"}, [(116.2, 5.6), (116.4, 5.6)]),
            way(3, {"power": "line", "voltage": "275000"}, [(116.2, 5.7), (116.4, 5.7)])])
        p = {x["properties"]["osm_id"]: x["properties"] for x in feats}
        self.assertTrue(p[1]["voltage_unit_ambiguous"])
        self.assertFalse(p[1]["voltage_tag_clean"])
        self.assertTrue(p[2]["voltage_partly_unparsed"])
        self.assertFalse(p[2]["voltage_tag_clean"])
        self.assertTrue(p[3]["voltage_tag_clean"])
        # report keeps flagged voltages out of the clean bucket
        self.assertIn((275.0, False), rep["ways"])
        self.assertIn((275.0, True), rep["ways"])
        self.assertEqual(rep["ways"][(275.0, True)], 1)
        text = f.report_text(rep, None)
        self.assertIn("NOT presented as transmission voltages", text)
        clean_section, flagged_section = text.split("AMBIGUOUS-UNIT")
        row = [ln for ln in clean_section.splitlines() if ln.strip().startswith("275 ")]
        self.assertEqual(len(row), 1)
        self.assertEqual(row[0].split()[1], "1")                       # one clean 275 kV way
        self.assertTrue(any(ln.strip().startswith("275 ") for ln in flagged_section.splitlines()))

    def test_bare_number_cannot_promote_a_distribution_substation(self):
        # '11000;433': 433 is almost certainly volts. Gate must use the explicit 11 kV.
        feats, rep = run([node(1, 116.5, 5.5, {"power": "substation", "voltage": "11000;433", "name": "LV"})])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["substation_below_33kv"], 1)
        _, vp = f.voltage_props("11000;433")
        self.assertEqual((vp["voltage_max_kv"], vp["voltage_max_basis"], vp["voltage_tag_clean"]), (11.0, "explicit", False))
        _, vp = f.voltage_props("275")                       # nothing explicit: ambiguous max, flagged
        self.assertEqual((vp["voltage_max_kv"], vp["voltage_max_basis"]), (275.0, "ambiguous_only"))
        _, vp = f.voltage_props("132000;33")                 # explicit 132 wins; tag still not clean
        self.assertEqual((vp["voltage_max_kv"], vp["voltage_tag_clean"]), (132.0, False))

    def test_voltageless_lines_in_study_area_are_counted(self):
        feats, rep = run([way(1, {"power": "line"}, [(116.2, 5.5), (116.4, 5.5)]),
                          way(2, {"power": "line"}, [(118.0, 5.5), (118.4, 5.5)])])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["line_no_usable_voltage"], 2)
        self.assertEqual(rep["stats"]["line_no_usable_voltage_IN_STUDY_AREA"], 1)
        self.assertGreater(rep["no_voltage_km"], 15)

    def test_substation_flags(self):
        feats, _ = run([node(1, 116.5, 5.5, {"power": "substation", "voltage": "33", "name": "S"})])
        p = feats[0]["properties"]
        self.assertTrue(p["voltage_unit_ambiguous"])
        self.assertFalse(p["voltage_tag_clean"])

    def test_missing_voltage_excluded_and_counted(self):
        feats, rep = run([way(1, {"power": "line"}, [(116.2, 5.5), (116.4, 5.5)])])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["line_no_usable_voltage"], 1)

    def test_units(self):
        self.assertEqual(f.parse_voltages("33 kV"), ([33.0], False, False))
        self.assertEqual(f.parse_voltages("33")[1], True)
        self.assertEqual(f.parse_voltages("abc"), ([], False, True))


class BoundaryClipping(unittest.TestCase):
    def test_crossing_way_clipped_and_flagged(self):
        feats, _ = run([way(1, {"power": "line", "voltage": "66000"}, [(116.5, 5.5), (118.0, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual(p["area_location"], "crosses_study_area_boundary")
        self.assertTrue(p["geometry_clipped"])
        self.assertLessEqual(max(c[0] for c in feats[0]["geometry"]["coordinates"]), 117.0 + f.BUFFER_DEG + 1e-4)

    def test_found_via_is_not_location(self):
        feats, _ = run([], [way(1, {"power": "line", "voltage": "132000"}, [(116.2, 5.5), (116.4, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual((p["found_via"], p["area_location"]), ("buffer_query_only", "inside_sabah"))
        feats, _ = run([way(2, {"power": "line", "voltage": "66000"}, [(117.01, 5.5), (117.03, 5.5)])])
        self.assertEqual((feats[0]["properties"]["found_via"], feats[0]["properties"]["area_location"]),
                         ("core_query", "buffer_zone_outside_study_area"))

    def test_beyond_buffer_dropped(self):
        feats, rep = run([way(1, {"power": "line", "voltage": "66000"}, [(118.0, 5.5), (118.5, 5.5)])])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["line_dropped_outside_buffer_or_degenerate"], 1)


class LabuanAndTie(unittest.TestCase):
    def test_labuan_features_are_included_explicitly(self):
        feats, _ = run([node(1, 115.2, 5.3, {"power": "plant", "name": "L", "plant:source": "diesel"}),
                        way(2, {"power": "line", "voltage": "66000"}, [(115.15, 5.3), (115.25, 5.3)])])
        self.assertEqual({x["properties"]["area_location"] for x in feats}, {"inside_labuan"})
        self.assertGreater(feats[1]["properties"]["mapped_way_km_in_labuan"], 0)
        # Sabah-only area would NOT have kept them (Labuan is outside Sabah's 5 km buffer)
        only_sabah = f.Area({"sabah": SABAH}, {"sarawak": SARAWAK})
        feats2, _ = run([node(1, 115.2, 5.3, {"power": "plant", "name": "L"})], area=only_sabah)
        self.assertEqual(feats2, [])

    def test_hv_tie_kept_to_40km_lv_clipped_at_5km(self):
        coords = [(116.8, 5.5), (117.3, 5.5)]   # ~33 km beyond the Sabah edge
        hv, _ = run([way(1, {"power": "line", "voltage": "275000"}, coords)])
        lv, _ = run([way(2, {"power": "line", "voltage": "66000"}, coords)])
        hp, lp = hv[0]["properties"], lv[0]["properties"]
        self.assertGreater(hp["tie_context_km"], 20)
        self.assertEqual(hp["tie_context_region"], "sarawak")
        self.assertEqual(lp["tie_context_km"], 0)
        self.assertGreater(hp["mapped_way_km_outside_study_area"], lp["mapped_way_km_outside_study_area"])

    def test_hv_way_not_touching_buffer_is_not_kept_even_within_tie_distance(self):
        feats, _ = run([way(1, {"power": "line", "voltage": "275000"}, [(117.2, 5.5), (117.3, 5.5)])])
        self.assertEqual(feats, [])   # other networks are not mapped


class TieGeometry(unittest.TestCase):
    HV = {"power": "line", "voltage": "275000"}

    def test_tie_zone_is_inside_sarawak_near_shared_border_only(self):
        self.assertGreater(AREA.border_km(), 100)                 # x=117, lat 5-6 ~ 111 km
        self.assertTrue(AREA.sarawak.covers(AREA.tie_zone))
        self.assertFalse(AREA.tie_zone.intersects(LABUAN))
        self.assertFalse(AREA.tie_zone.intersects(SABAH.buffer(-0.001)))   # none of it is inside Sabah

    def test_forty_km_does_not_extend_around_labuan(self):
        # 275 kV, ~33 km long, leaves Labuan westwards; never crosses into Sarawak
        feats, _ = run([way(1, self.HV, [(115.2, 5.3), (114.9, 5.3)])])
        p, xs = feats[0]["properties"], [c[0] for c in feats[0]["geometry"]["coordinates"]]
        self.assertEqual(p["tie_context_km"], 0)
        self.assertGreaterEqual(min(xs), 115.1 - f.BUFFER_DEG - 1e-4)       # clipped at the 5 km buffer
        self.assertTrue(p["geometry_clipped"])

    def test_hv_way_leaving_sabah_away_from_sarawak_is_clipped_at_5km(self):
        # 275 kV from Sabah south into the 'Kalimantan' strip (lat < 5): never touches Sarawak
        feats, _ = run([way(1, self.HV, [(116.5, 5.2), (116.5, 4.7)])])
        p, ys = feats[0]["properties"], [c[1] for c in feats[0]["geometry"]["coordinates"]]
        self.assertEqual(p["tie_context_km"], 0)
        self.assertGreaterEqual(min(ys), 5.0 - f.BUFFER_DEG - 1e-4)

    def test_tie_retained_only_inside_sarawak_not_in_neighbour(self):
        # crosses into Sarawak, then runs north out of it (lat > 6.5 = 'Brunei') : that part is dropped
        feats, _ = run([way(1, self.HV, [(116.8, 5.5), (117.2, 5.5), (117.2, 7.0)])])
        g = feats[0]["geometry"]
        coords = [c for part in (g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]) for c in part]
        self.assertLessEqual(max(c[1] for c in coords), 6.5 + 1e-4)
        self.assertGreater(feats[0]["properties"]["tie_context_km"], 0)

    def test_pinned_way_ids_override_the_crossing_rule(self):
        a = f.Area({"sabah": SABAH, "labuan": LABUAN}, {"sarawak": SARAWAK}, tie_way_ids={2})
        coords = [(116.8, 5.5), (117.3, 5.5)]
        feats, rep = run([way(1, self.HV, coords), way(2, self.HV, [(116.8, 5.7), (117.3, 5.7)])], area=a)
        p = {x["properties"]["osm_id"]: x["properties"] for x in feats}
        self.assertEqual(p[1]["tie_context_km"], 0)          # crosses, but not the pinned corridor
        self.assertGreater(p[2]["tie_context_km"], 20)
        self.assertEqual([c["osm_ref"] for c in rep["tie_candidates"]], ["way/2"])

    def test_without_sarawak_context_tie_is_disabled(self):
        a = f.Area({"sabah": SABAH, "labuan": LABUAN})
        feats, _ = run([way(1, self.HV, [(116.8, 5.5), (117.3, 5.5)])], area=a)
        self.assertEqual(feats[0]["properties"]["tie_context_km"], 0)
        self.assertIsNone(a.tie_zone)


class FacilityCoordinates(unittest.TestCase):
    C = [(0, 0), (10, 0), (10, 2), (2, 2), (2, 8), (10, 8), (10, 10), (0, 10), (0, 0)]

    def c_shape(self, close=True):
        pts = [(116.4 + x * 0.01, 5.4 + y * 0.01) for x, y in self.C]
        return pts if close else pts[:-1]

    def test_representative_point_inside_irregular_closed_way(self):
        feats, _ = run([way(1, {"power": "plant", "name": "C", "plant:source": "gas"}, self.c_shape())])
        p, g = feats[0]["properties"], feats[0]["geometry"]
        self.assertEqual(p["coord_method"], "representative_point")
        poly = f.facility_polygon(way(1, {}, self.c_shape()))
        self.assertTrue(poly.covers(Point(*g["coordinates"])))
        # the bbox centre would have fallen in the notch, outside the footprint
        lon, lat, _ = f.bbox_center(f.element_points(way(1, {}, self.c_shape())))
        self.assertFalse(poly.covers(Point(lon, lat)))

    def test_multipolygon_relation_with_hole(self):
        rel = {"type": "relation", "id": 5, "tags": {"power": "plant", "name": "R", "plant:source": "gas"},
               "members": mem("outer", 116.2, 5.2, 116.6, 5.8) + mem("inner", 116.3, 5.3, 116.5, 5.7)}
        feats, _ = run([rel])
        p = feats[0]["properties"]
        self.assertEqual((p["osm_type"], p["osm_id"], p["osm_ref"]), ("relation", 5, "relation/5"))
        self.assertEqual(p["coord_method"], "representative_point")
        poly = f.facility_polygon(rel)
        self.assertTrue(poly.covers(Point(*feats[0]["geometry"]["coordinates"])))   # not in the hole

    def test_open_way_falls_back_to_bbox_center(self):
        feats, _ = run([way(1, {"power": "plant", "name": "O", "plant:source": "gas"}, self.c_shape(close=False))])
        p = feats[0]["properties"]
        self.assertEqual(p["coord_method"], "bbox_center_fallback")
        self.assertTrue(p["coord_approximate"])
        self.assertFalse(hasattr(f, "centroid"))

    def test_node_is_not_claimed_as_surveyed(self):
        feats, _ = run([node(7, 116.5, 5.5, {"power": "substation", "voltage": "132000", "name": "S"})])
        p = feats[0]["properties"]
        self.assertEqual(p["coord_method"], "osm_node")
        self.assertFalse(p["coord_survey_grade"])
        self.assertIsNone(p["coord_uncertainty_m"])

    def test_source_fallback(self):
        self.assertEqual(f.source_of({"generator:source": "solar"}), ("solar", "generator:source"))
        self.assertEqual(f.source_of({"plant:source": "hydro", "generator:source": "solar"}), ("hydro", "plant:source"))
        self.assertEqual(f.source_of({}), ("unknown", None))
        feats, rep = run([node(3, 116.5, 5.5, {"power": "plant", "generator:source": "diesel"})])
        self.assertEqual(feats[0]["properties"]["source"], "diesel")


class GeometryRobustness(unittest.TestCase):
    def test_length_of_multi_and_collection(self):
        one = LineString([(0, 0), (0, 1)])
        km = f.geom_length_km(one)
        self.assertAlmostEqual(f.geom_length_km(MultiLineString([one, LineString([(1, 0), (1, 1)])])), 2 * km)
        gc = GeometryCollection([Point(0, 0), one, box(0, 0, 1, 1)])
        self.assertAlmostEqual(f.geom_length_km(gc), km)
        self.assertEqual(f.geom_length_km(Point(0, 0)), 0.0)
        self.assertEqual(f.geom_length_km(box(0, 0, 1, 1)), 0.0)

    def test_only_lines_extracts_from_mixed_geometry(self):
        gc = GeometryCollection([Point(0, 0), LineString([(0, 0), (0, 1)]), box(0, 0, 1, 1)])
        self.assertEqual(f.only_lines(gc).geom_type, "LineString")
        self.assertIsNone(f.only_lines(Point(0, 0)))
        self.assertIsNone(f.only_lines(GeometryCollection([Point(0, 0), box(0, 0, 1, 1)])))
        self.assertIsNone(f.only_lines(LineString()))

    def test_degenerate_point_touch_returns_none(self):
        area = f.Area({"sabah": box(0, 0, 1, 1)}, buffer_deg=0, tie_deg=0)
        self.assertIsNone(f.classify_line(LineString([(1, 1), (2, 2)]), area, 66.0))

    def test_reentering_way_serialises_as_multilinestring(self):
        # leaves Sabah's buffer to the east and comes back: clip yields two pieces
        feats, rep = run([way(1, {"power": "line", "voltage": "66000"},
                              [(116.5, 5.5), (116.9, 5.5), (118.0, 5.5), (118.0, 5.7), (116.9, 5.7), (116.5, 5.7)])])
        g = feats[0]["geometry"]
        self.assertEqual(g["type"], "MultiLineString")
        json.dumps(feats[0])  # serialisable
        self.assertGreater(feats[0]["properties"]["mapped_way_km_in_sabah"], 0)

    def test_round_geom_handles_collection(self):
        g = f.round_geom(GeometryCollection([Point(0.123456789, 1), LineString([(0, 0), (1, 1)])]))
        self.assertEqual(g["type"], "GeometryCollection")
        self.assertEqual(g["geometries"][0]["coordinates"], [0.12346, 1])
        json.dumps(g)


class Generators(unittest.TestCase):
    def test_output_parsing(self):
        self.assertEqual(f.parse_output_mw("5 MW"), (5.0, "ok"))
        self.assertEqual(f.parse_output_mw("500 kW"), (0.5, "ok"))
        self.assertEqual(f.parse_output_mw("15 MWp"), (15.0, "ok"))
        self.assertEqual(f.parse_output_mw("270 kWp"), (0.27, "ok"))
        self.assertEqual(f.parse_output_mw("yes"), (None, "unparsed"))
        self.assertEqual(f.parse_output_mw("100"), (None, "unit_missing"))
        self.assertEqual(f.parse_output_mw("n/a"), (None, "unparsed"))
        self.assertEqual(f.parse_output_mw(None), (None, "absent"))

    def test_missing_unit_not_silently_converted(self):
        def gen(i, out, name=None):
            t = {"power": "generator", "generator:source": "solar", "generator:output:electricity": out}
            if name:
                t["name"] = name
            return node(i, 116.5, 5.5, t)
        feats, rep = run([gen(1, "100", "Named"), gen(2, "100"), gen(3, "5 MW"), gen(4, "300 kW")])
        refs = {x["properties"]["osm_ref"]: x["properties"] for x in feats}
        self.assertEqual(set(refs), {"node/1", "node/3"})
        self.assertEqual(refs["node/1"]["output_status"], "output_unit_missing_kept_for_review")
        self.assertIsNone(refs["node/1"]["output_mw"])


def write_pbf(path, build, header_ts="2026-12-01T00:00:00Z"):
    """Write a synthetic PBF. build(add_node, add_way, add_rel, sq) populates it."""
    import osmium
    from osmium.osm import mutable
    h = osmium.io.Header()
    h.set("osmosis_replication_timestamp", header_ts)
    h.set("generator", "synthetic-test")
    w = osmium.SimpleWriter(str(path), 4194304, h, True)
    nid = [1000]

    def add_node(lon, lat, tags=None):
        nid[0] += 1
        w.add_node(mutable.Node(id=nid[0], location=(lon, lat), tags=tags or {}))
        return nid[0]

    def sq(x0, y0, x1, y1):
        ids = [add_node(x0, y0), add_node(x1, y0), add_node(x1, y1), add_node(x0, y1)]
        return ids + [ids[0]]

    build(add_node, lambda i, nodes, tags=None: w.add_way(mutable.Way(id=i, nodes=nodes, tags=tags or {})),
          lambda i, members, tags, version=None: w.add_relation(mutable.Relation(
              id=i, members=members, tags=tags, **({"version": version} if version else {}))), sq)
    w.close()


BOUNDARY = {"type": "boundary", "boundary": "administrative", "admin_level": "4"}


class PbfPath(unittest.TestCase):
    """Writes a tiny synthetic PBF with pyosmium and runs the real reader on it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "synthetic.osm.pbf"
        ids = {}

        def build(node, way, rel, sq):
            sabah_ring, hole_ring = sq(116, 5, 117, 6), sq(116.4, 5.4, 116.5, 5.5)
            labuan_ring, sarawak_ring = sq(115.1, 5.2, 115.3, 5.4), sq(117, 4, 119, 6.5)
            plant_outer, plant_inner = sq(116.2, 5.2, 116.3, 5.3), sq(116.22, 5.22, 116.25, 5.25)
            line_nodes = [node(116.6, 5.8), node(117.3, 5.8)]
            ids["sub"] = node(116.7, 5.7, {"power": "substation", "voltage": "132000;33000", "name": "Sub"})
            for wid, ring in ((1, sabah_ring), (2, hole_ring), (3, labuan_ring), (4, plant_outer),
                              (5, plant_inner), (7, sarawak_ring)):
                way(wid, ring)
            way(6, line_nodes, {"power": "line", "voltage": "275000", "name": "Tie"})
            rel(10, [("w", 1, "outer"), ("w", 2, "inner")], {**BOUNDARY, "name": "Sabah", "ISO3166-2": "MY-12"})
            rel(11, [("w", 3, "outer")], {**BOUNDARY, "name": "Labuan", "ISO3166-2": "MY-15"})
            rel(13, [("w", 7, "outer")], {**BOUNDARY, "name": "Sarawak", "ISO3166-2": "MY-13"})
            rel(12, [("w", 4, "outer"), ("w", 5, "inner")],
                {"type": "multipolygon", "power": "plant", "name": "MP Plant", "plant:source": "gas"})
        write_pbf(cls.path, build)
        cls.sub = ids["sub"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_header_timestamp(self):
        self.assertEqual(f.pbf_header_info(self.path)["osmosis_replication_timestamp"], "2026-12-01T00:00:00Z")

    def test_end_to_end(self):
        elements, boundary, cands, gaps = f.read_pbf(self.path)
        self.assertEqual(gaps["power_ways_skipped_missing_nodes"], 0)
        self.assertEqual(gaps["boundary_gaps"], [])
        picks = f.choose_region_relations(cands)
        self.assertEqual({k: v[0] for k, v in picks.items()}, {"sabah": 10, "labuan": 11, "sarawak": 13})
        geoms, infos = f.build_region_geometries(boundary, picks)
        self.assertEqual(infos["sabah"]["holes"], 1)               # Sabah hole reconstructed
        self.assertAlmostEqual(geoms["sabah"].area, 1.0 - 0.01)
        area = f.Area({k: geoms[k] for k in f.REGIONS}, {"sarawak": geoms["sarawak"]})
        feats, rep = f.build_dataset({"core": {"elements": elements}}, area, "pbf_extract")
        by = {x["properties"]["osm_ref"]: x["properties"] for x in feats}
        self.assertEqual(by["relation/12"]["coord_method"], "representative_point")
        self.assertEqual(by[f"node/{self.sub}"]["voltage_max_kv"], 132.0)
        self.assertEqual(by["way/6"]["area_location"], "crosses_study_area_boundary")
        self.assertGreater(by["way/6"]["tie_context_km"], 0)   # 275 kV Sabah->Sarawak tie kept
        self.assertTrue(all(p["found_via"] == "pbf_extract" for p in by.values()))
        self.assertEqual(f.assess_completeness(gaps, area)["status"], "NO_GAPS_DETECTED_IN_EXTRACT")

    def test_location_index_is_configurable(self):
        for idx in ("flex_mem", "sparse_mem_array"):
            els, _, _, gaps = f.read_pbf(self.path, idx)
            self.assertEqual(gaps["power_ways_skipped_missing_nodes"], 0)
            self.assertTrue(any(e["id"] == 6 for e in els))
        # pyosmium keeps a file-backed index open for the life of the process (Windows then cannot
        # delete it), so the disk-backed case runs in a child process.
        idxfile = Path(self.tmp.name) / "nodes.idx"
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import fetch_osm_grid as f; "
                "els = f.read_pbf(sys.argv[2], 'sparse_file_array,' + sys.argv[3])[0]; "
                "sys.exit(0 if any(e['id'] == 6 for e in els) else 1)")
        done = subprocess.run([sys.executable, "-I", "-c", code, str(Path(f.__file__).parent),
                               str(self.path), str(idxfile)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(idxfile.exists())
        idxfile.unlink()                      # must not be locked once the child has exited

    def test_peak_memory_probe(self):
        self.assertGreater(f.peak_rss_mb(), 1.0)


class PbfGaps(unittest.TestCase):
    """Missing node locations and missing boundary member ways must be counted, never silent."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "gappy.osm.pbf"

        def build(node, way, rel, sq):
            sabah_ring, labuan_ring = sq(116, 5, 117, 6), sq(115.1, 5.2, 115.3, 5.4)
            good = [node(116.2, 5.5), node(116.4, 5.5)]
            way(1, sabah_ring)
            way(3, labuan_ring)
            way(20, good + [999999], {"power": "line", "voltage": "132000", "name": "BrokenNear"})   # missing node
            way(21, good, {"power": "line", "voltage": "132000", "name": "Fine"})
            way(22, [999998, 999997], {"power": "line", "voltage": "132000"})                        # nothing resolvable
            bad_ring = [node(116.0, 5.0), 999996, node(116.0, 5.1)]
            way(30, bad_ring)                                              # boundary member with a missing node
            rel(10, [("w", 1, "outer"), ("w", 30, "outer"), ("w", 12345, "outer")],  # 12345 absent from file
                {**BOUNDARY, "name": "Sabah", "ISO3166-2": "MY-12"})
            rel(11, [("w", 3, "outer")], {**BOUNDARY, "name": "Labuan", "ISO3166-2": "MY-15"})
        write_pbf(cls.path, build)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        els, boundary, cands, g = f.read_pbf(self.path)
        refs = {e["id"] for e in els if e["type"] == "way"}
        self.assertEqual(refs, {21})                                        # 20 and 22 skipped, not half-kept
        self.assertEqual(g["power_ways_skipped_missing_nodes"], 2)
        self.assertEqual(g["missing_node_refs_in_power_ways"], 3)
        self.assertEqual(g["boundary_member_ways_skipped_missing_nodes"], 1)
        self.assertEqual(g["missing_node_refs_in_boundary_ways"], 1)
        self.assertEqual(g["boundary_member_ways_absent_from_file"], 1)
        self.assertEqual([x["region"] for x in g["boundary_gaps"]], ["sabah"])

    def test_assessment_is_incomplete_and_lists_reasons(self):
        els, boundary, cands, g = f.read_pbf(self.path)
        picks = f.choose_region_relations(cands)
        geoms, _ = f.build_region_geometries(boundary, picks)        # polygon built from what remains
        area = f.Area({k: geoms[k] for k in f.REGIONS})
        verdict = f.assess_completeness(g, area)
        self.assertEqual(verdict["status"], "INCOMPLETE")
        self.assertEqual(verdict["skipped_power_ways_near_study_area_count"], 1)   # way 20 has resolved nodes in Sabah
        self.assertEqual(verdict["skipped_power_ways_unlocatable"], 1)             # way 22
        self.assertTrue(any("boundary members missing" in r for r in verdict["reasons"]))

    def test_main_aborts_on_incomplete_boundary(self):
        argv = ["fetch_osm_grid.py", "--pbf", str(self.path), "--report", str(Path(self.tmp.name) / "r.json")]
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", argv), mock.patch.object(f, "OUT", Path(self.tmp.name) / "o.geojson"), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            f.main()
        self.assertIn("ABORT", str(cm.exception))
        self.assertIn("UNVERIFIED", err.getvalue())              # unrecorded provenance flagged loudly


REAL = f.ACCEPTED_BOUNDARY_EXCEPTIONS[0]
SNAP = {"pbf_sha256": REAL["applies_to_snapshot"]["pbf_sha256"],
        "pbf_header_timestamp": REAL["applies_to_snapshot"]["pbf_header_timestamp"],
        "pbf_file": REAL["applies_to_snapshot"]["pbf_file"]}


def gap(absent=(1120240919, 1120240920), rel=3879783, version=55, skipped=0, region="sabah"):
    return {"boundary_gaps": [{"region": region, "relation_id": rel,
                               "member_ways_skipped_missing_nodes": skipped,
                               "member_ways_absent_from_file": len(absent), "absent_way_ids": sorted(absent),
                               "skipped_way_ids": [], "relation_version": {"version": version, "timestamp": "x"}}]}


BOTH = {1120240919, 1120240920}


class BoundaryExceptions(unittest.TestCase):
    def test_registry_is_exactly_the_investigated_case(self):
        self.assertEqual(len(f.ACCEPTED_BOUNDARY_EXCEPTIONS), 1)
        self.assertEqual((REAL["relation_id"], sorted(REAL["absent_way_ids"])), (3879783, [1120240919, 1120240920]))
        self.assertEqual(REAL["applies_to_snapshot"]["relation_version"], 55)

    def test_both_accepted_ways_missing_is_accepted(self):
        d = f.evaluate_boundary_exceptions(gap(), BOTH, SNAP)
        self.assertEqual(d["status"], "COMPLETE_WITH_ACCEPTED_EXCEPTION")
        self.assertEqual(d["accepted_relation_ids"], {3879783})
        v = d["accepted"][0]["validated_against_this_run"]
        self.assertTrue(all(v[k] for k in ("pbf_sha256_matches", "pbf_header_timestamp_matches",
                                           "relation_version_matches", "absent_way_set_matches_exactly",
                                           "user_opted_in")))

    def test_no_gaps_is_plain_complete(self):
        self.assertEqual(f.evaluate_boundary_exceptions({"boundary_gaps": []}, set(), SNAP)["status"], "COMPLETE")

    def test_not_opted_in_is_rejected(self):
        d = f.evaluate_boundary_exceptions(gap(), set(), SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("not opted in", " ".join(d["rejected"][0]["reasons"]))

    def test_unexpected_third_missing_way_is_rejected(self):
        d = f.evaluate_boundary_exceptions(gap(absent=BOTH | {1120240921}), BOTH | {1120240921}, SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertTrue(any("never investigated" in e for e in d["errors"]))     # user cannot opt in a new id
        self.assertTrue(any("differ from the investigated set" in r for r in d["rejected"][0]["reasons"]))
        d2 = f.evaluate_boundary_exceptions(gap(absent=BOTH | {1120240921}), BOTH, SNAP)  # opt-in only the two
        self.assertEqual(d2["status"], "INCOMPLETE")
        self.assertEqual(d2["accepted"], [])

    def test_only_one_of_the_accepted_ways_missing_is_rejected(self):
        d = f.evaluate_boundary_exceptions(gap(absent={1120240919}), BOTH, SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("differ from the investigated set", " ".join(d["rejected"][0]["reasons"]))
        self.assertIn("fresh investigation", " ".join(d["rejected"][0]["reasons"]))

    def test_different_relation_version_is_rejected(self):
        d = f.evaluate_boundary_exceptions(gap(version=56), BOTH, SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("version 56 differs from investigated 55", " ".join(d["rejected"][0]["reasons"]))

    def test_different_pbf_timestamp_or_hash_is_rejected(self):
        d = f.evaluate_boundary_exceptions(gap(), BOTH, {**SNAP, "pbf_header_timestamp": "2026-12-20T00:00:00Z"})
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("header timestamp", " ".join(d["rejected"][0]["reasons"]))
        d = f.evaluate_boundary_exceptions(gap(), BOTH, {**SNAP, "pbf_sha256": "0" * 64})
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("SHA-256 differs", " ".join(d["rejected"][0]["reasons"]))
        # a renamed file with the SAME hash/timestamp is still the same snapshot
        self.assertEqual(f.evaluate_boundary_exceptions(gap(), BOTH, {**SNAP, "pbf_file": "renamed.pbf"})["status"],
                         "COMPLETE_WITH_ACCEPTED_EXCEPTION")

    def test_other_relation_or_skipped_nodes_never_accepted(self):
        d = f.evaluate_boundary_exceptions(gap(rel=4521286, region="labuan"), BOTH, SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("no investigated exception exists", " ".join(d["rejected"][0]["reasons"]))
        d = f.evaluate_boundary_exceptions(gap(skipped=1), BOTH, SNAP)
        self.assertEqual(d["status"], "INCOMPLETE")
        self.assertIn("never acceptable", " ".join(d["rejected"][0]["reasons"]))

    def test_four_separate_status_fields(self):
        acc = f.evaluate_boundary_exceptions(gap(), BOTH, SNAP)
        st = f.coverage_statuses(acc, {"status": "NO_GAPS_DETECTED_IN_EXTRACT"},
                                 {"integrity": "UNVERIFIED_NO_DOWNLOAD_RECORD"})
        self.assertEqual(st, {"boundary_coverage_status": "COMPLETE_WITH_ACCEPTED_EXCEPTION",
                              "extraction_coverage_status": "COMPLETE_WITHIN_SOURCE_COVERAGE",
                              "pbf_integrity_status": "UNVERIFIED", "osm_mapping_completeness": "UNKNOWN"})
        rej = f.evaluate_boundary_exceptions(gap(version=56), BOTH, SNAP)
        self.assertEqual(f.coverage_statuses(rej, {"status": "NO_GAPS_DETECTED_IN_EXTRACT"},
                                             {"integrity": "MD5_VERIFIED"})["extraction_coverage_status"], "INCOMPLETE")
        self.assertEqual(f.coverage_statuses(acc, {"status": "NO_GAPS_DETECTED_IN_EXTRACT"},
                                             {"integrity": "MD5_VERIFIED"})["pbf_integrity_status"], "MD5_VERIFIED")

    def test_accepted_relation_is_not_reported_as_incomplete_but_other_gaps_still_are(self):
        g = {**gap(), "skipped_power_ways": [], "power_relation_member_ways_absent_or_skipped": 0}
        area = f.Area({"sabah": SABAH, "labuan": LABUAN})
        self.assertEqual(f.assess_completeness(g, area, {3879783})["status"], "NO_GAPS_DETECTED_IN_EXTRACT")
        self.assertEqual(f.assess_completeness(g, area)["status"], "INCOMPLETE")
        g["power_relation_member_ways_absent_or_skipped"] = 2
        self.assertEqual(f.assess_completeness(g, area, {3879783})["status"], "INCOMPLETE")


class ExceptionEndToEnd(unittest.TestCase):
    """Real main() on a synthetic PBF whose Sabah relation lacks two ways (901, 902)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.path = cls.dir / "exc.osm.pbf"

        def build(node, way, rel, sq):
            sabah, labuan, sarawak = sq(116, 5, 117, 6), sq(115.1, 5.2, 115.3, 5.4), sq(117, 4, 119, 6.5)
            for wid, ring in ((1, sabah), (3, labuan), (7, sarawak)):
                way(wid, ring)
            way(6, [node(116.6, 5.8), node(117.3, 5.8)], {"power": "line", "voltage": "275000", "name": "Tie"})
            rel(10, [("w", 1, "outer"), ("w", 901, "outer"), ("w", 902, "outer")],
                {**BOUNDARY, "name": "Sabah", "ISO3166-2": "MY-12"}, version=7)
            rel(11, [("w", 3, "outer")], {**BOUNDARY, "name": "Labuan", "ISO3166-2": "MY-15"})
            rel(13, [("w", 7, "outer")], {**BOUNDARY, "name": "Sarawak", "ISO3166-2": "MY-13"})
        write_pbf(cls.path, build)
        cls.sha = f.sha256(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def entry(self, **over):
        e = copy.deepcopy(REAL)
        e.update(relation_id=10, absent_way_ids=[901, 902])
        e["applies_to_snapshot"].update(pbf_file="exc.osm.pbf", pbf_sha256=self.sha,
                                        pbf_header_timestamp="2026-12-01T00:00:00Z", relation_version=7)
        for k, v in over.items():
            e["applies_to_snapshot"][k] = v
        return e

    def run_main(self, args, entry):
        argv = ["fetch_osm_grid.py", "--pbf", str(self.path), "--report", str(self.dir / "report.json")] + args
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", argv), mock.patch.object(f, "OUT", self.dir / "out.geojson"), \
                mock.patch.object(f, "ACCEPTED_BOUNDARY_EXCEPTIONS", [entry]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            f.main()
        return out.getvalue(), err.getvalue()

    def test_accepted_exception_in_final_report_and_output(self):
        out, err = self.run_main(["--accepted-absent-boundary-ways", "901,902"], self.entry())
        rep = json.loads((self.dir / "report.json").read_text(encoding="utf-8"))
        st = rep["coverage_statuses"]
        self.assertEqual(st, {"boundary_coverage_status": "COMPLETE_WITH_ACCEPTED_EXCEPTION",
                              "extraction_coverage_status": "COMPLETE_WITHIN_SOURCE_COVERAGE",
                              "pbf_integrity_status": "UNVERIFIED", "osm_mapping_completeness": "UNKNOWN"})
        for k, v in st.items():
            self.assertEqual(rep["metadata"][k], v)                        # also in the dataset metadata
        exc = rep["accepted_boundary_exceptions"][0]
        self.assertEqual((exc["relation_id"], exc["absent_way_ids"]), (10, [901, 902]))
        self.assertEqual(exc["investigated_osm_versions"]["way/1120240919"]["version"], 5)
        self.assertEqual(exc["investigated_osm_versions"]["relation/3879783"]["version"], 55)
        self.assertTrue(all(u.startswith("https://api.openstreetmap.org/") for u in exc["source_urls"]))
        self.assertIn("SEPARATE OFFSHORE OUTER RING", exc["finding"])
        self.assertIn("not a confirmation of legal", exc["finding"])
        self.assertEqual((exc["ring_area_km2_approx"], exc["min_distance_to_main_polygon_km_approx"]), (10050, 175))
        self.assertFalse(exc["intersects_5km_study_buffer"])
        cmp_ = exc["feature_comparison_38_vs_40_ways"]
        self.assertEqual((cmp_["extracted_features_with_38_way_polygon"], cmp_["features_with_changed_label_km_or_geometry"]),
                         (290, 0))
        snap = exc["applies_to_snapshot"]                                   # snapshot recorded + validated now
        self.assertEqual((snap["pbf_sha256"], snap["pbf_header_timestamp"]), (self.sha, "2026-12-01T00:00:00Z"))
        self.assertTrue(exc["validated_against_this_run"]["pbf_sha256_matches"])
        self.assertEqual(rep["metadata"]["pbf_sha256"], self.sha)
        self.assertEqual(rep["metadata"]["pbf_header"]["osmosis_replication_timestamp"], "2026-12-01T00:00:00Z")
        self.assertTrue(any("outside the Geofabrik extract coverage cannot be assessed" in x for x in rep["coverage_limits"]))
        self.assertIn("outside the Geofabrik extract coverage cannot be assessed", out)      # warning preserved
        self.assertIn("ACCEPTED BOUNDARY EXCEPTION", err)
        self.assertEqual(json.loads((self.dir / "out.geojson").read_text(encoding="utf-8"))["metadata"]["boundary_coverage_status"],
                         "COMPLETE_WITH_ACCEPTED_EXCEPTION")

    def test_aborts_without_opt_in(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_main([], self.entry())
        self.assertIn("not opted in", str(cm.exception))

    def test_aborts_on_snapshot_or_version_mismatch(self):
        for over, text in (({"pbf_sha256": "0" * 64}, "SHA-256 differs"),
                           ({"pbf_header_timestamp": "2026-12-19T21:20:56Z"}, "header timestamp"),
                           ({"relation_version": 8}, "version 7 differs from investigated 8")):
            with self.assertRaises(SystemExit) as cm:
                self.run_main(["--accepted-absent-boundary-ways", "901,902"], self.entry(**over))
            self.assertIn(text, str(cm.exception))
            self.assertIn("fresh investigation", str(cm.exception))

    def test_cannot_accept_a_way_that_was_never_investigated(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_main(["--accepted-absent-boundary-ways", "901,902,903"], self.entry())
        self.assertIn("never investigated", str(cm.exception))


class FakeResp:
    def __init__(self, data, content_length="auto", fail_after=None):
        self.data, self.pos, self.fail_after = data, 0, fail_after
        self.headers = {"Last-Modified": "Sat, 19 Dec 2026 21:00:00 GMT",
                        "Content-Length": str(len(data)) if content_length == "auto" else content_length}
        self.headers = {k: v for k, v in self.headers.items() if v is not None}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        if self.fail_after is not None and self.pos >= self.fail_after:
            raise ConnectionResetError("simulated interruption")
        end = len(self.data) if n < 0 else min(self.pos + n, len(self.data))
        if self.fail_after is not None:
            end = min(end, self.fail_after)
        chunk, self.pos = self.data[self.pos:end], end
        return chunk


class Download(unittest.TestCase):
    DATA = b"x" * 5000

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self.tmp.name) / "d" / "x.osm.pbf"

    def tearDown(self):
        self.tmp.cleanup()

    def opener(self, md5="auto", resp=None):
        good = hashlib.md5(self.DATA).hexdigest()

        def op(req, timeout=None):
            if req.full_url.endswith(".md5"):
                if md5 is None:
                    raise urllib.error.URLError("sidecar unavailable")
                return FakeResp(((good if md5 == "auto" else md5) + "  x.osm.pbf\n").encode())
            return resp or FakeResp(self.DATA)
        return op

    def leftovers(self):
        return sorted(p.name for p in self.dest.parent.glob("*")) if self.dest.parent.exists() else []

    def test_verified_download_promoted_with_hashes(self):
        meta = f.download_pbf(self.dest, "http://h/x.osm.pbf", self.opener(), chunk=700)
        self.assertEqual(self.dest.read_bytes(), self.DATA)
        self.assertEqual(meta["integrity"], "MD5_VERIFIED")
        self.assertEqual(meta["sha256"], hashlib.sha256(self.DATA).hexdigest())
        self.assertEqual(meta["sha256"], f.sha256(self.dest))
        self.assertEqual(f.load_integrity(self.dest)["integrity"], "MD5_VERIFIED")
        self.assertEqual(self.leftovers(), ["x.osm.pbf", "x.osm.pbf.meta.json"])

    def test_checksum_mismatch_deletes_part_and_never_promotes(self):
        with self.assertRaises(f.DownloadError):
            f.download_pbf(self.dest, "http://h/x.osm.pbf", self.opener(md5="0" * 32))
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.leftovers(), [])

    def test_interrupted_download_cleans_up_and_keeps_previous_file(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(b"previous good file")
        with self.assertRaises(ConnectionResetError):
            f.download_pbf(self.dest, "http://h/x.osm.pbf",
                           self.opener(resp=FakeResp(self.DATA, fail_after=1500)), chunk=700)
        self.assertEqual(self.dest.read_bytes(), b"previous good file")
        self.assertEqual(self.leftovers(), ["x.osm.pbf"])           # no .part left behind

    def test_truncated_download_rejected(self):
        with self.assertRaises(f.DownloadError):
            f.download_pbf(self.dest, "http://h/x.osm.pbf",
                           self.opener(resp=FakeResp(self.DATA, content_length="999999")))
        self.assertEqual(self.leftovers(), [])

    def test_expected_sha256_mismatch_never_replaces_existing_file(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(b"pinned snapshot")
        with self.assertRaises(f.DownloadError):
            f.download_pbf(self.dest, "http://h/x.osm.pbf", self.opener(), expected_sha256="0" * 64)
        self.assertEqual(self.dest.read_bytes(), b"pinned snapshot")
        self.assertEqual(self.leftovers(), ["x.osm.pbf"])

    def test_missing_checksum_sidecar_is_loud_and_marked_unverified(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            meta = f.download_pbf(self.dest, "http://h/x.osm.pbf", self.opener(md5=None))
        self.assertEqual(meta["integrity"], "UNVERIFIED_NO_CHECKSUM")
        self.assertIn("UNVERIFIED", err.getvalue())
        self.assertIn("WARNING", err.getvalue())
        self.assertEqual(meta["sha256"], hashlib.sha256(self.DATA).hexdigest())   # still recorded
        self.assertEqual(f.load_integrity(self.dest)["integrity"], "UNVERIFIED_NO_CHECKSUM")
        self.assertEqual(self.leftovers(), ["x.osm.pbf", "x.osm.pbf.meta.json"])


class PeakMemory(unittest.TestCase):
    """Memory reporting is diagnostic only: it must never stop an extraction."""

    def test_linux_value_is_kilobytes_converted_to_mb(self):
        fake = mock.Mock(RUSAGE_SELF=0)
        fake.getrusage.return_value = mock.Mock(ru_maxrss=2048)
        with mock.patch.object(f.sys, "platform", "linux"), mock.patch.dict(sys.modules, {"resource": fake}):
            self.assertEqual(f.peak_rss_mb(), 2.0)

    def test_unavailable_probe_returns_none(self):
        with mock.patch.object(f.sys, "platform", "linux"), mock.patch.dict(sys.modules, {"resource": None}):
            self.assertIsNone(f.peak_rss_mb())

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_windows_peak_tracks_allocations(self):
        before = f.peak_rss_mb()
        block = b"x" * (int(before + 64) * 1024 * 1024)
        self.assertGreater(f.peak_rss_mb(), before + 32)
        del block


class SnapshotSafety(unittest.TestCase):
    """The committed dataset is only replaced from a different PBF on explicit request."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.path, self.out, self.report = self.dir / "s.osm.pbf", self.dir / "out.geojson", self.dir / "r.json"

        def build(node, way, rel, sq):
            for wid, ring in ((1, sq(116, 5, 117, 6)), (3, sq(115.1, 5.2, 115.3, 5.4)), (7, sq(117, 4, 119, 6.5))):
                way(wid, ring)
            way(6, [node(116.6, 5.8), node(117.3, 5.8)], {"power": "line", "voltage": "275000"})
            for rid, wid, name, iso in ((10, 1, "Sabah", "MY-12"), (11, 3, "Labuan", "MY-15"),
                                        (13, 7, "Sarawak", "MY-13")):
                rel(rid, [("w", wid, "outer")], {**BOUNDARY, "name": name, "ISO3166-2": iso})
        write_pbf(self.path, build)
        self.sha = f.sha256(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *extra):
        argv = ["fetch_osm_grid.py", "--pbf", str(self.path), "--report", str(self.report), *extra]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(f, "OUT", self.out), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            f.main()

    def existing(self, sha):
        text = json.dumps({"type": "FeatureCollection", "metadata": {"pbf_sha256": sha}, "features": []})
        self.out.write_text(text, encoding="utf-8")
        return text

    def test_expected_checksum_match_is_accepted_but_stays_unverified(self):
        self.run_main("--expected-sha256", self.sha.upper())
        meta = json.loads(self.out.read_text(encoding="utf-8"))["metadata"]
        self.assertEqual(meta["expected_sha256"], self.sha)
        self.assertEqual(meta["pbf_integrity_status"], "UNVERIFIED")

    def test_expected_checksum_mismatch_writes_nothing(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_main("--expected-sha256", "0" * 64)
        self.assertIn("SHA-256", str(cm.exception))
        self.assertFalse(self.out.exists() or self.report.exists())

    def test_different_snapshot_is_refused(self):
        before = self.existing("0" * 64)
        with self.assertRaises(SystemExit) as cm:
            self.run_main()
        self.assertIn("--replace-snapshot", str(cm.exception))
        self.assertEqual(self.out.read_text(encoding="utf-8"), before)
        self.assertFalse(self.report.exists())

    def test_different_snapshot_replaced_only_on_request(self):
        self.existing("0" * 64)
        self.run_main("--replace-snapshot")
        self.assertEqual(json.loads(self.out.read_text(encoding="utf-8"))["metadata"]["pbf_sha256"], self.sha)

    def test_same_snapshot_regenerates(self):
        self.existing(self.sha)
        self.run_main()
        self.assertTrue(self.report.exists())

    def test_probe_failure_does_not_stop_extraction(self):
        with mock.patch.object(f, "peak_rss_mb", lambda: None):
            self.run_main()
        self.assertIsNone(json.loads(self.report.read_text(encoding="utf-8"))
                          ["metadata"]["performance"]["peak_rss_mb"])

    def test_download_url_can_name_a_dated_file(self):
        url = "https://example.invalid/x-261219.osm.pbf"
        with mock.patch.object(f, "download_pbf", side_effect=f.DownloadError("stop")) as dl:
            with self.assertRaises(f.DownloadError):
                self.run_main("--download", "--pbf-url", url, "--expected-sha256", self.sha)
        self.assertEqual(dl.call_args.args[1], url)
        self.assertEqual(dl.call_args.kwargs["expected_sha256"], self.sha)

    def test_stale_download_record_does_not_verify_another_file(self):
        side = self.path.with_name(self.path.name + ".meta.json")
        side.write_text(json.dumps({"integrity": "MD5_VERIFIED", "sha256": "0" * 64}), encoding="utf-8")
        self.assertEqual(f.load_integrity(self.path, self.sha)["integrity"], "UNVERIFIED_RECORD_MISMATCH")


if __name__ == "__main__":
    unittest.main(verbosity=1)
