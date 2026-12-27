import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from integrity_audit.chart import render_chart
from integrity_audit.hygiene import check_works
from integrity_audit.rng import screen, verify_recipe

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "example-university"


class HygieneTests(unittest.TestCase):
    def test_example_hygiene_flags(self):
        papers = json.loads((EXAMPLE / "papers.json").read_text(encoding="utf-8"))
        result = check_works(papers["works"], year_from=2018, year_to=2024, source="example-university-papers")
        checks = {flag["check"] for flag in result["flags"]}
        self.assertIn("duplicates", checks)
        self.assertIn("missing_years", checks)
        self.assertIn("gaps", checks)


class RngTests(unittest.TestCase):
    def test_recipe_matches_example(self):
        values = []
        lines = (EXAMPLE / "data" / "rng_series.csv").read_text(encoding="utf-8").splitlines()[1:]
        for line in lines:
            values.append(float(line.split(",")[1]))
        result = verify_recipe(values, generator="python", seed=123, loc=10.0, scale=2.0, decimals=4)
        self.assertTrue(result["all_match"])
        self.assertEqual(result["matching_points"], 20)

    def test_rngdetect_wrapper_uses_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            fake = bindir / "rngdetect"
            fake.write_text("#!/bin/sh\necho screened \"$2\"\n", encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            target = Path(tmp) / "table.csv"
            target.write_text("a\n1\n", encoding="utf-8")
            old = os.environ.get("PATH", "")
            os.environ["PATH"] = str(bindir) + os.pathsep + old
            try:
                result = screen(target)
            finally:
                os.environ["PATH"] = old
            self.assertEqual(result["returncode"], 0)
            self.assertIn("screened", result["stdout"])
            self.assertTrue(result["input_sha256"])


class ChartTests(unittest.TestCase):
    def test_chart_writes_svg(self):
        spec = json.loads((EXAMPLE / "chart-spec.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "chart.svg"
            render_chart(spec, out)
            text = out.read_text(encoding="utf-8")
            self.assertIn("<svg", text)
            self.assertIn("Four fictional papers", text)
            self.assertIn("not tracked", text)


if __name__ == "__main__":
    unittest.main()
