import unittest

from integrity_audit.crossref import lookup_updates
from integrity_audit.grants import lookup_grants
from integrity_audit.notices import check_notices
from integrity_audit.openalex import list_works, lookup_works_by_doi, resolve_author, resolve_institution


class FakeFetch:
    def __init__(self):
        self.calls = []

    def __call__(self, url, method="GET", payload=None, mailto=None, **kwargs):
        self.calls.append({"url": url, "method": method, "payload": payload})
        if "/institutions" in url:
            return {
                "meta": {"count": 1},
                "results": [
                    {
                        "id": "https://openalex.org/I999",
                        "display_name": "Harborview Polytechnic Institute",
                        "ror": None,
                        "country_code": "ZZ",
                        "type": "education",
                        "works_count": 7,
                        "homepage_url": None,
                    }
                ],
            }
        if "/authors" in url:
            return {
                "meta": {"count": 1},
                "results": [
                    {
                        "id": "https://openalex.org/A999",
                        "display_name": "Lumen Harbor",
                        "orcid": None,
                        "works_count": 3,
                        "cited_by_count": 15,
                        "last_known_institutions": [
                            {"id": "https://openalex.org/I999", "display_name": "Harborview Polytechnic Institute", "country_code": "ZZ"}
                        ],
                        "display_name_alternatives": ["L. Harbor"],
                    }
                ],
            }
        if "api.openalex.org/works" in url:
            return {
                "meta": {"count": 1},
                "results": [
                    {
                        "id": "https://openalex.org/W999",
                        "doi": "https://doi.org/10.5555/harborview.fictional.001",
                        "display_name": "Tidal biofilm growth under a fictional nutrient pulse",
                        "publication_year": 2019,
                        "type": "article",
                        "cited_by_count": 12,
                        "is_retracted": True,
                        "is_oa": True,
                        "authorships": [
                            {
                                "author_position": "last",
                                "author": {"id": "https://openalex.org/A999", "display_name": "Lumen Harbor"},
                            }
                        ],
                        "primary_location": {"source": {"display_name": "Journal of Imaginary Coastal Methods"}},
                        "open_access": {"is_oa": True, "oa_url": None},
                    }
                ],
            }
        if "api.crossref.org" in url:
            return {
                "message": {
                    "items": [
                        {
                            "DOI": "10.5555/harborview.fictional.001",
                            "title": ["Tidal biofilm growth under a fictional nutrient pulse"],
                            "updated-by": [
                                {
                                    "type": "retraction",
                                    "DOI": "10.5555/harborview.fictional.001.retraction",
                                    "source": "publisher",
                                    "label": "Retraction",
                                    "updated": {"date-parts": [[2024, 1, 2]]},
                                }
                            ],
                        }
                    ]
                }
            }
        if "api.nsf.gov" in url:
            return {
                "response": {
                    "award": [
                        {
                            "id": "9990001",
                            "title": "Fictional coastal award",
                            "pdPIName": "Lumen Harbor",
                            "awardeeName": "Harborview Polytechnic Institute",
                            "startDate": "01/01/2019",
                            "expDate": "12/31/2021",
                            "fundsObligatedAmt": "240000",
                        }
                    ],
                    "metadata": {"totalCount": 1},
                }
            }
        if "reporter.nih.gov" in url:
            return {
                "meta": {"total": 1},
                "results": [
                    {
                        "project_num": "5R00ZZ000001-02",
                        "core_project_num": "R00ZZ000001",
                        "project_title": "Fictional training center award",
                        "award_amount": 1000,
                        "fiscal_year": 2020,
                        "project_start_date": "2020-01-01",
                        "project_end_date": "2021-01-01",
                        "activity_code": "T32",
                        "project_detail_url": "https://reporter.nih.gov/project-details/0",
                        "organization": {"org_name": "Harborview Polytechnic Institute"},
                        "principal_investigators": [{"full_name": "Lumen Harbor"}],
                    }
                ],
            }
        raise AssertionError(f"unexpected url {url}")


class NetworkHelperTests(unittest.TestCase):
    def test_resolve_and_works(self):
        fetch = FakeFetch()
        inst = resolve_institution("Harborview Polytechnic Institute", fetch=fetch)
        self.assertEqual(inst["results"][0]["id"], "I999")
        author = resolve_author("Lumen Harbor", institution_id="I999", fetch=fetch)
        self.assertEqual(author["results"][0]["id"], "A999")
        works = list_works(author_id="A999", fetch=fetch, quiet=True)
        self.assertEqual(works["works"][0]["doi"], "10.5555/harborview.fictional.001")
        self.assertEqual(works["works"][0]["author_position"], "last")

    def test_notices_batch(self):
        fetch = FakeFetch()
        result = check_notices(["10.5555/harborview.fictional.001"], fetch=fetch, quiet=True)
        self.assertEqual(result["retracted_or_withdrawn"], 1)
        self.assertTrue(result["papers"][0]["is_retracted"])
        dois = lookup_works_by_doi(["10.5555/harborview.fictional.001"], fetch=fetch, quiet=True)
        self.assertTrue(dois["10.5555/harborview.fictional.001"]["is_retracted"])
        updates = lookup_updates(["10.5555/harborview.fictional.001"], fetch=fetch, quiet=True)
        self.assertEqual(updates["10.5555/harborview.fictional.001"]["updates"][0]["kind"], "retraction")

    def test_grants(self):
        fetch = FakeFetch()
        result = lookup_grants("Lumen Harbor", organization="Harborview Polytechnic Institute", fetch=fetch, quiet=True)
        sources = {award["source"] for award in result["awards"]}
        self.assertEqual(sources, {"NSF Awards API", "NIH RePORTER"})
        nih = next(award for award in result["awards"] if award["source"] == "NIH RePORTER")
        self.assertTrue(nih["weak_link"])


if __name__ == "__main__":
    unittest.main()
