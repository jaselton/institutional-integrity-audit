import json
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import unquote

from integrity_audit.crossref import lookup_updates
from integrity_audit.errors import AuditError
from integrity_audit.notices import check_notices
from integrity_audit.sheets import check_spreadsheet
from tests.xlsx_fixture import write_xlsx

FOUND = "10.5555/example.university.fictional.001"
MISSING = "10.5555/example.university.fictional.099"
OUTSIDE = "10.9999/example.university.fictional.datacite"


class NoticeFetch:
    def __init__(
        self,
        *,
        fail_crossref: bool = False,
        fail_openalex: bool = False,
        fail_agency: bool = False,
    ):
        self.fail_crossref = fail_crossref
        self.fail_openalex = fail_openalex
        self.fail_agency = fail_agency
        self.crossref_calls = 0
        self.agency_calls = 0
        self.batch_sizes: list[int] = []

    def __call__(self, url, method="GET", payload=None, mailto=None, **kwargs):
        url = unquote(url)
        if "api.openalex.org" in url:
            if self.fail_openalex:
                raise AuditError("HTTP 429 from api.openalex.org: rate limited")
            return {"results": []}
        if url.endswith("/agency"):
            self.agency_calls += 1
            doi = url.rsplit("/works/", 1)[-1].rsplit("/agency", 1)[0]
            if self.fail_agency:
                raise AuditError("HTTP 503 from api.crossref.org: unavailable")
            if doi == OUTSIDE:
                return {"message": {"agency": {"id": "datacite"}}}
            raise AuditError("HTTP 404 from api.crossref.org: not found")
        if "api.crossref.org/works" in url:
            self.crossref_calls += 1
            if "filter=" in url:
                filt = url.split("filter=", 1)[-1].split("&", 1)[0]
                dois = [part.split("doi:", 1)[-1] for part in filt.split(",") if "doi:" in part]
                self.batch_sizes.append(len(dois))
            if self.fail_crossref:
                raise AuditError("HTTP 429 from api.crossref.org: rate limited")
            items = []
            if FOUND in url:
                items.append(
                    {
                        "DOI": FOUND,
                        "title": ["Tidal biofilm growth under a fictional nutrient pulse"],
                        "updated-by": [],
                    }
                )
            return {"message": {"items": items}}
        raise AssertionError(f"unexpected url {url}")


class NoticeLookupTests(unittest.TestCase):
    def test_failed_crossref_lookup_is_not_missing(self):
        fetch = NoticeFetch(fail_crossref=True)
        result = check_notices([FOUND], fetch=fetch, quiet=True)
        paper = result["papers"][0]
        self.assertEqual(paper["crossref_status"], "failed")
        self.assertFalse(paper["crossref_found"])
        self.assertEqual(result["lookup_failed"], 1)
        self.assertEqual(result["unresolved_dois"], [FOUND])
        self.assertEqual(result["not_found"], 0)
        self.assertGreaterEqual(fetch.crossref_calls, 2)

    def test_missing_and_outside_crossref_are_counted_separately(self):
        fetch = NoticeFetch()
        result = check_notices(
            [FOUND, MISSING, OUTSIDE],
            fetch=fetch,
            quiet=True,
            no_doi=[{"title": "A theory note with no measurements", "reason": "no DOI"}],
        )
        by_doi = {paper["doi"]: paper for paper in result["papers"]}
        self.assertEqual(by_doi[FOUND]["crossref_status"], "found")
        self.assertEqual(by_doi[MISSING]["crossref_status"], "not_in_crossref")
        self.assertEqual(by_doi[OUTSIDE]["registration_agency"], "datacite")
        self.assertEqual(result["not_in_crossref"], 2)
        self.assertEqual(result["outside_crossref"], 1)
        self.assertEqual(result["no_doi"], 1)
        self.assertEqual(result["lookup_failed"], 0)

    def test_crossref_batches_about_twenty_dois(self):
        fetch = NoticeFetch()
        dois = [f"10.5555/example.university.fictional.{index:03d}" for index in range(1, 26)]
        lookup_updates(dois, fetch=fetch, quiet=True, batch_size=20)
        self.assertEqual(fetch.batch_sizes[0], 20)
        self.assertEqual(fetch.batch_sizes[1], 5)

    def test_agency_lookup_is_cached_by_prefix_and_404_is_not_retried(self):
        fetch = NoticeFetch()
        missing = [f"10.5555/example.university.fictional.miss{index}" for index in range(8)]
        lookup_updates(missing, fetch=fetch, quiet=True)
        self.assertEqual(fetch.agency_calls, 1)

    def test_agency_lookup_failure_is_reported(self):
        fetch = NoticeFetch(fail_agency=True)
        result = check_notices([MISSING], fetch=fetch, quiet=True)
        self.assertEqual(result["papers"][0]["agency_lookup_status"], "failed")
        self.assertEqual(result["agency_lookup_failed"], 1)
        self.assertGreaterEqual(fetch.agency_calls, 2)


