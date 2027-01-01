"""Synthetic, offline acceptance checks for investigation intake."""
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from integrity_audit.errors import AuditError
from integrity_audit.intake import compare_citation, extract_dois, investigate
from integrity_audit.local_app import make_server
from tests.xlsx_fixture import write_xlsx

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "examples/evidence/practice-paper.pdf"


def entries(report, label):
    return [item for item in report["checks"] if item["check"] == label]


class IntakeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "records.csv"

    @patch("integrity_audit.intake.check_notices", side_effect=AssertionError)
    def test_offline_pdf(self, lookup):
        report = investigate(path=PAPER)
        lookup.assert_not_called()
        self.assertEqual(entries(report, "Probability range")[0]["state"], "review")
        self.assertEqual(entries(report, "Image matching")[0]["state"], "off")
        self.assertEqual(entries(report, "Public lookups")[0]["state"], "off")
        self.assertEqual(len(entries(report, "Sample counts")), 2)
        self.assertIn("10.9999/example.practice", entries(report, "DOI candidates")[0]["details"])
        self.assertNotIn(str(PAPER.parent), json.dumps(report))

    def test_approved_panels(self):
        report = investigate(path=PAPER, images=True)
        pairs = entries(report, "Embedded images")[0]["details"]["pairs"]
        self.assertEqual(pairs, [["Page 1, image 1", 90, False, "Page 1, image 2"]])

    def test_corrupt_pdf(self):
        path = self.file.with_suffix(".pdf")
        path.write_bytes(b"not a PDF")
        report = investigate(path=path)
        self.assertEqual(entries(report, "PDF reader")[0]["state"], "gap")

    def test_workbook(self):
        path = self.file.with_suffix(".xlsx")
        write_xlsx(path, {"Groups": [["Group", "Value"], ["A","1"], ["A","2"], ["B","4"], ["B","6"]],
                          "Counts": [["n", "binary mean", "sd"], ["10", "0.20", "0.30"]],
                          "Trials": [["trial","date","key","measure","role","time_frame"],
                                     ["T","2020-01-01","x","score","primary","3 days"],
                                     ["T","2021-01-01","x","score","secondary","3 days"]]})
        report = investigate(path=path)
        self.assertEqual(entries(report, "Welch comparison")[0]["state"], "checked")
        for check in ["Binary summary", "Trial history"]:
            self.assertEqual(entries(report, check)[0]["state"], "review")
        self.assertNotIn(str(path.parent), json.dumps(report))

    def test_no_binary_guess(self):
        self.file.write_text("n,mean,sd\n10,0.20,0.30\n")
        self.assertEqual(entries(investigate(path=self.file), "Binary summary")[0]["state"], "gap")

    def test_no_private_lookup(self):
        self.file.write_text("title,doi\nExample,10.1234/alpha\n")
        with patch("integrity_audit.intake.check_notices", return_value={"papers":[]}) as lookup:
            investigate(path=self.file)
            lookup.assert_not_called()
            investigate(path=self.file, online=True)
            self.assertEqual(lookup.call_args.args[0], ["10.1234/alpha"])

    def test_doi(self):
        pub = {"DOI":"10.1234/source","title":["Fiction"],"reference":[{"DOI":"10.1234/child"},{}]}
        with patch("integrity_audit.intake.request_json", return_value={"message":pub}), \
             patch("integrity_audit.intake.check_notices",return_value={"papers":[]}) as lookup:
            report = investigate("https://doi.org/10.1234/source")
            self.assertEqual(report["subject"], "Fiction")
            self.assertEqual(lookup.call_args.args[0], ["10.1234/source","10.1234/child"])
            self.assertEqual(entries(report, "Bibliography")[0]["state"], "gap")

    def test_invalid_input(self):
        for value in ("", "/tmp/private.pdf", "draft.xlsx", "https://example.org", "10.bad"):
            with self.assertRaises(AuditError):
                investigate(value)
        self.assertEqual(list(extract_dois("(10.1234/sub(a)).")), ["10.1234/sub(a)"])

    def test_preserve_style_uncertainty(self):
        ref = dict(doi="10.1234/a", title="X", first_author="AB Smith", venue="J. Bio.", year="2008")
        record = dict(ref, first_author="Smith", venue="Journal of Biology")
        self.assertEqual(compare_citation(ref, record)["status"], "style")
        self.assertEqual(compare_citation(ref, dict(record, year="2010"))["differences"], ["year"])

    def test_person(self):
        profiles = {"results":[dict(id=i,display_name="Example",works_count=1) for i in ("A1","A2")]}
        with patch("integrity_audit.intake.resolve_author", return_value=profiles), \
             patch("integrity_audit.intake.list_works", return_value={"works":[dict(id="W1",doi=None)],
                                                                   "openalex_count":2}) as works, \
             patch("integrity_audit.intake.lookup_grants", return_value={}) as grants:
            self.assertEqual(len(investigate("Example")["candidates"]),2)
            investigate("Example",author_id="A9")
            works.assert_not_called()
            grants.assert_not_called()
            report=investigate("Example",author_id="A2",grants=True)
            self.assertEqual(works.call_args.kwargs["author_id"], "A2")
            self.assertEqual(grants.call_count,2)
            self.assertEqual(entries(report,"Publication coverage")[0]["state"],"gap")
            self.assertTrue(entries(report,"Missing DOI"))

    def test_network_failure(self):
        with patch("integrity_audit.intake.resolve_author",side_effect=RuntimeError("secret")):
            report=investigate("Example")
        self.assertEqual(report["counts"],{"gap":1})
        self.assertNotIn("secret",json.dumps(report))

    def test_local_upload(self):
        with make_server() as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with HTTPConnectionContext(server.host) as client:
                    client.request("POST","/run",body="data")
                    self.assertEqual(client.getresponse().status,403)
                    headers={"X-Format":".tsv","Origin":"http://"+server.host,"X-Audit":server.token}
                    client.request("POST","/run",body="stated\tplotted\n4\t3\n",headers=headers)
                    data=json.load(client.getresponse())
                    self.assertEqual(entries(data,"Sample counts")[0]["state"],"review")
            finally:
                server.shutdown()
                thread.join()


