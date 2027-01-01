import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.audit_kit import ROOT, check, score, start


class KitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_mirrors(self):
        self.assertGreaterEqual(check(ROOT), 12)

    def test_copy_missing_only(self):
        shutil.copytree(ROOT / "skills", self.root / "skills")
        check(self.root, True)
        target = self.root / ".agents/skills/audit-calibration/SKILL.md"
        target.write_text("local edit")
        with self.assertRaises(ValueError):
            check(self.root, True)
        self.assertEqual(target.read_text(), "local edit")

    def test_private_start(self):
        shutil.copytree(ROOT / "templates", self.root / "templates")
        case = start(self.root, "mock-01")
        self.assertFalse(json.loads((case / "scope.json").read_text())["confirmed"])
        notes = case / "notes.md"
        notes.write_text("saved")
        with self.assertRaises(FileExistsError):
            start(self.root, "mock-01")
        self.assertEqual(notes.read_text(), "saved")
        for name in ("../escape", "/tmp", "", "a/b"):
            with self.assertRaises(ValueError):
                start(self.root, name)

    def test_denominators(self):
        self.assertEqual(score(ROOT / "examples/calibration.csv"), {
            "duplicate-column": [1, 2, 0, 1, 1],
            "percentage": [0, 0, 1, 1, 0],
        })

    def test_invalid_observations(self):
        data = self.root / "demo.csv"
        for rows in ("", "x,a,flag,bad", "x,a,flag,clear\nx,a,clear,flag"):
            data.write_text("check,id,expected,observed\n" + rows)
            with self.assertRaises(ValueError):
                score(data)
