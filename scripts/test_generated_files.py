#!/usr/bin/env python3
"""The committed generated files match what the builders produce, from one evidence registry.

Standard library only. Run: python3 -I scripts/test_generated_files.py
"""
import contextlib
import importlib.util
import io
import json
import tempfile
import runpy
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "data" / "curated_overlays.json"
LEDGER = ROOT / "docs" / "feature_ledger.md"
TIE = "way/1573388797"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(name):
    """Run a builder into a temporary file and return the bytes it wrote."""
    module = load(name)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        with mock.patch.object(module, "OUT", out), contextlib.redirect_stdout(io.StringIO()):
            module.main()
        return out.read_bytes()


def plant_rows():
    """{osm_ref: {column: cell}} from the Plants table of the committed ledger."""
    section = LEDGER.read_text(encoding="utf-8").split("\n## Plants")[1].split("\n## ")[0]
    table = [[c.strip() for c in line.strip("|").split("|")] for line in section.splitlines()
             if line.startswith("|") and not line.startswith("|---")]
    return {row[0]: dict(zip(table[0], row)) for row in table[1:]}


class Regeneration(unittest.TestCase):
    def test_curated_overlays_match_committed_file(self):
        self.assertEqual(build("build_curated_overlays"), CURATED.read_bytes())

    def test_feature_ledger_matches_committed_file(self):
        self.assertEqual(build("build_feature_ledger"), LEDGER.read_bytes())

    def test_two_runs_are_identical(self):
        for name in ("build_curated_overlays", "build_feature_ledger"):
            self.assertEqual(build(name), build(name))

    def test_curated_builder_does_not_read_the_ledger(self):
        read, real = [], Path.read_text

        def spy(path, *a, **k):
            read.append(path.name)
            return real(path, *a, **k)
        with mock.patch.object(Path, "read_text", spy):
            build("build_curated_overlays")
        self.assertIn("evidence_registry.json", read)
        self.assertNotIn(LEDGER.name, read)


class EvidenceRules(unittest.TestCase):
    def reject(self, ref, field, value, message):
        # Exercise the same CLI as CI, substituting only the in-memory overlays.
        doc = json.loads(CURATED.read_text(encoding="utf-8"))
        row = next(r for r in doc["records"] if r.get("osm_ref") == ref)
        row[field] = value
        read = Path.read_text

        def substitute(path, *a, **kw):
            return json.dumps(doc) if path == CURATED else read(path, *a, **kw)

        output = io.StringIO()
        with mock.patch.object(Path, "read_text", substitute), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(ROOT / "scripts/validate_curated_overlays.py"))
        self.assertEqual(result.exception.code, 1)
        self.assertIn(message, output.getvalue())

    def test_tie_requires_dated_operating_evidence(self):
        for field, value in [("status", "Historical"), ("status_as_of", None),
                             ("source_ids", ["S18"]), ("evidence_confidence", "High")]:
            with self.subTest(field=field):
                self.reject(TIE, field, value, "tie exception wrong")

    def test_plant_evidence_and_visibility(self):
        for field, value, reason in [
                ("source_ids", [], "nonempty list"), ("source_ids", "S44", "nonempty list"),
                ("status_basis", " ", "missing evidence basis"), ("default_visible", 1, "boolean"),
                ("evidence_confidence", "???", "bad confidence"),
                ("source_ids", ["S18"], "bad historical capacity")]:
            with self.subTest(field=field, value=value):
                self.reject("way/562662602", field, value, reason)

    def test_dated_plant_evidence(self):
        self.reject("way/399307612", "source_ids", ["S44", "S18"], "missing Powertron identity evidence")
        self.reject("way/399307649", "status_as_of", None, "missing Powertron identity evidence")
        self.reject("way/562662602", "capacity", None, "bad historical capacity")

    def test_snapshot_drift(self):
        builder = load("build_curated_overlays")
        with mock.patch.object(builder, "GEOM_AS_OF", "2026-12-18"):
            with self.assertRaisesRegex(ValueError, "Snapshot changed"):
                builder.load_features()


class StatusConsistency(unittest.TestCase):
    def setUp(self):
        self.records = json.loads(CURATED.read_text(encoding="utf-8"))["records"]

    def test_no_plant_is_presented_as_operational(self):
        self.assertNotIn("Operational", {row["Current status"] for row in plant_rows().values()})

    def test_historical_matches_keep_their_evidence_year(self):
        dated = [r for r in plant_rows().values() if r["Evidence as of"] == "2021/2022"]
        self.assertEqual(len(dated), 10)

    def test_ledger_and_curated_plants_agree(self):
        rows = plant_rows()
        for r in self.records:
            if r["type"] == "power_plant":
                row = rows[r["osm_ref"]]
                self.assertEqual(row["Current status"], r["status"], r["id"])
                self.assertEqual(row["Evidence as of"], r["status_as_of"] or "none", r["id"])

    def test_ledger_states_the_one_operational_exception(self):
        text = LEDGER.read_text(encoding="utf-8")
        self.assertRegex(text, TIE + r".*Operational.*S29")


if __name__ == "__main__":
    unittest.main()
