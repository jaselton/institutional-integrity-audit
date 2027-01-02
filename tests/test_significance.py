import unittest
from integrity_audit.intake import Audit


def report(*texts):
    audit = Audit()
    for i, text in enumerate(texts):
        audit.scan_text(text, f"Page {i+1}")
    return audit.finish()["checks"][-1]["details"]


class StatisticalReportingTests(unittest.TestCase):
    def test_distributions(self):
        for stat, p in [('t(10) = 2.228', .050012), ('z = −1.96', .04999579),
                        ('r(10) = .50', .09785461), ('F(1,87) = 7.47', .0075983756),
                        ('χ²(2) = 5.991', .050012), ('chi-square(1) = 3.841', .050014)]:
            with self.subTest(stat=stat):
                d = report(stat + ', p = ' + str(p))
                self.assertAlmostEqual(p, d['items'][0]['calculated'], places=5)
                self.assertEqual(d['mismatches'], 0)

    def test_symmetry_and_rounding(self):
        self.assertEqual(report('t(9) = 2.26, p = .05')['mismatches'], 0)
        self.assertEqual(report('Z=-3.20, p = .40')['flips'], 1)
        self.assertEqual(report('F(1, 12) = 0.31, p < .05')['flips'], 1)
        self.assertEqual(report('F(1, 12) = 0.31, p > .05')['flips'], 0)
        self.assertEqual(report('t(99) = 0.21, p = .17')['mismatches'], 1)

    def test_border(self):
        d = report('p=.04, p=.049, p=.05, p < .05, p=0.049e-2, p=.048 × 10⁻²')
        self.assertEqual((d['borderline'],d['exact']), (2,4))

    def test_guardrails(self):
        for text in ('t(0)=1.2, p=.03','F(1.3,7.4)=3.9,p=.02','r(3)=2,p=.01',
                     'one-sided t(8)=.3,p=.01','t(12) = 2.6, adjusted p=.83',
                     't(100)=.1, p=.01, Bonferroni corrected'):
            self.assertEqual(report(text)['recalculated'], 0)
        d=report('F(2,32)=3.37, p=.073', 'A Greenhouse–Geisser correction was used.')
        self.assertEqual((d['flips'],d['held']), (0,1))

    def test_cues_and_limit(self):
        d=report('We stopped early. We excluded outliers. Post hoc analyses were marginally significant. '
                 'The primary outcome was changed.')
        self.assertEqual(d['prompts'],5)
        self.assertTrue(report('p=.041 '*510)['limited'])

    def test_missing_text_is_a_gap(self):
        audit = Audit()
        audit.report["kind"] = "DOI"
        entry = audit.finish()["checks"][-1]
        self.assertEqual(entry["state"], "gap")
        self.assertIn("Full text unavailable", entry["details"]["scope"])
