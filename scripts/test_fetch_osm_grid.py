"""SYNTHETIC unit tests for fetch_osm_grid.py.

These test the code's logic on hand-made inputs only. They say nothing about the
real OSM dataset: passing here does NOT validate the live extraction.
Run: python3 -I scripts/test_fetch_osm_grid.py   (from repo root)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shapely.geometry import box  # noqa: E402

import fetch_osm_grid as f  # noqa: E402

# Synthetic "Sabah": box lon 116-117, lat 5-6. Buffer is ~0.045 deg wide.
SABAH = box(116.0, 5.0, 117.0, 6.0)


def way(i, tags, coords):
    return {"type": "way", "id": i, "tags": tags,
            "geometry": [{"lon": x, "lat": y} for x, y in coords]}


def run(core, buffer_=()):
    return f.build_dataset({"core": {"elements": list(core)},
                            "buffer": {"elements": list(buffer_)}}, SABAH)


def by_id(features, ref):
    return next(x for x in features if x["properties"]["osm_ref"] == ref)


class Voltage(unittest.TestCase):
    def test_multi_voltage_preserved_and_max_derived(self):
        self.assertEqual(f.parse_voltages("132000;275000")[0], [132.0, 275.0])
        feats, _ = run([way(1, {"power": "line", "voltage": "132000;275000"},
                            [(116.2, 5.5), (116.4, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual(p["voltage_raw"], "132000;275000")
        self.assertEqual(p["voltages_kv"], [132.0, 275.0])
        self.assertEqual(p["voltage_max_kv"], 275.0)

    def test_units_and_ambiguity(self):
        self.assertEqual(f.parse_voltages("33 kV"), ([33.0], False, False))
        v, amb, _ = f.parse_voltages("33")
        self.assertEqual((v, amb), ([33.0], True))
        self.assertEqual(f.parse_voltages("abc"), ([], False, True))

    def test_missing_voltage_is_excluded_and_counted(self):
        feats, rep = run([way(1, {"power": "line"}, [(116.2, 5.5), (116.4, 5.5)])])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["line_no_usable_voltage"], 1)


class Boundary(unittest.TestCase):
    def test_crossing_way_is_clipped_and_flagged(self):
        # runs from inside Sabah far east out of the buffer
        feats, rep = run([way(1, {"power": "line", "voltage": "275000"},
                              [(116.5, 5.5), (118.0, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual(p["sabah_location"], "crosses_sabah_boundary")
        self.assertTrue(p["geometry_clipped"])
        xs = [c[0] for c in feats[0]["geometry"]["coordinates"]]
        self.assertLessEqual(max(xs), 117.0 + f.BUFFER_DEG + 1e-4)
        self.assertGreater(p["osm_way_km_total"], p["mapped_way_km_in_sabah"] + p["mapped_way_km_in_buffer_outside_sabah"])

    def test_buffer_zone_way_labelled_outside_even_if_core_returned_it(self):
        feats, _ = run([way(1, {"power": "line", "voltage": "275000"},
                            [(117.01, 5.5), (117.03, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual(p["sabah_location"], "buffer_zone_outside_sabah")
        self.assertEqual(p["found_via"], "core_query")

    def test_inside_way_found_only_by_buffer_query_is_still_inside(self):
        feats, _ = run([], [way(1, {"power": "line", "voltage": "132000"},
                                [(116.2, 5.5), (116.4, 5.5)])])
        p = feats[0]["properties"]
        self.assertEqual(p["found_via"], "buffer_query_only")
        self.assertEqual(p["sabah_location"], "inside_sabah")

    def test_way_beyond_buffer_dropped(self):
        feats, rep = run([way(1, {"power": "line", "voltage": "275000"},
                              [(118.0, 5.5), (118.5, 5.5)])])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["line_dropped_outside_buffer"], 1)

    def test_point_outside_buffer_dropped(self):
        feats, rep = run([{"type": "node", "id": 9, "lat": 5.5, "lon": 119.0,
                           "tags": {"power": "plant", "name": "X"}}])
        self.assertEqual(feats, [])
        self.assertEqual(rep["stats"]["plant_dropped_outside_buffer"], 1)


class Facilities(unittest.TestCase):
    def multipolygon(self):
        return {"type": "relation", "id": 5, "tags": {"power": "plant", "name": "Irregular",
                                                      "plant:source": "gas"},
                "members": [
                    {"type": "way", "role": "outer", "geometry": [
                        {"lon": 116.2, "lat": 5.2}, {"lon": 116.6, "lat": 5.2},
                        {"lon": 116.6, "lat": 5.3}, {"lon": 116.3, "lat": 5.3},
                        {"lon": 116.3, "lat": 5.8}, {"lon": 116.2, "lat": 5.8},
                        {"lon": 116.2, "lat": 5.2}]},
                    {"type": "way", "role": "inner", "geometry": [
                        {"lon": 116.22, "lat": 5.6}, {"lon": 116.25, "lat": 5.6},
                        {"lon": 116.25, "lat": 5.7}, {"lon": 116.22, "lat": 5.6}]}]}

    def test_irregular_multipolygon_uses_bbox_center_and_is_approximate(self):
        feats, _ = run([self.multipolygon()])
        p = feats[0]["properties"]
        self.assertEqual(p["coord_method"], "bbox_center")
        self.assertTrue(p["coord_approximate"])
        self.assertGreater(p["coord_uncertainty_m"], 0)
        self.assertEqual((p["osm_type"], p["osm_id"], p["osm_ref"]), ("relation", 5, "relation/5"))
        self.assertEqual(feats[0]["geometry"]["coordinates"], [116.4, 5.5])  # bbox centre of the outer ring
        self.assertFalse(hasattr(f, "centroid"))

    def test_node_is_exact(self):
        feats, _ = run([{"type": "node", "id": 7, "lat": 5.5, "lon": 116.5,
                         "tags": {"power": "substation", "voltage": "132000;33000", "name": "S"}}])
        p = feats[0]["properties"]
        self.assertFalse(p["coord_approximate"])
        self.assertEqual(p["voltage_max_kv"], 132.0)

    def test_source_fallback_to_generator_source(self):
        self.assertEqual(f.source_of({"generator:source": "solar"}), ("solar", "generator:source"))
        self.assertEqual(f.source_of({"plant:source": "hydro", "generator:source": "solar"}),
                         ("hydro", "plant:source"))
        self.assertEqual(f.source_of({}), ("unknown", None))
        feats, rep = run([{"type": "node", "id": 3, "lat": 5.5, "lon": 116.5,
                           "tags": {"power": "plant", "generator:source": "diesel"}}])
        self.assertEqual(feats[0]["properties"]["source"], "diesel")
        self.assertEqual(rep["plants_by_src"]["diesel"], 1)

    def test_substation_without_voltage_kept_only_if_named(self):
        feats, _ = run([
            {"type": "node", "id": 1, "lat": 5.5, "lon": 116.5, "tags": {"power": "substation"}},
            {"type": "node", "id": 2, "lat": 5.5, "lon": 116.6, "tags": {"power": "substation", "name": "N"}}])
        self.assertEqual([x["properties"]["osm_ref"] for x in feats], ["node/2"])
        self.assertIsNone(feats[0]["properties"]["voltage_max_kv"])


class Generators(unittest.TestCase):
    def test_output_parsing(self):
        self.assertEqual(f.parse_output_mw("5 MW"), (5.0, "ok"))
        self.assertEqual(f.parse_output_mw("500 kW"), (0.5, "ok"))
        self.assertEqual(f.parse_output_mw("100"), (None, "unit_missing"))
        self.assertEqual(f.parse_output_mw("n/a"), (None, "unparsed"))
        self.assertEqual(f.parse_output_mw(None), (None, "absent"))

    def test_missing_unit_not_silently_converted(self):
        def gen(i, out, name=None):
            t = {"power": "generator", "generator:source": "solar", "generator:output:electricity": out}
            if name:
                t["name"] = name
            return {"type": "node", "id": i, "lat": 5.5, "lon": 116.5, "tags": t}
        feats, rep = run([gen(1, "100", "Named"), gen(2, "100"), gen(3, "5 MW"), gen(4, "300 kW")])
        refs = {x["properties"]["osm_ref"]: x["properties"] for x in feats}
        self.assertEqual(set(refs), {"node/1", "node/3"})
        self.assertEqual(refs["node/1"]["output_status"], "output_unit_missing_kept_for_review")
        self.assertIsNone(refs["node/1"]["output_mw"])
        self.assertEqual(rep["stats"]["generator_output_unit_missing"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
