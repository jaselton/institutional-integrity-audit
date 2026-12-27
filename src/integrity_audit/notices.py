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
) -> dict[str, Any]:
    clean = []
    seen = set()
    for raw in dois:
        doi = normalize_doi(raw)
        if doi and doi not in seen:
            seen.add(doi)
            clean.append(doi)

    openalex = lookup_works_by_doi(clean, mailto=mailto, quiet=quiet, fetch=fetch)
    crossref = lookup_updates(clean, mailto=mailto, quiet=quiet, fetch=fetch)

    papers = []
    retracted = 0
    corrected = 0
    missing = 0
    for doi in clean:
        oa = openalex.get(doi) or {}
        cr = crossref.get(doi) or {}
        updates = cr.get("updates") or []
        kinds = {u.get("kind") for u in updates}
        is_retracted = bool(oa.get("is_retracted")) or "retraction" in kinds
        has_correction = "correction" in kinds
        if is_retracted:
            retracted += 1
        if has_correction:
            corrected += 1
        if not oa and not cr.get("found"):
            missing += 1
        papers.append(
            {
                "doi": doi,
                "title": oa.get("title") or cr.get("title"),
                "openalex_id": oa.get("id"),
                "openalex_found": bool(oa),
                "openalex_is_retracted": bool(oa.get("is_retracted")) if oa else None,
                "crossref_found": bool(cr.get("found")),
                "is_retracted": is_retracted,
                "has_correction": has_correction,
                "updates": updates,
                "note": (
                    "Read the notice text itself. Record who the notice holds responsible, "
                    "whether a notice was later rescinded, and any public author response. "
                    "Keep honest-error and failed-replication retractions separate from image or data problems. "
                    "A missing flag is not proof that no notice exists."
                ),
            }
        )

    return {
        "source": "OpenAlex is_retracted and Crossref updated-by (publisher and Retraction Watch)",
        "checked": len(clean),
        "retracted_or_withdrawn": retracted,
        "with_correction": corrected,
        "not_found": missing,
        "papers": papers,
        "note": (
            "PubPeer comments and ORI findings are not in this mechanical check. "
            "Look those up separately and read the source text."
        ),
    }
