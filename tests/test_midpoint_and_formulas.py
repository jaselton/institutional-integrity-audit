import csv
import tempfile
import unittest
from pathlib import Path

from integrity_audit.sheets import check_spreadsheet
from integrity_audit.xlsx import read_xlsx_grid
from tests.xlsx_fixture import write_xlsx


def _checks(result: dict) -> set[str]:
    return {flag["check"] for flag in result["flags"]}


class MidpointReplicateTests(unittest.TestCase):
    def test_repeated_midpoint_replicates_are_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fictional-midpoints.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["group", "replicate_1", "replicate_2", "replicate_3"])
                writer.writerow(["a", "1.11", "1.31", "1.21"])
                writer.writerow(["b", "2.04", "2.44", "2.24"])
                writer.writerow(["c", "3.10", "3.50", "3.30"])
                writer.writerow(["d", "4.02", "4.42", "4.22"])
                writer.writerow(["e", "5.16", "5.56", "5.36"])
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertGreaterEqual(flag["matching_points"], 3)
            self.assertIn("average", flag["message"])
            self.assertEqual(flag["wording"], "numeric anomaly")

    def test_workbook_midpoint_series_is_flagged(self):
        rows = [["condition", "r1", "r2", "r3"]]
        pairs = [
            ("1.12", "1.32", "1.22"),
            ("2.08", "2.48", "2.28"),
            ("3.14", "3.54", "3.34"),
            ("4.06", "4.46", "4.26"),
            ("5.18", "5.58", "5.38"),
        ]
        for index, (left, right, mid) in enumerate(pairs, start=1):
            rows.append([f"g{index}", left, right, mid])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-midpoint.xlsx", {"readings": rows})
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))

    def test_labeled_mean_column_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fictional-mean.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["group", "replicate_1", "replicate_2", "mean"])
                writer.writerow(["a", "1.10", "1.30", "1.20"])
                writer.writerow(["b", "2.00", "2.40", "2.20"])
                writer.writerow(["c", "3.10", "3.50", "3.30"])
                writer.writerow(["d", "4.00", "4.40", "4.20"])
                writer.writerow(["e", "5.10", "5.50", "5.30"])
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

    def test_coarse_integers_are_not_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fictional-integers.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["group", "replicate_1", "replicate_2", "replicate_3"])
                writer.writerow(["a", "2", "4", "3"])
                writer.writerow(["b", "1", "5", "3"])
                writer.writerow(["c", "6", "8", "7"])
                writer.writerow(["d", "10", "14", "12"])
                writer.writerow(["e", "3", "9", "6"])
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

    def test_one_midpoint_group_is_not_enough(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fictional-one-midpoint.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["group", "replicate_1", "replicate_2", "replicate_3"])
                writer.writerow(["a", "1.11", "1.31", "1.21"])
                writer.writerow(["b", "2.04", "2.19", "2.41"])
                writer.writerow(["c", "3.10", "3.22", "3.51"])
                writer.writerow(["d", "4.02", "4.18", "4.47"])
                writer.writerow(["e", "5.16", "5.27", "5.49"])
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

    def test_benign_example_replicates_stay_clean(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "example-university" / "data" / "benign_replicates.csv"
        result = check_spreadsheet(path)
        self.assertEqual(result["flag_count"], 0)


class LeftoverFormulaTests(unittest.TestCase):
    def test_random_formulas_are_flagged(self):
        rows = [
            ["condition", "reading"],
            ["control", "0.11"],
            ["control", "0.22"],
            ["control", "0.33"],
            ["control", "0.44"],
            ["control", "0.55"],
        ]
        formulas = {
            "readings": {
                (2, 2): "RAND()",
                (3, 2): "RANDBETWEEN(1,10)",
                (4, 2): "RANDARRAY(1,1)",
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-rand.xlsx",
                {"readings": rows},
                formulas=formulas,
            )
            result = check_spreadsheet(path)
            self.assertIn("leftover_random_formula", _checks(result))
            flag = next(item for item in result["flags"] if item["check"] == "leftover_random_formula")
            self.assertGreaterEqual(flag["matching_points"], 3)
            self.assertIn("RAND()", flag["message"])
            grid = read_xlsx_grid(path, sheet="readings")
            self.assertEqual(grid["formulas"][(2, 2)], "RAND()")

    def test_derived_measurement_formulas_are_flagged(self):
        rows = [
            ["control", "treated"],
            ["1.11", "1.21"],
            ["2.22", "2.32"],
            ["3.33", "3.43"],
            ["4.44", "4.54"],
            ["5.55", "5.65"],
        ]
        formulas = {
            "readings": {
                (2, 2): "A2+0.10",
                (3, 2): "A3+0.10",
                (4, 2): "A4+0.10",
                (5, 2): "A5+0.10",
                (6, 2): "A6+0.10",
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-derived.xlsx",
                {"readings": rows},
                formulas=formulas,
            )
            result = check_spreadsheet(path)
            self.assertIn("leftover_derived_formula", _checks(result))
            flag = next(item for item in result["flags"] if item["check"] == "leftover_derived_formula")
            self.assertIn("A2+0.10", flag["message"])

    def test_ordinary_average_and_stdev_formulas_are_benign(self):
        rows = [
            ["replicate_1", "replicate_2", "replicate_3", "mean", "sd"],
            ["1.11", "1.31", "1.25", "1.223", "0.104"],
            ["2.04", "2.18", "2.41", "2.210", "0.187"],
            ["3.10", "3.22", "3.51", "3.277", "0.211"],
            ["4.02", "4.18", "4.47", "4.223", "0.228"],
            ["5.16", "5.27", "5.49", "5.307", "0.168"],
        ]
        formulas = {"readings": {}}
        for row in range(2, 7):
            formulas["readings"][(row, 4)] = f"AVERAGE(A{row}:C{row})"
            formulas["readings"][(row, 5)] = f"STDEV(A{row}:C{row})"
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-summary.xlsx",
                {"readings": rows},
                formulas=formulas,
            )
            result = check_spreadsheet(path)
            checks = _checks(result)
            self.assertNotIn("leftover_random_formula", checks)
            self.assertNotIn("leftover_derived_formula", checks)

    def test_hidden_sheet_row_and_column_formulas_are_reported(self):
        rows = [
            ["condition", "reading", "scratch"],
            ["control", "1.11", "0.91"],
            ["control", "2.22", "0.82"],
            ["control", "3.33", "0.73"],
            ["control", "4.44", "0.64"],
            ["control", "5.55", "0.55"],
        ]
        hidden_rows = [
            ["condition", "reading"],
            ["hidden", "0.12"],
            ["hidden", "0.34"],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-hidden.xlsx",
                {"visible": rows, "scratch": hidden_rows},
                formulas={
                    "visible": {(3, 3): "RAND()", (6, 2): "RANDBETWEEN(1,5)"},
                    "scratch": {(2, 2): "B2*1.05"},
                },
                hidden_sheets={"scratch"},
                hidden_rows={"visible": {3}},
                hidden_cols={"visible": {3}},
            )
            result = check_spreadsheet(path)
            self.assertIn("scratch", result["sheets_checked"])
            random_flag = next(
                item for item in result["flags"] if item["check"] == "leftover_random_formula"
            )
            self.assertIn("hidden", random_flag["message"])
            derived = [
                item for item in result["flags"] if item["check"] == "leftover_derived_formula"
            ]
            self.assertTrue(derived)
            grid = read_xlsx_grid(path, sheet="visible")
            self.assertIn(3, grid["hidden_rows"])
            self.assertIn(3, grid["hidden_cols"])
            hidden_grid = read_xlsx_grid(path, sheet="scratch")
            self.assertEqual(hidden_grid["hidden"], "hidden")


if __name__ == "__main__":
    unittest.main()
