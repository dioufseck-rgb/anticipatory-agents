"""Source, chronology and normalization checks; no prospective control scores."""

import csv
from datetime import datetime, timedelta
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents.facility_data import (
    load_trace, START_ORIGIN, TRACE_HOURS, CALIBRATION_HOURS, SOURCE_START)


ROOT = Path(__file__).resolve().parents[1]


class FacilityDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("facility_data_prep", ROOT / "scripts/prepare_facility_data.py")
        cls.prep = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.prep)
        cls.directory = ROOT / "data/facility"

    def test_exact_source_reproduces_csv_and_provenance(self):
        excerpt = (ROOT / "data/energy/source_t1.tsf").read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            self.prep.prepare(excerpt, out)
            for name in ("trace.csv", "provenance.json"):
                self.assertEqual((out / name).read_bytes(), (self.directory / name).read_bytes())

    def test_previous_csv_prefix_is_preserved_byte_for_byte(self):
        current = (self.directory / "trace.csv").read_bytes()
        previous = (ROOT / "data/energy/trace.csv").read_bytes()
        self.assertEqual(b"".join(current.splitlines(keepends=True)[:START_ORIGIN + 1]), previous)
        rows = load_trace(self.directory / "trace.csv")
        self.assertEqual(len(rows), TRACE_HOURS)
        self.assertEqual(rows[0]["timestamp"], SOURCE_START)

    def test_later_values_cannot_change_calibration(self):
        # Synthetic data tests the transform without examining the added real
        # day's numeric pattern or computing any forecasting/control outcome.
        values = [20.0 + i % 17 for i in range(TRACE_HOURS)]
        changed = values[:CALIBRATION_HOURS] + [v * 99 for v in values[CALIBRATION_HOURS:]]
        before, first_scale = self.prep._normalize_values(datetime(2020, 1, 1), values)
        after, next_scale = self.prep._normalize_values(datetime(2020, 1, 1), changed)
        self.assertEqual(first_scale, next_scale)
        self.assertEqual(before[:CALIBRATION_HOURS], after[:CALIBRATION_HOURS])
        self.assertAlmostEqual(after[START_ORIGIN]["demand_kwh"], before[START_ORIGIN]["demand_kwh"] * 99)

    def test_source_checksum_rejection_precedes_output(self):
        excerpt = (ROOT / "data/energy/source_t1.tsf").read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "unwritten"
            with self.assertRaisesRegex(ValueError, "checksum"):
                self.prep.prepare(excerpt + b"\n", out)
            self.assertFalse(out.exists())

    def test_window_boundaries_and_source_calendar_are_exact(self):
        rows = load_trace(self.directory / "trace.csv")
        self.assertEqual(rows[START_ORIGIN]["timestamp"], "2012-02-12T00:00:01")
        self.assertEqual(rows[-1]["timestamp"], "2012-02-12T23:00:01")
        self.assertEqual(TRACE_HOURS - START_ORIGIN, 24)
        for i, row in enumerate(rows):
            self.assertEqual(datetime.fromisoformat(row["timestamp"]),
                             datetime.fromisoformat(SOURCE_START) + timedelta(hours=i))
        provenance = json.loads((self.directory / "provenance.json").read_text())
        self.assertEqual(provenance["windows_half_open_hour_indices"]["prospective_facility_episode"], [1008, 1032])
        self.assertFalse(provenance["scenario_overlays_are_stored_in_baseline_csv"])
        self.assertIn("synthetic", provenance["simulated_scenario_inputs"]["jobs"])

    def test_loader_rejects_count_gaps_timezone_and_bad_normalization(self):
        rows = load_trace(self.directory / "trace.csv")
        changes = (
            rows[:-1],
            [{**rows[0], "timestamp": rows[1]["timestamp"]}, *rows[1:]],
            [{**rows[0], "timestamp": rows[0]["timestamp"] + "+00:00"}, *rows[1:]],
            [{**rows[0], "demand_kwh": rows[0]["demand_kwh"] * 2}, *rows[1:]],
            [{**rows[0], "source_value": float("nan")}, *rows[1:]],
        )
        for altered in changes:
            with tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / "trace.csv"
                with path.open("w", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=("timestamp", "source_value", "demand_kwh"))
                    writer.writeheader()
                    writer.writerows(altered)
                with self.assertRaises(ValueError):
                    load_trace(path)


if __name__ == "__main__":
    unittest.main()
