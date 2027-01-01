import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from fractions import Fraction
from pathlib import Path

from integrity_audit.cli import main
from integrity_audit.errors import AuditError
from integrity_audit.review import binary, bounds, review

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "examples/evidence"
EXPECTED = {
    "references": ["aligned", "review", "gap"],
    "notices": ["target_match", "notice_itself", "conflict", "gap", "no_local_match"],
    "coverage": ["reconciled", "gap", "gap", "gap"],
    "binary": ["compatible", "review", "gap", "ineligible"],
    "panels": ["candidate", "control_review", "no_exact_match", "gap"],
    "trials": ["unchanged", "review", "review", "gap"],
}


def fixture(name):
    return json.loads((CASES / (name + ".json")).read_text())


class EvidenceTests(unittest.TestCase):
    def test_all_six_commands(self):
        for name, expected in EXPECTED.items():
            with self.subTest(name=name), redirect_stdout(io.StringIO()) as stream:
                argv = ["review", name, str(CASES / (name + ".json"))]
                if name == "panels":
                    argv.append("--allow-images")
                self.assertEqual(main(argv), 0)
                out = json.loads(stream.getvalue())
                self.assertEqual([r["status"] for r in out["results"]], expected)
                self.assertEqual(out["total"], sum(out["counts"].values()))

    def test_identifier_conflict_and_title_only(self):
        data = fixture("references")
        row = data["rows"][0]
        row["record"]["doi"] = "10.9999/example.b"
        self.assertEqual(review("references", data)["results"][0]["differences"], ["doi"])
        for key in ("cited", "record"):
            del row[key]["doi"]
        self.assertEqual(review("references", data)["results"][0]["status"], "gap")

    def test_distinct_events(self):
        data = fixture("notices")
        event = data["events"][0]
        data["events"].extend([event, dict(event, event="N2", kind="correction", notice={})])
        hits = review("notices", data)["results"][0]["events"]
        self.assertEqual([e["kind"] for e in hits], ["expression of concern", "correction"])
        data["events"].append(dict(event, kind="retraction"))
        with self.assertRaises(AuditError):
            review("notices", data)

    def test_failed_page_and_cursor_cycle(self):
        data = fixture("coverage")
        pages = data["rows"][0]["pages"]
        pages[1]["ok"] = False
        self.assertIn("failed page", review("coverage", data)["results"][0]["issues"])
        pages[1].update(ok=True, next="start")
        self.assertEqual(review("coverage", data)["results"][0]["status"], "gap")

    def test_exact_count_against_enumeration(self):
        for n in range(2, 25):
            for mean in ("0.0", "0.1", "0.25", "0.5", "0.67", "0.9", "1.0"):
                for sd in ("0.0", "0.2", "0.30", "0.4", "0.5", "0.70"):
                    lo, hi = bounds(mean)
                    low, high = bounds(sd)
                    possible = [k for k in range(n+1) if lo <= Fraction(k, n) <= hi
                                and low**2 <= Fraction(k*(n-k), n*(n-1)) <= high**2]
                    result = binary(dict(n=n, mean=mean, sd=sd, model="unweighted-binary-sample"))
                    self.assertEqual(result["status"] == "compatible", bool(possible))
                    if possible:
                        self.assertIn(result["example_count"], possible)

    def test_tie_kept_and_bad_precision(self):
        row = dict(n=4, mean="0.2", sd="0.50", model="unweighted-binary-sample")
        self.assertEqual(binary(row)["example_count"], 1)
        with self.assertRaises(AuditError):
            binary(dict(row, sd=0.5))

    def test_panels_disabled(self):
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["review", "panels", str(CASES/"panels.json")]), 2)
        self.assertIn("--allow-images", err.getvalue())

    def test_rotation_and_mirror(self):
        d = fixture("panels")
        d["rows"][1]["b"] = [r[::-1] for r in d["rows"][1]["a"]]
        result = review("panels", d, images=True)["results"]
        self.assertEqual(result[0]["transforms"], ["rotate 90"])
        self.assertIn("rotate 0 then mirror horizontally", result[1]["transforms"])
        d["rows"][0]["a"] = [[0], [2, 3]]
        with self.assertRaises(AuditError):
            review("panels", d, images=True)

    def test_trial_changes(self):
        data = fixture("trials")
        results = review("trials", data)["results"]
        self.assertEqual(set(results[1]["changes"]["score"]), {"role", "time_frame"})
        self.assertEqual(set(results[2]["changes"]["score"]), {"measure"})
        row = data["rows"][0]
        row["after"]["outcomes"][0]["key"] = "other"
        self.assertEqual(review("trials", data)["results"][0]["changes"],
                         {"score": "removed", "other": "added"})
        row["after"]["trial"] = "unrelated"
        self.assertEqual(review("trials", data)["results"][0]["status"], "gap")

    def test_duplicate_row_ids(self):
        data = fixture("references")
        data["rows"] *= 2
        with self.assertRaises(AuditError):
            review("references", data)

    def test_skill_examples_and_credits(self):
        guide = (ROOT / "docs/evidence-checks.md").read_text()
        credits = (ROOT / "docs/method-credits.md").read_text()
        skills = [(p.parent.name, p.read_text()) for p in (ROOT / "skills").glob("*/SKILL.md")]
        for name in EXPECTED:
            command = f"integrity-audit review {name} examples/evidence/{name}.json"
            if name == "panels":
                command += " --allow-images"
            self.assertIn(command, guide)
            owners = [key for key, body in skills if command in body]
            self.assertEqual(len(owners), 1)
            self.assertIn(owners[0], credits)

    def test_trial_missing_key_and_wrong_order(self):
        data = fixture("trials")
        row = data["rows"][0]
        row["after"]["date"] = row["before"]["date"]
        self.assertEqual(review("trials", data)["results"][0]["status"], "gap")
        row["after"]["date"] = "2024-04-01"
        row["after"]["outcomes"] *= 2
        self.assertEqual(review("trials", data)["results"][0]["status"], "gap")
