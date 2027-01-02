"""Resolve institutions and authors, and list works, via the OpenAlex API."""

from __future__ import annotations

import os
import re
from typing import Any, Callable

from integrity_audit.errors import AuditError
from integrity_audit.http import add_query, contact_email, progress, request_json
from integrity_audit.ids import normalize_doi, short_openalex_id

OPENALEX = "https://api.openalex.org"
PER_PAGE = 100
WORK_SELECT = ",".join(
    [
        "id",
        "doi",
        "title",
        "display_name",
        "publication_year",
        "type",
        "cited_by_count",
        "is_retracted",
        "authorships",
        "primary_location",
        "open_access",
    ]
)

Fetcher = Callable[..., Any]


def _auth_params(mailto: str | None) -> dict[str, str]:
    params: dict[str, str] = {}
    email = contact_email(mailto)
    if email:
        params["mailto"] = email
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key
    return params


def _get(path: str, params: dict[str, Any], mailto: str | None, fetch: Fetcher) -> Any:
    query = dict(params)
    query.update(_auth_params(mailto))
    url = add_query(f"{OPENALEX}{path}", query)
    return fetch(url, mailto=mailto)


def resolve_institution(
    name: str,
    *,
    mailto: str | None = None,
    limit: int = 5,
    fetch: Fetcher = request_json,
) -> dict[str, Any]:
    if not name.strip():
        raise AuditError("institution name is empty.", hint="Pass the institution's public name.")
    data = _get(
        "/institutions",
        {"search": name.strip(), "per_page": max(1, min(limit, 25))},
        mailto,
        fetch,
    )
    results = []
    for item in data.get("results") or []:
        results.append(
            {
                "id": short_openalex_id(item.get("id")),
                "display_name": item.get("display_name"),
                "ror": item.get("ror"),
                "country_code": item.get("country_code"),
                "type": item.get("type"),
                "works_count": item.get("works_count"),
                "homepage_url": item.get("homepage_url"),
            }
        )
    return {
        "query": name.strip(),
        "source": "OpenAlex institutions search",
        "match_count": data.get("meta", {}).get("count", len(results)),
        "results": results,
        "note": "Confirm the institution before listing works. Names can match more than one record.",
    }


def resolve_author(
    name: str,
    *,
    institution_id: str | None = None,
    mailto: str | None = None,
    limit: int = 5,
    fetch: Fetcher = request_json,
) -> dict[str, Any]:
    if not name.strip():
        raise AuditError("author name is empty.", hint="Pass the person's published name.")
    params: dict[str, Any] = {"search": name.strip(), "per_page": max(1, min(limit, 25))}
    inst = short_openalex_id(institution_id) if institution_id else None
    if institution_id and not inst:
        raise AuditError(
            f"institution id is not an OpenAlex ID: {institution_id}",
            hint="Use an ID such as I123456789 from `integrity-audit resolve institution`.",
        )
    if inst:
        params["filter"] = f"last_known_institutions.id:{inst}"
    data = _get("/authors", params, mailto, fetch)
    results = []
    for item in data.get("results") or []:
        institutions = []
        for inst_row in item.get("last_known_institutions") or []:
            institutions.append(
                {
                    "id": short_openalex_id(inst_row.get("id")),
                    "display_name": inst_row.get("display_name"),
                    "country_code": inst_row.get("country_code"),
                }
            )
        results.append(
            {
                "id": short_openalex_id(item.get("id")),
                "display_name": item.get("display_name"),
                "orcid": item.get("orcid"),
                "works_count": item.get("works_count"),
                "cited_by_count": item.get("cited_by_count"),
                "last_known_institutions": institutions,
                "display_name_alternatives": item.get("display_name_alternatives") or [],
            }
        )
    return {
        "query": name.strip(),
        "institution_id": inst,
        "source": "OpenAlex authors search",
        "match_count": data.get("meta", {}).get("count", len(results)),
        "results": results,
        "note": (
            "Confirm the person with ORCID or affiliation before listing works. "
            "List anyone you cannot match confidently as unmatched."
        ),
    }