class WorkbookSheetTests(unittest.TestCase):
    def test_identical_blocks_across_sheets_report_locations_and_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-conditions.xlsx",
                {
                    "control": [
                        ["condition", "hour", "reading"],
                        ["control", "1", "1.11"],
                        ["control", "2", "2.22"],
                        ["control", "3", "3.33"],
                        ["control", "4", "4.44"],
                        ["control", "5", "5.55"],
                    ],
                    "treated": [
                        ["condition", "hour", "reading"],
                        ["treated", "1", "1.11"],
                        ["treated", "2", "2.22"],
                        ["treated", "3", "3.33"],
                        ["treated", "4", "4.44"],
                        ["treated", "5", "5.55"],
                    ],
                },
            )
            result = check_spreadsheet(path)
            self.assertEqual(result["sheets_checked"], ["control", "treated"])
            flag = next(
                item for item in result["flags"] if item["check"] == "cross_sheet_identical_block"
            )
            locations = flag["details"]["locations"]
            sheets = {item["sheet"] for item in locations}
            self.assertEqual(sheets, {"control", "treated"})
            refs = {item["ref"] for item in locations}
            self.assertTrue(any(ref.startswith("C") for ref in refs))
            labels = [item["nearby_labels"] for item in locations]
            self.assertTrue(any(label.get("row_label") == "control" for label in labels))
            self.assertTrue(any(label.get("row_label") == "treated" for label in labels))
            self.assertTrue(any(label.get("column_label") == "reading" for label in labels))
            self.assertIn("repeated axes", result["review_before_keeping"])

    def test_sheet_flag_limits_check_to_one_worksheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-conditions.xlsx",
                {
                    "control": [
                        ["condition", "reading"],
                        ["control", "1.11"],
                        ["control", "2.22"],
                        ["control", "3.33"],
                        ["control", "4.44"],
                        ["control", "5.55"],
                    ],
                    "treated": [
                        ["condition", "reading"],
                        ["treated", "9.11"],
                        ["treated", "8.22"],
                        ["treated", "7.33"],
                        ["treated", "6.44"],
                        ["treated", "5.01"],
                    ],
                },
            )
            result = check_spreadsheet(path, sheet="treated")
            self.assertEqual(result["sheet"], "treated")
            self.assertNotIn("sheets_checked", result)
            checks = {flag["check"] for flag in result["flags"]}
            self.assertNotIn("cross_sheet_identical_block", checks)

    def test_notice_inputs_count_papers_without_doi(self):
        from integrity_audit.io_util import load_notice_inputs

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "papers.json"
            path.write_text(
                json.dumps(
                    {
                        "works": [
                            {"doi": FOUND, "title": "Tidal biofilm growth under a fictional nutrient pulse"},
                            {"doi": None, "title": "A theory note with no measurements"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            loaded = load_notice_inputs(path)
            self.assertEqual(loaded["dois"], [FOUND])
            self.assertEqual(len(loaded["no_doi"]), 1)

    def test_horizontal_block_under_a_different_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-horizontal.xlsx",
                {
                    "control": [
                        ["Assay block"],
                        ["control", "1.11", "2.22", "3.33", "4.44", "5.55", "6.66"],
                    ],
                    "treated": [
                        ["Assay block"],
                        ["treated", "1.11", "2.22", "3.33", "4.44", "5.55", "6.66"],
                    ],
                },
            )
            result = check_spreadsheet(path)
            flag = next(
                item for item in result["flags"] if item["check"] == "cross_sheet_identical_block"
            )
            refs = {item["ref"] for item in flag["details"]["locations"]}
            self.assertIn("B2:G2", refs)
            labels = [item["nearby_labels"] for item in flag["details"]["locations"]]
            self.assertTrue(any(label.get("row_label") == "control" for label in labels))
            self.assertTrue(any(label.get("row_label") == "treated" for label in labels))
            self.assertTrue(any(label.get("section_heading") == "Assay block" for label in labels))

    def test_empty_and_chart_sheets_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-skipped.xlsx",
                {
                    "blank": [],
                    "chart": [],
                    "readings": [
                        ["condition", "reading"],
                        ["control", "1.11"],
                        ["control", "2.22"],
                        ["control", "3.33"],
                        ["control", "4.44"],
                        ["control", "5.55"],
                    ],
                },
                chart_sheets={"chart"},
            )
            result = check_spreadsheet(path)
            self.assertEqual(result["sheets_checked"], ["readings"])
            skipped = {item["sheet"] for item in result["sheets_skipped"]}
            self.assertEqual(skipped, {"blank", "chart"})

    def test_omitted_blank_rows_keep_real_cell_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-gap.xlsx",
                {
                    "left": [
                        ["reading"],
                        ["1.11"],
                        ["2.22"],
                        ["3.33"],
                        ["4.44"],
                        ["5.55"],
                    ],
                    "right": [
                        ["reading"],
                        ["1.11"],
                        ["2.22"],
                        ["3.33"],
                        ["4.44"],
                        ["5.55"],
                    ],
                },
                row_numbers={
                    "left": [1, 11, 12, 13, 14, 15],
                    "right": [1, 11, 12, 13, 14, 15],
                },
            )
            result = check_spreadsheet(path)
            flag = next(
                item for item in result["flags"] if item["check"] == "cross_sheet_identical_block"
            )
            refs = {item["ref"] for item in flag["details"]["locations"]}
            self.assertIn("A11:A15", refs)

    def test_low_information_runs_are_not_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-zeros.xlsx",
                {
                    "left": [["0", "0", "0", "0", "0", "0"]],
                    "right": [["0", "0", "0", "0", "0", "0"]],
                },
            )
            result = check_spreadsheet(path)
            checks = {flag["check"] for flag in result["flags"]}
            self.assertNotIn("cross_sheet_identical_block", checks)

    def test_reasonably_sized_workbook_finishes_quickly(self):
        sheets = {}
        for sheet_index, name in enumerate(("alpha", "beta", "gamma")):
            rows = []
            for row in range(2000):
                rows.append([f"{(sheet_index + 1) * 100000 + row * 20 + col + 0.123:.3f}" for col in range(20)])
            sheets[name] = rows
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-large.xlsx", sheets)
            started = time.perf_counter()
            result = check_spreadsheet(path)
            elapsed = time.perf_counter() - started
        self.assertEqual(result["sheets_checked"], ["alpha", "beta", "gamma"])
        self.assertLess(elapsed, 8.0)

    def test_non_finite_cells_do_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-nan.xlsx",
                {
                    "left": [
                        ["reading"],
                        ["1.11"],
                        ["NaN"],
                        ["2.22"],
                        ["3.33"],
                        ["4.44"],
                        ["5.55"],
                        ["inf"],
                    ],
                    "right": [
                        ["reading"],
                        ["1.11"],
                        ["2.22"],
                        ["3.33"],
                        ["4.44"],
                        ["5.55"],
                        ["6.66"],
                    ],
                },
            )
            result = check_spreadsheet(path)
            checks = {flag["check"] for flag in result["flags"]}
            self.assertIn("impossible_values", checks)

    def test_shared_columns_across_seven_sheets_finish_quickly(self):
        shared = [f"{row + 0.123:.3f}" for row in range(3000)]
        sheets = {}
        for index in range(7):
            rows = [["shared_a", "shared_b", "unique"]]
            for row in range(3000):
                rows.append([shared[row], shared[row], f"{index + 1}.{row}.9"])
            sheets[f"sheet{index}"] = rows
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(Path(tmp) / "fictional-shared.xlsx", sheets)
            started = time.perf_counter()
            result = check_spreadsheet(path)
            elapsed = time.perf_counter() - started
        self.assertEqual(len(result["sheets_checked"]), 7)
        self.assertLess(elapsed, 3.0)
        refs = [
            location["ref"]
            for flag in result["flags"]
            if flag["check"] == "cross_sheet_identical_block"
            for location in flag["details"]["locations"]
        ]
        self.assertTrue(any(ref.startswith("A") for ref in refs))

    def test_mostly_zero_column_finishes_quickly(self):
        rows = [["reading"]]
        for row in range(3000):
            rows.append(["0" if row % 400 else f"{row + 1.25:.2f}"])
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-zeros-column.xlsx",
                {"left": rows, "right": rows},
            )
            started = time.perf_counter()
            result = check_spreadsheet(path)
            elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 3.0)
        self.assertEqual(result["sheets_checked"], ["left", "right"])

    def test_contained_match_is_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-contained.xlsx",
                {
                    "left": [
                        ["label", "b", "c", "d", "e", "f", "g", "h"],
                        ["row", "1.11", "2.22", "3.33", "4.44", "5.55", "6.66", "7.77"],
                        ["row", "8.11", "9.22", "1.33", "2.44", "3.55", "4.66", "5.77"],
                    ],
                    "right": [
                        ["label", "b", "c", "d", "e", "f", "g", "h"],
                        ["row", "1.11", "2.22", "3.33", "4.44", "5.55", "6.66", "7.77"],
                        ["row", "8.11", "9.22", "1.33", "2.44", "3.55", "4.66", "5.77"],
                    ],
                },
            )
            result = check_spreadsheet(path)
            refs = [
                tuple(sorted(location["ref"] for location in flag["details"]["locations"]))
                for flag in result["flags"]
                if flag["check"] == "cross_sheet_identical_block"
            ]
            self.assertTrue(any("B2:H3" in pair for pair in refs))
            self.assertFalse(any("D3:H3" in pair for pair in refs))

    def test_section_heading_ignores_previous_row_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-heading.xlsx",
                {
                    "left": [
                        ["Assay block"],
                        ["control", "1.11", "2.22", "3.33", "4.44", "5.55"],
                        ["treated", "6.11", "7.22", "8.33", "9.44", "1.55"],
                    ],
                    "right": [
                        ["Assay block"],
                        ["control", "1.11", "2.22", "3.33", "4.44", "5.55"],
                        ["treated", "6.11", "7.22", "8.33", "9.44", "1.55"],
                    ],
                },
            )
            result = check_spreadsheet(path)
            headings = [
                location["nearby_labels"].get("section_heading")
                for flag in result["flags"]
                if flag["check"] == "cross_sheet_identical_block"
                for location in flag["details"]["locations"]
            ]
            self.assertTrue(headings)
            self.assertTrue(all(heading == "Assay block" for heading in headings))
            self.assertFalse(any(heading == "control" for heading in headings))
            row_labels = [
                location["nearby_labels"].get("row_labels")
                for flag in result["flags"]
                if flag["check"] == "cross_sheet_identical_block"
                for location in flag["details"]["locations"]
            ]
            self.assertTrue(any(labels == ["control", "treated"] for labels in row_labels))

    def test_match_starting_with_low_information_window_is_found(self):
        varied = [f"{index + 1.25:.2f}" for index in range(50)]
        rows = [["reading"]] + [["0"]] * 5 + [[value] for value in varied]
        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-leading-zeros.xlsx",
                {"left": rows, "right": rows},
            )
            result = check_spreadsheet(path)
            flag = next(
                item for item in result["flags"] if item["check"] == "cross_sheet_identical_block"
            )
            refs = {location["ref"] for location in flag["details"]["locations"]}
            self.assertIn("A2:A56", refs)
            self.assertEqual(flag["matching_points"], 55)

    def test_blank_first_row_uses_first_populated_header(self):
        from integrity_audit.xlsx import read_xlsx, read_xlsx_grid

        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(
                Path(tmp) / "fictional-offset-header.xlsx",
                {
                    "data": [
                        [],
                        ["condition", "reading"],
                        ["control", "1.11"],
                        ["control", "2.22"],
                        ["control", "3.33"],
                        ["control", "4.44"],
                        ["control", "5.55"],
                        [],
                    ]
                },
                row_numbers={"data": [1, 4, 5, 6, 7, 8, 9, 40]},
            )
            header, body = read_xlsx(path, sheet="data")
            self.assertEqual(header, ["condition", "reading"])
            self.assertEqual(len(body), 5)
            grid = read_xlsx_grid(path, sheet="data")
            self.assertEqual(grid["max_row"], 9)
            result = check_spreadsheet(path, sheet="data")
            self.assertEqual(result["columns"], ["condition", "reading"])


if __name__ == "__main__":
    unittest.main()
