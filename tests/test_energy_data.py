"""Checks for normalization leakage and source/loader integrity."""

import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EnergyDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prep = _import_file("energy_data_prep", ROOT / "scripts" / "prepare_energy_data.py")
        cls.loader = _import_file("energy_data_loader", ROOT / "anticipatory_agents" / "energy_data.py")
        cls.data = ROOT / "data" / "energy"

    def test_official_excerpt_and_fixed_prefix_reproduce(self):
        excerpt = (self.data / "source_t1.tsf").read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            self.prep.prepare(excerpt, out)
            self.assertEqual((out / "trace.csv").read_bytes(), (self.data / "trace.csv").read_bytes())
        rows = self.loader.load_trace(self.data / "trace.csv")
        self.assertEqual(len(rows), 1008)
        self.assertEqual(rows[0]["timestamp"], "2012-01-01T00:00:01")
        self.assertEqual(rows[0]["source_value"], 14.0)
        calibration_mean = sum(row["source_value"] for row in rows[:168]) / 168
        self.assertAlmostEqual(rows[0]["demand_kwh"], 14 / calibration_mean)
        self.assertAlmostEqual(sum(row["demand_kwh"] for row in rows[:168]) / 168, 1)

    def test_future_values_cannot_change_normalization(self):
        excerpt = (self.data / "source_t1.tsf").read_bytes()
        source = excerpt.decode("cp1252").splitlines()
        index = next(i for i, line in enumerate(source) if line.startswith("T1:"))
        name, start, values = source[index].split(":", 2)
        fields = values.split(",")
        # Includes days 8–21, which contain retrospective validation targets.
        altered = fields[:168] + [str(float(value) * 100) for value in fields[168:]]
        source[index] = ":".join((name, start, ",".join(altered)))
        before, scale_before, _ = self.prep.normalized_rows(excerpt)
        after, scale_after, _ = self.prep.normalized_rows("\n".join(source).encode("cp1252"))
        self.assertEqual(scale_before, scale_after)
        self.assertEqual(before[:168], after[:168])
        self.assertAlmostEqual(after[168]["demand_kwh"], before[168]["demand_kwh"] * 100)
        self.assertAlmostEqual(after[336]["demand_kwh"], before[336]["demand_kwh"] * 100)

    def test_loader_rejects_noncausal_normalization_and_gaps(self):
        rows = self.loader.load_trace(self.data / "trace.csv")
        for field, value in (("demand_kwh", rows[0]["demand_kwh"] * 2), ("timestamp", rows[1]["timestamp"])):
            altered = [dict(row) for row in rows]
            altered[0][field] = value
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "trace.csv"
                with path.open("w", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=("timestamp", "source_value", "demand_kwh"))
                    writer.writeheader()
                    writer.writerows(altered)
                with self.assertRaises(ValueError):
                    self.loader.load_trace(path)


if __name__ == "__main__":
    unittest.main()