def list_works(
    *,
    author_id: str | None = None,
    institution_id: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    mailto: str | None = None,
    max_works: int | None = None,
    quiet: bool = False,
    fetch: Fetcher = request_json,
) -> dict[str, Any]:
    author = short_openalex_id(author_id) if author_id else None
    inst = short_openalex_id(institution_id) if institution_id else None
    if author_id and not author:
        raise AuditError(
            f"author id is not an OpenAlex ID: {author_id}",
            hint="Use an ID such as A123456789 from `integrity-audit resolve author`.",
        )
    if institution_id and not inst:
        raise AuditError(
            f"institution id is not an OpenAlex ID: {institution_id}",
            hint="Use an ID such as I123456789 from `integrity-audit resolve institution`.",
        )
    if not author and not inst:
        raise AuditError(
            "works needs --author or --institution.",
            hint="Resolve the person or institution first, then pass the OpenAlex ID.",
        )
    if author and inst:
        raise AuditError(
            "pass either --author or --institution, not both.",
            hint="List works for one OpenAlex ID at a time.",
        )

    filters = []
    if author:
        filters.append(f"authorships.author.id:{author}")
    if inst:
        filters.append(f"authorships.institutions.id:{inst}")
    if year_from and year_to:
        filters.append(f"publication_year:{year_from}-{year_to}")
    elif year_from:
        filters.append(f"publication_year:>{year_from - 1}")
    elif year_to:
        filters.append(f"publication_year:<{year_to + 1}")

    works: list[dict[str, Any]] = []
    page = 1
    total = None
    while True:
        progress(f"OpenAlex works page {page}...", quiet=quiet)
        data = _get(
            "/works",
            {
                "filter": ",".join(filters),
                "per_page": PER_PAGE,
                "page": page,
                "sort": "publication_date:desc",
                "select": WORK_SELECT,
                "include_pulled": "true",
            },
            mailto,
            fetch,
        )
        meta = data.get("meta") or {}
        total = meta.get("count", total)
        batch = data.get("results") or []
        for item in batch:
            works.append(_simplify_work(item, author_id=author))
            if max_works is not None and len(works) >= max_works:
                break
        if max_works is not None and len(works) >= max_works:
            break
        if len(batch) < PER_PAGE:
            break
        if page * PER_PAGE >= 10000:
            progress(
                "Stopped at OpenAlex's 10,000-work page limit. Narrow the years or set OPENALEX_API_KEY and rerun.",
                quiet=quiet,
            )
            break
        page += 1

    return {
        "source": "OpenAlex works",
        "author_id": author,
        "institution_id": inst,
        "year_from": year_from,
        "year_to": year_to,
        "openalex_count": total,
        "returned": len(works),
        "works": works,
        "note": (
            "This list includes pulled works so retractions are not dropped. "
            "Skip theory and proof papers before numeric checks. Key the audit list by DOI."
        ),
    }


def lookup_works_by_doi(
    dois: list[str],
    *,
    mailto: str | None = None,
    quiet: bool = False,
    fetch: Fetcher = request_json,
    batch_size: int = 50,
    failures: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    clean = [doi for doi in (normalize_doi(d) for d in dois) if doi]
    for start in range(0, len(clean), batch_size):
        chunk = clean[start : start + batch_size]
        progress(
            f"OpenAlex DOI batch {start // batch_size + 1} ({len(chunk)} DOIs)...",
            quiet=quiet,
        )
        try:
            data = _get(
                "/works",
                {
                    "filter": "doi:" + "|".join(chunk),
                    "per_page": min(100, max(len(chunk), 1)),
                    "include_pulled": "true",
                    "select": "id,doi,title,display_name,publication_year,is_retracted,open_access,type",
                },
                mailto,
                fetch,
            )
        except AuditError as exc:
            try:
                data = _get(
                    "/works",
                    {
                        "filter": "doi:" + "|".join(chunk),
                        "per_page": min(100, max(len(chunk), 1)),
                        "include_pulled": "true",
                        "select": "id,doi,title,display_name,publication_year,is_retracted,open_access,type",
                    },
                    mailto,
                    fetch,
                )
            except AuditError as retry_exc:
                progress(
                    f"OpenAlex batch failed after retry ({len(chunk)} DOIs): {retry_exc.message}",
                    quiet=quiet,
                )
                if failures is not None:
                    for doi in chunk:
                        failures[doi] = retry_exc.message
                continue
        for item in (data or {}).get("results") or []:
            doi = normalize_doi(item.get("doi"))
            if doi:
                found[doi] = {
                    "id": short_openalex_id(item.get("id")),
                    "doi": doi,
                    "title": item.get("display_name") or item.get("title"),
                    "publication_year": item.get("publication_year"),
                    "is_retracted": bool(item.get("is_retracted")),
                    "is_oa": bool((item.get("open_access") or {}).get("is_oa") or item.get("is_oa")),
                    "type": item.get("type"),
                }
    return found



def affiliation_flags(item):
    """Only attributed institutions on this work. Never infer from a name or profile."""
    countries = {}
    authorships = item.get("authorships") or []
    missing = not authorships or len(authorships) >= 100
    for author in authorships:
        institutions = author.get("institutions") or []
        if not institutions:
            missing = True
        for institution in institutions:
            code = str(institution.get("country_code") or "").strip().upper()
            if not re.fullmatch("[A-Z]{2}", code) or code in {"XX", "ZZ"}:
                missing = True
                continue
            countries.setdefault(code, set()).add(institution.get("display_name") or "Unnamed institution")
    return {"institutions_by_country": {k: sorted(v) for k, v in sorted(countries.items())},
            "affiliation_gap": missing}


def _simplify_work(item: dict[str, Any], author_id: str | None) -> dict[str, Any]:
    authorships = item.get("authorships") or []
    position = None
    position_index = None
    if author_id:
        for index, authorship in enumerate(authorships, start=1):
            author = authorship.get("author") or {}
            if short_openalex_id(author.get("id")) == author_id:
                position = authorship.get("author_position")
                position_index = index
                break
    location = item.get("primary_location") or {}
    source = location.get("source") or {}
    oa = item.get("open_access") or {}
    return {
        "id": short_openalex_id(item.get("id")),
        "doi": normalize_doi(item.get("doi")),
        "title": item.get("display_name") or item.get("title"),
        "publication_year": item.get("publication_year"),
        "type": item.get("type"),
        "cited_by_count": item.get("cited_by_count"),
        "is_retracted": bool(item.get("is_retracted")),
        "is_oa": bool(item.get("is_oa") or oa.get("is_oa")),
        "oa_url": oa.get("oa_url") or location.get("pdf_url") or location.get("landing_page_url"),
        "venue": source.get("display_name"),
        **affiliation_flags(item),
        "author_count": len(authorships),
        "author_position": position,
        "author_index": position_index,
    }
