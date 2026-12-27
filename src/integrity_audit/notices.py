"""Combine OpenAlex retraction flags with Crossref update notices."""

from __future__ import annotations

from typing import Any, Callable

from integrity_audit.crossref import lookup_updates
from integrity_audit.http import request_json
from integrity_audit.ids import normalize_doi
from integrity_audit.openalex import lookup_works_by_doi

Fetcher = Callable[..., Any]


def check_notices(
    dois: list[str],
    *,
    mailto: str | None = None,
    quiet: bool = False,
    fetch: Fetcher = request_json,
    no_doi: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    clean = []
    seen = set()
    for raw in dois:
        doi = normalize_doi(raw)
        if doi and doi not in seen:
            seen.add(doi)
            clean.append(doi)

    openalex_failures: dict[str, str] = {}
    openalex = lookup_works_by_doi(
        clean,
        mailto=mailto,
        quiet=quiet,
        fetch=fetch,
        failures=openalex_failures,
    )
    crossref = lookup_updates(clean, mailto=mailto, quiet=quiet, fetch=fetch)

    papers = []
    retracted = 0
    corrected = 0
    missing = 0
    lookup_failed = 0
    not_in_crossref = 0
    outside_crossref = 0
    agency_lookup_failed = 0
    unresolved: list[str] = []
    papers_without_doi = list(no_doi or [])
    for doi in clean:
        oa = openalex.get(doi) or {}
        cr = crossref.get(doi) or {}
        updates = cr.get("updates") or []
        kinds = {u.get("kind") for u in updates}
        crossref_status = cr.get("lookup_status") or ("found" if cr.get("found") else "not_in_crossref")
        openalex_status = "failed" if doi in openalex_failures else ("found" if oa else "not_found")
        is_retracted = bool(oa.get("is_retracted")) or "retraction" in kinds
        has_correction = "correction" in kinds
        if is_retracted:
            retracted += 1
        if has_correction:
            corrected += 1
        if crossref_status == "failed" or openalex_status == "failed":
            lookup_failed += 1
            unresolved.append(doi)
        elif not oa and not cr.get("found"):
            missing += 1
        if crossref_status == "not_in_crossref":
            not_in_crossref += 1
            agency = (cr.get("registration_agency") or "").lower()
            if agency and agency != "crossref":
                outside_crossref += 1
            if cr.get("agency_lookup_status") == "failed":
                agency_lookup_failed += 1
        papers.append(
            {
                "doi": doi,
                "title": oa.get("title") or cr.get("title"),
                "openalex_id": oa.get("id"),
                "openalex_found": bool(oa),
                "openalex_status": openalex_status,
                "openalex_is_retracted": bool(oa.get("is_retracted")) if oa else None,
                "crossref_found": bool(cr.get("found")),
                "crossref_status": crossref_status,
                "crossref_error": cr.get("error"),
                "registration_agency": cr.get("registration_agency"),
                "agency_lookup_status": cr.get("agency_lookup_status"),
                "is_retracted": is_retracted,
                "has_correction": has_correction,
                "updates": updates,
                "note": (
                    "Read the notice text itself. Record who the notice holds responsible, "
                    "whether a notice was later rescinded, and any public author response. "
                    "Keep honest-error and failed-replication retractions separate from image or data problems. "
                    "A missing flag is not proof that no notice exists. "
                    "A failed lookup is not a missing record. "
                    "If a publisher page blocks the notice text, try an archived copy, an institutional "
                    "repository or the published abstract, and record any notice still unreadable as unverified."
                ),
            }
        )

    return {
        "source": "OpenAlex is_retracted and Crossref updated-by (publisher and Retraction Watch)",
        "checked": len(clean),
        "retracted_or_withdrawn": retracted,
        "with_correction": corrected,
        "not_found": missing,
        "lookup_failed": lookup_failed,
        "unresolved_dois": unresolved,
        "not_in_crossref": not_in_crossref,
        "outside_crossref": outside_crossref,
        "agency_lookup_failed": agency_lookup_failed,
        "no_doi": len(papers_without_doi),
        "papers_without_doi": papers_without_doi,
        "papers": papers,
        "note": (
            "PubPeer comments and ORI findings are not in this mechanical check. "
            "Look those up separately and read the source text. "
            "Crossref lookups run in batches of 20 DOIs. "
            "A rate-limit or other error is a failed lookup to retry, not a missing record. "
            "Retry unresolved DOIs. Count papers with no DOI and DOIs registered outside Crossref separately."
        ),
    }
