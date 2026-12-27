import json
import tempfile
import unittest
from pathlib import Path

from integrity_audit.ids import normalize_doi, short_openalex_id
from integrity_audit.io_util import load_dois


class IdTests(unittest.TestCase):
    def test_normalize_doi(self):
        self.assertEqual(normalize_doi("https://doi.org/10.5555/Example.University.Fictional.001"), "10.5555/example.university.fictional.001")
        self.assertIsNone(normalize_doi("not-a-doi"))

    def test_openalex_id(self):
        self.assertEqual(short_openalex_id("https://openalex.org/A123"), "A123")
        self.assertIsNone(short_openalex_id("Lumen Harbor"))


class DoiFileTests(unittest.TestCase):
    def test_load_dois_from_works_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "papers.json"
            path.write_text(
                json.dumps({"works": [{"doi": "10.5555/example.university.fictional.001"}, {"doi": "10.5555/example.university.fictional.001"}]}),
                encoding="utf-8",
            )
            self.assertEqual(load_dois(path), ["10.5555/example.university.fictional.001"])


if __name__ == "__main__":
    unittest.main()
