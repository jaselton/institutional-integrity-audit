import unittest

from integrity_audit.grants import classify_pi_match, lookup_grants, organization_matches


class MixedGrantFetch:
    def __call__(self, url, method="GET", payload=None, mailto=None, **kwargs):
        if "api.nsf.gov" in url:
            return {
                "response": {
                    "award": [
                        {
                            "id": "1",
                            "title": "Coastal award",
                            "pdPIName": "Zachary P Smith",
                            "awardeeName": "Massachusetts Institute of Technology",
                            "fundsObligatedAmt": "100",
                        },
                        {
                            "id": "2",
                            "title": "Other campus award",
                            "pdPIName": "Emma A Elliott Smith",
                            "awardeeName": "University of New Mexico",
                            "fundsObligatedAmt": "100",
                        },
                        {
                            "id": "3",
                            "title": "Same campus, different first name",
                            "pdPIName": "Amy B Smith",
                            "awardeeName": "Massachusetts Institute of Technology",
                            "fundsObligatedAmt": "100",
                        },
                    ],
                    "metadata": {"totalCount": 3},
                }
            }
        if "reporter.nih.gov" in url:
            return {"meta": {"total": 0}, "results": []}
        raise AssertionError(url)


class GrantFilterTests(unittest.TestCase):
    def test_org_filter_drops_other_institutions(self):
        result = lookup_grants(
            "Smith",
            organization="Massachusetts Institute of Technology",
            sources=("nsf",),
            fetch=MixedGrantFetch(),
            quiet=True,
        )
        orgs = {award["organization"] for award in result["awards"]}
        self.assertEqual(orgs, {"Massachusetts Institute of Technology"})
        self.assertTrue(all(award["weak_link"] for award in result["awards"]))
        self.assertTrue(all(award["pi_match"] == "partial" for award in result["awards"]))

    def test_full_name_is_stricter(self):
        result = lookup_grants(
            "Zachary Smith",
            organization="Massachusetts Institute of Technology",
            sources=("nsf",),
            fetch=MixedGrantFetch(),
            quiet=True,
        )
        self.assertEqual(len(result["awards"]), 1)
        self.assertEqual(result["awards"][0]["pi_name"], "Zachary P Smith")
        self.assertEqual(result["awards"][0]["pi_match"], "full")
        self.assertFalse(result["awards"][0]["weak_link"])

    def test_name_and_org_helpers(self):
        self.assertEqual(classify_pi_match("Smith", "Emma A Elliott Smith"), "partial")
        self.assertEqual(classify_pi_match("Zachary Smith", "Zachary P Smith"), "full")
        self.assertEqual(classify_pi_match("Zachary Smith", "Amy B Smith"), "partial")
        self.assertTrue(
            organization_matches(
                "Massachusetts Institute of Technology",
                "Massachusetts Institute of Technology",
            )
        )
        self.assertFalse(
            organization_matches(
                "Massachusetts Institute of Technology",
                "University of New Mexico",
            )
        )


if __name__ == "__main__":
    unittest.main()
