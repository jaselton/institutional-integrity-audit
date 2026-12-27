import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "integrity_audit", *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


class CliTests(unittest.TestCase):
    def test_help(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("integrity-audit demo", result.stdout)

    def test_missing_file_message(self):
        result = run_cli("sheets", "examples/example-university/data/does-not-exist.csv")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("file not found", result.stderr)
        self.assertIn("hint:", result.stderr)

    def test_demo_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("demo", "--out", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("FICTIONAL EXAMPLE DATA", result.stdout)
            self.assertIn("Output files are in", result.stdout)
            self.assertIn("Seeded RNG recipe matches: 20 of 20 values", result.stdout)
            self.assertTrue((Path(tmp) / "summary-chart.svg").exists())
            json_result = run_cli("demo", "--out", tmp, "--json")
            self.assertEqual(json_result.returncode, 0, json_result.stderr)
            summary = json.loads(json_result.stdout)
            self.assertEqual(summary["rng_recipe_matches"], 20)
            self.assertTrue(summary["sample_count_flag"])
            self.assertEqual(summary["sheet_flags"]["benign_replicates.csv"], 0)
            self.assertGreater(summary["sheet_flags"]["offset_scale.csv"], 0)


if __name__ == "__main__":
    unittest.main()
