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
            self.assertEqual(flag["severity"], "review")
            self.assertIn("A2+0.10", flag["message"])
            self.assertIn("treated", flag["message"])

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
            self.assertTrue(any(item["severity"] == "alert" for item in derived))
            grid = read_xlsx_grid(path, sheet="visible")
            self.assertIn(3, grid["hidden_rows"])
            self.assertIn(3, grid["hidden_cols"])
            hidden_grid = read_xlsx_grid(path, sheet="scratch")
            self.assertEqual(hidden_grid["hidden"], "hidden")


    def test_evenly_spaced_parameter_columns_are_not_flagged(self):
        rows = [["dose", "reading"]]
        for index in range(8):
            rows.append([f"{0.5 + index * 0.5:.1f}", f"{1.11 + index * 0.07:.2f}"])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-doses.xlsx", {"params": rows})
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

        grid_rows = [["0.5", "1", "1.5", "2", "2.5", "3", "3.5", "4", "4.5"]]
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-axis.xlsx", {"params": grid_rows})
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

    def test_near_constant_column_is_not_flagged(self):
        rows = [["reading"]] + [["1.00102"] for _ in range(12)]
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-constant.xlsx", {"trace": rows})
            result = check_spreadsheet(path)
            self.assertNotIn("midpoint_replicate", _checks(result))

    def test_unlabeled_gabc_columns_are_flagged(self):
        rows = [["g", "a", "b", "c"]]
        triples = [
            ("1.11", "1.31", "1.21"),
            ("2.04", "2.44", "2.24"),
            ("3.10", "3.50", "3.30"),
            ("4.02", "4.42", "4.22"),
            ("5.16", "5.56", "5.36"),
            ("6.08", "6.48", "6.28"),
            ("7.12", "7.52", "7.32"),
            ("8.14", "8.54", "8.34"),
            ("9.06", "9.46", "9.26"),
            ("1.18", "1.58", "1.38"),
            ("2.20", "2.60", "2.40"),
            ("3.22", "3.62", "3.42"),
        ]
        for index, (left, right, mid) in enumerate(triples, start=1):
            rows.append([str(index), left, right, mid])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-gabc.xlsx", {"block": rows})
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertGreaterEqual(flag["matching_points"], 3)
            self.assertIn("block", flag["message"])
            self.assertTrue(any(ref in flag["message"] for ref in ("B2", "C2", "D2", "B2:D2")))

    def test_side_by_side_replicate_blocks_are_both_flagged(self):
        rows = [
            ["Assay title"],
            ["time", "Control", "", "", "Treated", "", ""],
        ]
        for index in range(6):
            rows.append(
                [
                    str(index + 1),
                    f"{1.10 + index * 0.11:.2f}",
                    f"{1.50 + index * 0.11:.2f}",
                    f"{1.30 + index * 0.11:.2f}",
                    f"{2.10 + index * 0.13:.2f}",
                    f"{2.50 + index * 0.13:.2f}",
                    f"{2.30 + index * 0.13:.2f}",
                ]
            )
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-blocks.xlsx", {"panel": rows})
            result = check_spreadsheet(path)
            flags = [item for item in result["flags"] if item["check"] == "midpoint_replicate"]
            refs = " ".join(item["message"] for item in flags)
            self.assertGreaterEqual(len(flags), 2)
            self.assertIn("panel", refs)
            self.assertTrue("B3" in refs or "B3:D3" in refs)
            self.assertTrue("E3" in refs or "E3:G3" in refs)

    def test_large_integer_midpoints_are_flagged(self):
        rows = [["replicate_1", "replicate_2", "replicate_3"]]
        pairs = [
            (120000, 120040, 120020),
            (250100, 250180, 250140),
            (480000, 480060, 480030),
            (610020, 610080, 610050),
            (890000, 890040, 890020),
        ]
        for left, right, mid in pairs:
            rows.append([str(left), str(right), str(mid)])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-counts.xlsx", {"fluor": rows})
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))

    def test_round_half_up_midpoints_are_flagged(self):
        rows = [["replicate_1", "replicate_2", "replicate_3"]]
        # (1.11 + 1.34) / 2 = 1.225, which Excel rounds half away from zero to 1.23
        pairs = [
            ("1.11", "1.34", "1.23"),
            ("2.11", "2.34", "2.23"),
            ("3.11", "3.34", "3.23"),
            ("4.11", "4.34", "4.23"),
            ("5.11", "5.34", "5.23"),
        ]
        for left, right, mid in pairs:
            rows.append([left, right, mid])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-round.xlsx", {"rounded": rows})
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))

    def test_four_replicate_group_is_checked(self):
        rows = [["Rep1", "Rep2", "Rep3", "Rep4"]]
        groups = [
            ("1.11", "1.51", "1.31", "1.90"),
            ("2.04", "2.48", "2.26", "2.91"),
            ("3.10", "3.62", "3.36", "3.05"),
            ("4.02", "4.58", "4.30", "4.19"),
            ("5.16", "5.70", "5.43", "5.33"),
        ]
        for values in groups:
            rows.append(list(values))
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-four.xlsx", {"reps": rows})
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))

    def test_vertical_replicate_blocks_are_flagged(self):
        rows = [["c1", "c2", "c3", "c4"]]
        triples = [
            ("1.11", "2.04", "3.10", "4.02"),
            ("1.31", "2.44", "3.50", "4.42"),
            ("1.21", "2.24", "3.30", "4.22"),
        ]
        for values in triples:
            rows.append(list(values))
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-vertical.xlsx", {"stack": rows})
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertIn("stack", flag["message"])
            self.assertGreaterEqual(flag["matching_points"], 4)

    def test_replicate_columns_among_unrelated_numeric_columns_are_flagged(self):
        header = ["t", "Rep1", "Rep2", "Rep3"] + [f"x{index}" for index in range(10)]
        rows = [header]
        for index in range(500):
            left = 1.10 + index * 0.03
            right = left + 0.40
            extra = [f"{20 + index + col + 0.17:.2f}" for col in range(10)]
            rows.append([str(index + 1), f"{left:.2f}", f"{right:.2f}", f"{(left + right) / 2:.2f}", *extra])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-wide-reps.xlsx", {"wide": rows})
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertGreaterEqual(flag["matching_points"], 30)
            self.assertIn("wide", flag["message"])

    def test_vertical_condition_columns_accumulate_across_columns(self):
        rows = [[f"cond{index}" for index in range(12)]]
        stacked = []
        for col in range(12):
            left = 1.10 + col * 0.05
            right = left + 0.40
            stacked.append((f"{left:.2f}", f"{right:.2f}", f"{(left + right) / 2:.2f}"))
        for offset in range(3):
            rows.append([stacked[col][offset] for col in range(12)])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-vertical-conds.xlsx", {"conds": rows})
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertGreaterEqual(flag["matching_points"], 12)
            self.assertIn("conds", flag["message"])

    def test_low_precision_random_columns_are_not_flagged(self):
        import random

        rng = random.Random(7)
        decimal_rows = [[f"c{index}" for index in range(5)]]
        integer_rows = [[f"c{index}" for index in range(5)]]
        for _ in range(30):
            decimal_rows.append([f"{rng.uniform(1, 2):.1f}" for _ in range(5)])
            integer_rows.append([str(rng.randint(100, 110)) for _ in range(5)])
        with tempfile.TemporaryDirectory() as tmp:
            decimal_path = write_xlsx(Path(tmp) / "fictional-low-decimal.xlsx", {"rand": decimal_rows})
            integer_path = write_xlsx(Path(tmp) / "fictional-low-integer.xlsx", {"rand": integer_rows})
            self.assertNotIn("midpoint_replicate", _checks(check_spreadsheet(decimal_path)))
            self.assertNotIn("midpoint_replicate", _checks(check_spreadsheet(integer_path)))

    def test_trailing_zero_precision_is_inferred_per_column(self):
        rows = [["Rep1", "Rep2", "Rep3"]]
        for index in range(12):
            left = 67.90 + index * 0.02
            right = left + 0.04
            mid = round((left + right) / 2 + 1e-12, 2)

            def fmt(value: float) -> str:
                text = f"{value:.2f}"
                return text[:-1] if text.endswith("0") else text

            rows.append([fmt(left), fmt(right), fmt(mid)])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-precision.xlsx", {"rounded": rows})
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
            self.assertEqual(flag["matching_points"], 12)
            self.assertEqual(flag["details"]["comparable_groups"], 12)

    def test_large_sheet_midpoints_are_still_checked(self):
        rows = [["label", "a", "b", "c", ""] + [f"x{index}" for index in range(70)]]
        for row in range(80):
            left = 1.10 + row * 0.03
            right = left + 0.40
            mid = (left + right) / 2
            extra = [f"{row + col + 0.17:.2f}" for col in range(70)]
            rows.append([f"g{row + 1}", f"{left:.2f}", f"{right:.2f}", f"{mid:.2f}", "", *extra])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-wide.xlsx", {"wide": rows})
            result = check_spreadsheet(path)
            self.assertIn("midpoint_replicate", _checks(result))


