import unittest
from unittest.mock import patch
from integrity_audit.intake import Audit
from integrity_audit.openalex import affiliation_flags


class CountryTests(unittest.TestCase):
    def test_shared_papers(self):
        affiliations = affiliation_flags({"authorships": [{"institutions": [
            {"country_code": code, "display_name": code} for code in ["IN", "IN", "CN"]]}]})
        record = dict(id="W1", is_retracted=True, **affiliations)
        audit = Audit()
        audit.countries([record, record, dict(id="W2", **affiliations)])
        row = audit.entries[0]
        self.assertEqual(row["state"], "review")
        groups = row["details"]["groups"]
        self.assertEqual(set(groups), {"IN", "CN"})
        for group in groups.values():
            self.assertEqual(len(group["papers"]), 2)
            self.assertEqual(group["retractions"], 1)

    def test_no_guessing(self):
        for code in ["", "XX", None, "invalid"]:
            data = affiliation_flags({"authorships": [{"countries": ["US"],
                "institutions": [{"country_code": code}]}]})
            self.assertTrue(data["affiliation_gap"])
            self.assertEqual(data["institutions_by_country"], {})

    def test_equal_thresholds(self):
        for code in ["CN", "IN", "US"]:
            audit = Audit()
            audit.countries([dict(id="W1", institutions_by_country={code: ["A"]})])
            self.assertEqual(audit.entries[0]["state"], "checked")

    @patch("integrity_audit.intake.request_json")
    def test_match_only_target_doi(self, get):
        get.return_value = {"results": [{"doi": "10.1234/other", "is_retracted": True}]}
        audit = Audit()
        audit.paper_countries("10.1234/target")
        self.assertEqual(audit.entries[0]["state"], "gap")
