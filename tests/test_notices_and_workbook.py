import json
import tempfile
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
OUTSIDE = "10.5555/example.university.fictional.datacite"


class NoticeFetch:
    def __init__(self, *, fail_crossref: bool = False, fail_openalex: bool = False):
        self.fail_crossref = fail_crossref
        self.fail_openalex = fail_openalex
        self.crossref_calls = 0
        self.batch_sizes: list[int] = []

    def __call__(self, url, method="GET", payload=None, mailto=None, **kwargs):
        url = unquote(url)
        if "api.openalex.org" in url:
            if self.fail_openalex:
                raise AuditError("HTTP 429 from api.openalex.org: rate limited")
            return {"results": []}
        if url.endswith("/agency"):
            doi = url.rsplit("/works/", 1)[-1].rsplit("/agency", 1)[0]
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
            labels = [label for item in locations for label in item["nearby_labels"]]
            self.assertTrue(any("control" in label for label in labels))
            self.assertTrue(any("treated" in label for label in labels))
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


if __name__ == "__main__":
    unittest.main()