class HTTPConnectionContext(HTTPConnection):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class ArticleTests(unittest.TestCase):
    def test_title_style(self):
        record = {"doi":"10.1234/title", "title":"Researcher's Study"}
        result = compare_citation(dict(record, title="Researcher&apos;s study."), record)
        self.assertEqual(result["differences"], [])
        self.assertEqual(result["possible_style_variants"], ["title"])

    def test_open_copy(self):
        import io
        from integrity_audit.intake import Audit
        record = dict(doi="10.1234/paper", pmcid="PMC321", isOpenAccess="Y")
        xml = b"""<article><front><article-meta><article-id pub-id-type="doi">10.1234/paper</article-id>
          </article-meta></front><body><p>Test p = 1.5</p>
          <table><tr><th>stated</th><th>plotted</th></tr><tr><td>9</td><td>7</td></tr></table>
          <table><tr><td colspan="2">skip</td></tr></table></body></article>"""
        with patch("integrity_audit.intake.request_json", return_value={"resultList":{"result":[record]}}), \
             patch("integrity_audit.intake.urlopen", side_effect=[TimeoutError(),io.BytesIO(xml),io.BytesIO(xml.replace(b"/paper",b"/wrong"))]):
            audit = Audit()
            audit.open_article(record["doi"])
            report = audit.finish()
            self.assertEqual(entries(report,"Sample counts")[0]["state"],"review")
            self.assertEqual(entries(report,"Article table 2")[0]["state"],"gap")
            self.assertEqual(entries(report,"Probability range")[0]["state"],"review")
            other = Audit()
            other.open_article(record["doi"])
            self.assertEqual(other.finish()["counts"],{"gap":1})