class SharedAndSeverityFormulaTests(unittest.TestCase):
    def test_shared_formulas_use_each_cells_references(self):
        rows = [
            ["s", "t", "ratio"],
            ["2", "4", "0.5"],
            ["3", "6", "0.5"],
            ["4", "8", "0.5"],
            ["5", "10", "0.5"],
        ]
        formulas = {
            "calc": {
                (2, 3): {"si": "0", "formula": "A2/B2", "ref": "C2:C5"},
                (3, 3): {"si": "0"},
                (4, 3): {"si": "0"},
                (5, 3): {"si": "0"},
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-shared.xlsx", {"calc": rows}, formulas=formulas)
            grid = read_xlsx_grid(path, sheet="calc")
            self.assertEqual(grid["formulas"][(2, 3)], "A2/B2")
            self.assertEqual(grid["formulas"][(3, 3)], "A3/B3")
            self.assertEqual(grid["formulas"][(4, 3)], "A4/B4")
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "leftover_derived_formula")
            self.assertIn("A3/B3", flag["message"])
            self.assertNotIn("C3 =A2/B2", flag["message"])

    def test_shared_formula_keeps_absolute_anchors(self):
        rows = [["base", "scaled"], ["2", "8"], ["3", "12"], ["4", "16"]]
        formulas = {
            "calc": {
                (2, 2): {"si": "1", "formula": "$A$2*A2", "ref": "B2:B4"},
                (3, 2): {"si": "1"},
                (4, 2): {"si": "1"},
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-anchor.xlsx", {"calc": rows}, formulas=formulas)
            grid = read_xlsx_grid(path, sheet="calc")
            self.assertEqual(grid["formulas"][(3, 2)], "$A$2*A3")
            self.assertEqual(grid["formulas"][(4, 2)], "$A$2*A4")

    def test_unit_conversion_is_review_not_alert(self):
        rows = [["force_lbf", "force_n"], ["1.11", "4.94"], ["2.22", "9.87"], ["3.33", "14.81"], ["4.44", "19.75"]]
        formulas = {"units": {(row, 2): f"A{row}*4.448" for row in range(2, 6)}}
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-units.xlsx", {"units": rows}, formulas=formulas)
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "leftover_derived_formula")
            self.assertEqual(flag["severity"], "review")
            self.assertIn("force_n", flag["message"])

    def test_ordinary_derived_calculations_are_review(self):
        rows = [
            [
                "Total Bases",
                "Genome size",
                "seq cov",
                "Speed (m/s)",
                "Speed (in/s)",
                "Fluid cells",
                "Partial cells",
                "Total cells",
                "force_lbf",
                "force_n",
            ],
            ["100", "50", "2", "1.1", "43.3", "10", "2", "12", "1.11", "4.94"],
            ["120", "50", "2.4", "1.2", "47.2", "11", "3", "14", "2.22", "9.87"],
            ["140", "50", "2.8", "1.3", "51.2", "12", "1", "13", "3.33", "14.81"],
        ]
        formulas = {
            "calc": {
                (2, 3): "A2/B2",
                (3, 3): "A3/B3",
                (4, 3): "A4/B4",
                (2, 5): "D2*39.37008",
                (3, 5): "D3*39.37008",
                (4, 5): "D4*39.37008",
                (2, 8): "F2+G2",
                (3, 8): "F3+G3",
                (4, 8): "F4+G4",
                (2, 10): "I2*4.448",
                (3, 10): "I3*4.448",
                (4, 10): "I4*4.448",
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-ordinary.xlsx", {"calc": rows}, formulas=formulas)
            result = check_spreadsheet(path)
            derived = [item for item in result["flags"] if item["check"] == "leftover_derived_formula"]
            self.assertEqual(len(derived), 1)
            self.assertTrue(all(item["severity"] == "review" for item in derived))
            labels = " ".join(item["message"] for item in derived)
            self.assertIn("seq cov", labels)
            self.assertIn("Speed (in/s)", labels)
            self.assertIn("Total cells", labels)
            self.assertIn("force_n", labels)

    def test_replicate_formula_in_same_block_is_alert(self):
        rows = [
            ["Rep1", "Rep2", "Rep3"],
            ["1.11", "1.31", "1.21"],
            ["2.04", "2.44", "2.24"],
            ["3.10", "3.50", "3.30"],
            ["4.02", "4.42", "4.22"],
        ]
        formulas = {"block": {(row, 3): f"(A{row}+B{row})/2" for row in range(2, 6)}}
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-rep-formula.xlsx", {"block": rows}, formulas=formulas)
            result = check_spreadsheet(path)
            flag = next(item for item in result["flags"] if item["check"] == "leftover_derived_formula")
            self.assertEqual(flag["severity"], "alert")
            self.assertIn("(A2+B2)/2", flag["message"])


class GeneratedWorkbookCaseTests(unittest.TestCase):
    def _flagged(self, rows, formulas=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "case.xlsx", {"Sheet": rows}, formulas=formulas)
            result = check_spreadsheet(path)
            return any(flag["check"] == "midpoint_replicate" for flag in result["flags"]), result

    def test_zip_equivalent_cases(self):
        cases = {
            "big": self._big(),
            "blocks": self._blocks(),
            "extra": self._extra(),
            "extra2": self._extra2(),
            "four": self._four(),
            "fp": self._fp(),
            "full": self._full(),
            "hu": self._hu(),
            "ints": self._ints(),
            "mean_below": self._mean_below(),
            "rep4": self._rep4(),
            "rows": self._rows(),
            "vert": self._vert(),
        }
        for name, rows in cases.items():
            flagged, _result = self._flagged(rows)
            self.assertTrue(flagged, name)
        for name, rows in {
            "intlow": self._intlow(),
            "lowprec": self._lowprec(),
            "lowprec5": self._lowprec5(),
        }.items():
            flagged, _result = self._flagged(rows)
            self.assertFalse(flagged, name)

    def test_float_artifact_precision_still_flags(self):
        rows = [["Condition", "R1", "R2", "R3"]]
        for index in range(12):
            left = 71.10 + index * 0.37
            right = left + 3.04
            mid = round((left + right) / 2, 2)
            rows.append([f"c{index}", f"{left:.14f}", f"{right:.2f}", f"{mid:.2f}"])
        flagged, result = self._flagged(rows)
        self.assertTrue(flagged)
        flag = next(item for item in result["flags"] if item["check"] == "midpoint_replicate")
        self.assertEqual(flag["matching_points"], 12)

    def test_repeated_header_x_does_not_skip_sheet(self):
        rows = [["x"] * 6]
        for index in range(8):
            left = 10.0 + index * 1.37
            right = left + 4.2
            rows.append([f"{left:.2f}", f"{right:.2f}", f"{(left+right)/2:.2f}", f"{1.25 + index * 0.11:.2f}", "2.50", "8.10"])
        flagged, _result = self._flagged(rows)
        self.assertTrue(flagged)

    def test_design_series_and_repeated_triplets_are_not_flagged(self):
        concentration = [["[H-LA], uM"]]
        for _ in range(3):
            concentration.extend([["5"], ["10"], ["25"], ["50"], ["75"], ["100"]])
        flagged, _result = self._flagged(concentration)
        self.assertFalse(flagged)
        speed = [["Speed (m/s)", "Speed (in/s)"]]
        value = 0.25
        while value <= 4.0:
            speed.append([f"{value:.2f}", f"{value * 39.37008:.5f}"])
            value += 0.25
        flagged, _result = self._flagged(speed)
        self.assertFalse(flagged)

    def test_second_table_formula_is_review(self):
        rows = [["Rep1", "Rep2", "Rep3"], ["1.11", "1.31", "1.21"], ["2.04", "2.44", "2.24"], ["3.10", "3.50", "3.30"], ["4.02", "4.42", "4.22"]]
        rows.extend([[] for _ in range(90)])
        rows.append(["N50", "Total Reads", "Total Bases", "Genome size (bp)", "seq cov"])
        rows.append(["10", "100", "1000", "500", "2"])
        rows.append(["11", "110", "1100", "500", "2.2"])
        formulas = {"Sheet": {(97, 5): "C97/D97", (98, 5): "C98/D98"}}
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "second-table.xlsx", {"Sheet": rows}, formulas=formulas)
            result = check_spreadsheet(path)
            derived = [item for item in result["flags"] if item["check"] == "leftover_derived_formula"]
            self.assertEqual(len(derived), 1)
            self.assertEqual(derived[0]["severity"], "review")
            self.assertIn("seq cov", derived[0]["message"])

    def _midpoint_rows(self, header, n, scale=1.0, artifact=False):
        rows = [header]
        for index in range(n):
            left = (10.0 + index * 0.37) * scale
            right = left + 2.4 * scale
            mid = (left + right) / 2
            def fmt(value):
                text = f"{value:.2f}"
                if artifact and index == 0:
                    return f"{value:.14f}"
                return text
            rows.append(fmt(left) if False else None)
        return rows

    def _big(self):
        header = ["t", "Rep1", "Rep2", "Rep3"] + [f"x{i}" for i in range(10)]
        rows = [header]
        for index in range(20):
            left = 20 + index * 1.13
            right = left + 4.2
            extra = [f"{0.1 + index * 0.01 + col * 0.001:.6f}" for col in range(10)]
            left_text = f"{left:.14f}" if index == 0 else f"{left:.2f}"
            rows.append([str(index), left_text, f"{right:.2f}", f"{(left+right)/2:.2f}", *extra])
        return rows

    def _blocks(self):
        rows = [[], ["", "Source data"], [], ["", "Time (min)", "Control", "", "", "Treated", "", ""]]
        for index in range(8):
            c1, c2 = 20 + index, 24 + index
            t1, t2 = 12 + index * 0.5, 16 + index * 0.5
            rows.append(["", str(index), f"{c1:.2f}", f"{c2:.2f}", f"{(c1+c2)/2:.2f}", f"{t1:.2f}", f"{t2:.2f}", f"{(t1+t2)/2:.2f}"])
        return rows

    def _extra(self):
        rows = [["dose", "a", "b", "c", "other"]]
        for index in range(8):
            left = 11 + index * 1.7
            right = left + 3.3
            rows.append([f"{1.2 + index * 0.1:.2f}", f"{left:.4f}", f"{right:.4f}", f"{(left+right)/2:.4f}", f"{index + 0.5:.2f}"])
        return rows

    def _extra2(self):
        rows = [["x"] * 6]
        for index in range(8):
            left = 30 + index * 1.37
            right = left + 2.2
            rows.append([f"{left:.4f}", f"{right:.4f}", f"{(left+right)/2:.4f}", f"{4.1 + index * 0.13:.2f}", "5.2", "9.4"])
        return rows

    def _four(self):
        rows = [["t", "Rep1", "Rep2", "Rep3", "Rep4"]]
        for index in range(8):
            left = 15 + index * 1.37
            right = left + 3.2
            rows.append([str(index), f"{left:.2f}", f"{right:.2f}", f"{(left+right)/2:.2f}", f"{40 + index * 0.41:.2f}"])
        return rows

    def _fp(self):
        return self._four()[:1] and self._simple(["t", "Rep1", "Rep2", "Rep3"], 8)

    def _full(self):
        rows = [["g", "a", "b", "c"]]
        for index in range(8):
            left = 2 + index * 0.4
            right = left + 1.2
            rows.append([f"g{index}", f"{left:.3f}", f"{right:.3f}", f"{(left+right)/2:.3f}"])
        return rows

    def _hu(self):
        rows = [["t", "Rep1", "Rep2", "Rep3"]]
        for index in range(8):
            left = 67.90 + index * 0.11
            right = left + 2.50
            mid = round((left + right) / 2, 2)
            left_text = f"{left:.14f}" if index == 0 else f"{left:.2f}"
            rows.append([str(index), left_text, f"{right:.2f}", f"{mid:.2f}"])
        return rows

    def _ints(self):
        rows = [["Time", "Control", "", ""]]
        for index in range(8):
            left = 100000 + index * 1000
            right = left + 4000
            rows.append([str(index), str(left), str(right), str((left + right) // 2)])
        return rows

    def _mean_below(self):
        rows = self._simple(["t", "a", "b", "c"], 8)
        rows.append(["Mean", "1.1", "2.2", "3.3"])
        return rows

    def _rep4(self):
        rows = [["t", "Rep1", "Rep2", "Rep3", "Rep4"]]
        for index in range(8):
            left = 20 + index * 1.41
            right = left + 8.2
            rows.append([str(index), f"{left:.2f}", f"{right:.2f}", f"{(left+right)/2:.2f}", f"{0.2 + index * 0.03:.3f}"])
        return rows

    def _rows(self):
        rows = [["Condition", "R1", "R2", "R3"]]
        for index in range(8):
            left = 18 + index * 1.4
            right = left + 5.2
            left_text = "71.09999999999999" if index == 1 else f"{left:.2f}"
            mid = 72.62 if index == 1 else (left + right) / 2
            right_text = "74.14" if index == 1 else f"{right:.2f}"
            if index == 1:
                left_text, right_text, mid_text = "71.09999999999999", "74.14", "72.62"
            else:
                mid_text = f"{mid:.2f}"
            rows.append([f"c{index}", left_text, right_text, mid_text])
        return rows

    def _vert(self):
        rows = [[f"c{i}" for i in range(1, 7)]]
        lefts = [10.2 + i * 1.3 for i in range(6)]
        rights = [value + 4.4 for value in lefts]
        mids = [(a + b) / 2 for a, b in zip(lefts, rights)]
        rows.append([f"{v:.2f}" for v in lefts])
        rows.append([f"{v:.2f}" for v in rights])
        rows.append([f"{v:.2f}" for v in mids])
        return rows

    def _intlow(self):
        rows = [["t", "a", "b", "c", "d", "e"]]
        values = [100, 101, 104, 107, 110, 103, 108, 105]
        for index in range(8):
            rows.append([str(index), *[str(values[(index + col) % len(values)]) for col in range(5)]])
        return rows

    def _lowprec(self):
        rows = [["t", "a", "b", "c"]]
        pattern = [("1.2", "1.3", "1.2"), ("1.4", "1.4", "1.3"), ("1.2", "1.1", "1.5"), ("1.5", "1.2", "1.4")]
        for index in range(8):
            rows.append([str(index), *pattern[index % len(pattern)]])
        return rows

    def _lowprec5(self):
        rows = [["t", "a", "b", "c", "d", "e"]]
        pattern = ["1.1", "1.7", "1.8", "1.5", "1.3"]
        for index in range(8):
            rows.append([str(index), *[pattern[(index + col) % 5] for col in range(5)]])
        return rows

    def _simple(self, header, n):
        rows = [header]
        for index in range(n):
            left = 12 + index * 0.8
            right = left + 2.6
            rows.append([str(index), f"{left:.2f}", f"{right:.2f}", f"{(left+right)/2:.2f}"])
        return rows


if __name__ == "__main__":
    unittest.main()
