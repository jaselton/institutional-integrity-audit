import csv
import tempfile
import unittest
from pathlib import Path

from integrity_audit.sheets import check_spreadsheet
from integrity_audit.stats import compare_sample_counts, welch_t_test

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples" / "example-university" / "data"


class SpreadsheetTests(unittest.TestCase):
    def test_offset_and_scale(self):
        result = check_spreadsheet(DATA / "offset_scale.csv")
        checks = {flag["check"] for flag in result["flags"]}
        self.assertIn("offset_and_scale", checks)
        flag = next(flag for flag in result["flags"] if flag["check"] == "offset_and_scale")
        self.assertEqual(flag["matching_points"], 12)
        self.assertAlmostEqual(flag["details"]["scale"], 0.2)
        self.assertAlmostEqual(flag["details"]["offset"], -0.1)

    def test_copied_segment(self):
        result = check_spreadsheet(DATA / "copied_segment.csv")
        flag = next(flag for flag in result["flags"] if flag["check"] == "repeated_segment")
        self.assertEqual(flag["matching_points"], 8)

    def test_decimal_endings_and_hundreds(self):
        result = check_spreadsheet(DATA / "decimal_endings.csv")
        checks = {flag["check"] for flag in result["flags"]}
        self.assertIn("identical_decimal_endings", checks)
        self.assertIn("fixed_offset", checks)

    def test_benign_replicates_are_clean(self):
        result = check_spreadsheet(DATA / "benign_replicates.csv")
        self.assertEqual(result["flag_count"], 0)

    def test_duplicate_rows_and_impossible_p(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toy.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["group", "p_value"])
                writer.writerow(["a", "0.04"])
                writer.writerow(["a", "0.04"])
                writer.writerow(["b", "1.4"])
                writer.writerow(["c", "0.20"])
                writer.writerow(["d", "0.30"])
                writer.writerow(["e", "0.40"])
            result = check_spreadsheet(path)
            checks = {flag["check"] for flag in result["flags"]}
            self.assertIn("duplicated_rows", checks)
            self.assertIn("impossible_values", checks)


class StatsTests(unittest.TestCase):
    def test_welch_known_shift(self):
        result = welch_t_test([1, 2, 3, 4, 5], [2, 3, 4, 5, 6])
        self.assertAlmostEqual(result["t"], -1.0)
        self.assertAlmostEqual(result["df"], 8.0)
        self.assertAlmostEqual(result["p_value"], 0.34659350708733416, places=6)

    def test_sample_counts(self):
        flagged = compare_sample_counts(stated=12, plotted=10, excluded=2, exclusion_explained=False)
        self.assertTrue(flagged["flag"])
        self.assertEqual(flagged["unexplained_difference"], 2)
        ok = compare_sample_counts(stated=12, plotted=10, excluded=2, exclusion_explained=True)
        self.assertFalse(ok["flag"])


if __name__ == "__main__":
    unittest.main()
