"""Look up Crossref update notices, including Retraction Watch records."""

from __future__ import annotations

from typing import Any, Callable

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
    for start in range(0, len(clean), batch_size):
        chunk = clean[start : start + batch_size]
        progress(
            f"Crossref DOI batch {start // batch_size + 1} ({len(chunk)} DOIs)...",
            quiet=quiet,
        )
        params: dict[str, Any] = {
            "filter": ",".join(f"doi:{doi}" for doi in chunk),
            "rows": max(len(chunk), 1),
            "select": "DOI,title,updated-by,update-to,type",
        }
        if email:
            params["mailto"] = email
        url = add_query(CROSSREF, params)
        data = fetch(url, mailto=mailto)
        items = ((data or {}).get("message") or {}).get("items") or []
        for item in items:
            doi = normalize_doi(item.get("DOI"))
            if not doi:
                continue
            found[doi] = _simplify_crossref(item)
        for doi in chunk:
            found.setdefault(
                doi,
                {
                    "doi": doi,
                    "found": False,
                    "title": None,
                    "updates": [],
                },
            )
    return found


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
        "title": title_text,
        "updates": updates,
    }


def _date_parts(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    parts = value.get("date-parts") or []
    if not parts or not parts[0]:
        return None
    bits = [str(p) for p in parts[0]]
    return "-".join(bits)
