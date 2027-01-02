"""Look up Crossref update notices, including Retraction Watch records."""

from __future__ import annotations

from typing import Any, Callable

from integrity_audit.errors import AuditError
from integrity_audit.http import add_query, contact_email, progress, request_json
from integrity_audit.ids import normalize_doi

CROSSREF = "https://api.crossref.org/works"
Fetcher = Callable[..., Any]

UPDATE_KINDS = {
    "retraction": "retraction",
    "partial_retraction": "retraction",
    "withdrawal": "retraction",
    "removal": "retraction",
    "correction": "correction",
    "corrigendum": "correction",
    "erratum": "correction",
    "addendum": "correction",
    "expression_of_concern": "expression_of_concern",
    "new_edition": "other",
    "new_version": "other",
}


def lookup_updates(
    dois: list[str],
    *,
    mailto: str | None = None,
    quiet: bool = False,
    fetch: Fetcher = request_json,
    batch_size: int = 20,
) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    clean = [doi for doi in (normalize_doi(d) for d in dois) if doi]
    email = contact_email(mailto)
    agency_cache: dict[str, tuple[str | None, str]] = {}
    for start in range(0, len(clean), batch_size):
        chunk = clean[start : start + batch_size]
        progress(
            f"Crossref DOI batch {start // batch_size + 1} ({len(chunk)} DOIs)...",
            quiet=quiet,
        )
        params: dict[str, Any] = {
            "filter": ",".join(f"doi:{doi}" for doi in chunk),
            "rows": max(len(chunk), 1),
            "select": "DOI,title,updated-by,update-to,type,author,published,container-title,funder",
        }
        if email:
            params["mailto"] = email
        url = add_query(CROSSREF, params)
        try:
            data = _fetch_with_retry(fetch, url, mailto=mailto)
        except AuditError as exc:
            progress(
                f"Crossref batch failed after retry ({len(chunk)} DOIs): {exc.message}",
                quiet=quiet,
            )
            for doi in chunk:
                found[doi] = {
                    "doi": doi,
                    "found": False,
                    "lookup_status": "failed",
                    "error": exc.message,
                    "title": None,
                    "updates": [],
                    "registration_agency": None,
                }
            continue
        items = ((data or {}).get("message") or {}).get("items") or []
        for item in items:
            doi = normalize_doi(item.get("DOI"))
            if not doi:
                continue
            found[doi] = _simplify_crossref(item)
        for doi in chunk:
            if doi in found:
                continue
            agency, agency_status = _lookup_agency(
                doi,
                fetch=fetch,
                mailto=mailto,
                cache=agency_cache,
            )
            found[doi] = {
                "doi": doi,
                "found": False,
                "lookup_status": "not_in_crossref",
                "title": None,
                "updates": [],
                "registration_agency": agency,
                "agency_lookup_status": agency_status,
            }
    return found


def _fetch_with_retry(fetch: Fetcher, url: str, *, mailto: str | None) -> Any:
    try:
        return fetch(url, mailto=mailto)
    except AuditError as exc:
        if _is_not_found(exc):
            raise
        return fetch(url, mailto=mailto)


def _lookup_agency(
    doi: str,
    *,
    fetch: Fetcher,
    mailto: str | None,
    cache: dict[str, tuple[str | None, str]],
) -> tuple[str | None, str]:
    prefix = doi.split("/", 1)[0]
    if prefix in cache:
        return cache[prefix]
    url = f"{CROSSREF}/{doi}/agency"
    try:
        data = fetch(url, mailto=mailto)
    except AuditError as exc:
        if _is_not_found(exc):
            result = (None, "not_found")
            cache[prefix] = result
            return result
        try:
            data = fetch(url, mailto=mailto)
        except AuditError as retry_exc:
            if _is_not_found(retry_exc):
                result = (None, "not_found")
                cache[prefix] = result
                return result
            return None, "failed"
    message = (data or {}).get("message") or {}
    agency = message.get("agency") or {}
    agency_id = agency.get("id") if isinstance(agency, dict) else None
    if agency_id:
        result = (str(agency_id).lower(), "found")
    else:
        result = (None, "not_found")
    cache[prefix] = result
    return result


def _is_not_found(exc: AuditError) -> bool:
    return exc.message.startswith("HTTP 404 ")


def _simplify_crossref(item: dict[str, Any]) -> dict[str, Any]:
    title = item.get("title") or []
    if isinstance(title, list):
        title_text = title[0] if title else None
    else:
        title_text = str(title)
    updates = []
    for raw in item.get("updated-by") or []:
        update_type = str(raw.get("type") or "").strip().lower().replace(" ", "_")
        updates.append(
            {
                "type": update_type or "unknown",
                "kind": UPDATE_KINDS.get(update_type, "other"),
                "notice_doi": normalize_doi(raw.get("DOI")),
                "source": raw.get("source"),
                "label": raw.get("label"),
                "updated": _date_parts(raw.get("updated")),
                "record_id": raw.get("record-id"),
            }
        )
    return {
        "doi": normalize_doi(item.get("DOI")),
        "found": True,
        "lookup_status": "found",
        "title": title_text,
        "updates": updates,
        "registration_agency": "crossref",
    }


def _date_parts(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    parts = value.get("date-parts") or []
    if not parts or not parts[0]:
        return None
    bits = [str(p) for p in parts[0]]
    return "-".join(bits)
