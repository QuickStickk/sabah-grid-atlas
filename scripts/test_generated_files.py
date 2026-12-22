#!/usr/bin/env python3
"""The committed generated files match what the builders produce, from one evidence registry.

Standard library only. Run: python3 -I scripts/test_generated_files.py
"""
import contextlib
import importlib.util
import io
import json
import tempfile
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
