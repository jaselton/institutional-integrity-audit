import json
import unittest
from pathlib import Path

from integrity_audit.history import combine, evaluate, record


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(
            (Path(__file__).resolve().parents[1] / "examples/history.json").read_text()
        )
        self.p = self.data["papers"][0]

    def hits(self, index):
        return evaluate(self.data)[index - 1]["details"]["matches"]

    def test_no_data(self):
        rows = evaluate({})
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["state"] == "gap" for r in rows))

    def test_observations(self):
        def snap(d, t):
            return {
                "doi": self.p["doi"],
                "versions": [{"at": d, "source": "fixture", "fields": {"result": t}}],
            }

        self.data = combine(
            [
                {"papers": [snap("2020-01-01", "P = .07")]},
                {
                    "history": {
                        "papers": [
                            snap("2020-02-01", " P = .07 "),
                            snap("2020-04-01", "P = .04"),
                        ]
                    }
                },
            ]
        )
        self.assertEqual(len(self.hits(1)), 1)
        self.assertEqual(self.hits(1)[0]["before"], " P = .07 ")

    def test_records(self):
        self.assertTrue(any(h["doi"] == self.p["doi"] for h in self.hits(2)))
        self.assertIn("erratum", self.hits(4)[0]["labels"])
        self.assertFalse(self.hits(8))
        self.p["updates"] = []
        self.assertEqual(self.hits(8)[0]["candidate"], self.p["doi"])

    def test_availability(self):
        obs = {"2025-01-01": 200, "2025-01-02": 404, "2025-01-03": 403}
        self.p["resources"] = {"example": obs}
        self.assertFalse(self.hits(3))
        obs["2025-01-04"] = 410
        self.assertEqual(len(self.hits(3)), 1)
        obs["2025-01-05"] = 200
        self.assertFalse(self.hits(3))

    def test_trial(self):
        self.assertFalse(self.hits(5))
        self.data["trials"][0]["reported"] = []
        self.assertEqual(self.hits(5)[0]["unmatched"], ["Time to Recovery"])

    def test_buffer(self):
        c = self.data["citations"][0]
        self.assertEqual(self.hits(6)[0]["screen"], "unclassified")
        c.update(published="2020-12-03", context="was retracted")
        self.assertFalse(self.hits(6))
        c["published"] = "2020-12-04"
        self.assertEqual(self.hits(6)[0]["screen"], "notice mentioned")
        c["context"] = "using the estimates"
        self.assertEqual(self.hits(6)[0]["screen"], "possible reliance")

    def test_grants(self):
        key = self.hits(7)[0]["award"]
        item = {"id": key, "year": 2020, "usd": 50}
        self.data["awards"] = [item, item]
        self.assertEqual(evaluate(self.data)[6]["details"]["linked_usd"], 50)
        self.data["awards"].append(dict(item, usd=10))
        self.assertTrue(evaluate(self.data)[6]["details"]["award_years"][0]["conflict"])

    def test_batch(self):
        self.data = {
            "papers": [
                {
                    "doi": "fixture" + str(j),
                    "venue": "Demo",
                    "retracted": True,
                    "retracted_on": "2020-06-04",
                }
                for j in range(3)
            ]
        }
        self.assertEqual(len(self.hits(9)), 1)
        self.data["papers"][0]["reason"] = "compromised peer review"
        self.assertEqual(len(self.hits(9)), 2)

    def test_authors(self):
        self.assertEqual(len(self.hits(10)), 2)
        self.p["authors"].pop()
        self.assertFalse(self.hits(10))

    def test_controls(self):
        self.assertTrue(self.hits(11))
        for p in self.data["papers"]:
            p["counts"].pop("2018", None)
        self.assertFalse(self.hits(11))

    def test_validation(self):
        self.assertEqual(self.hits(12)[0]["specificity"], 1)
        self.data["reviews"][0]["flag"] = False
        self.assertEqual(self.hits(12)[0]["false_negative"], 1)

    def test_notice_direction(self):
        n = record(
            "a",
            {"DOI": "a", "title": ["Retraction: old title"]},
            {},
            {"doi": "a", "is_retracted": True},
            "now",
        )
        self.assertTrue(n["is_notice"])
        self.assertIsNone(n["retracted"])
        self.assertFalse(record("b", {"DOI": "a"}, {}, {}, "now")["indexes"])
