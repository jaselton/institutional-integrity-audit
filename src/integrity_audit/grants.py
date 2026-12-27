"""Look up public NSF and NIH awards by investigator name."""

from __future__ import annotations

import re
from typing import Any, Callable

from integrity_audit.errors import AuditError
from integrity_audit.http import add_query, progress, request_json

NSF = "https://api.nsf.gov/services/v1/awards.json"
NIH = "https://api.reporter.nih.gov/v2/projects/search"
Fetcher = Callable[..., Any]

CENTER_HINTS = (
    "center",
    "centre",
    "training",
    "fellowship",
    "t32",
    "t35",
    "f31",
    "f32",
    "k12",
    "p30",
    "p50",
)


def lookup_grants(
    pi_name: str,
    *,
    organization: str | None = None,
    sources: tuple[str, ...] = ("nsf", "nih"),
    mailto: str | None = None,
    quiet: bool = False,
    max_records: int = 200,
    fetch: Fetcher = request_json,
) -> dict[str, Any]:
    if not pi_name.strip():
        raise AuditError("PI name is empty.", hint="Pass the investigator's published name.")
    awards: list[dict[str, Any]] = []
    if "nsf" in sources:
        awards.extend(
            _nsf_awards(
                pi_name,
                organization=organization,
                mailto=mailto,
                quiet=quiet,
                max_records=max_records,
                fetch=fetch,
            )
        )
    if "nih" in sources:
        awards.extend(
            _nih_awards(
                pi_name,
                organization=organization,
                mailto=mailto,
                quiet=quiet,
                max_records=max_records,
                fetch=fetch,
            )
        )
    return {
        "query": {"pi_name": pi_name.strip(), "organization": organization, "sources": list(sources)},
        "returned": len(awards),
        "awards": awards,
        "note": (
            "Award totals cover the whole grant, not one paper. "
            "Mark center and training grants as weak links. "
            "Partial PI-name matches are also weak links. "
            "Confirm the investigator before linking an award to a paper. "
            "USAspending and grants acknowledged on papers still need a separate lookup."
        ),
    }


def _nsf_awards(
    pi_name: str,
    *,
    organization: str | None,
    mailto: str | None,
    quiet: bool,
    max_records: int,
    fetch: Fetcher,
) -> list[dict[str, Any]]:
    awards: list[dict[str, Any]] = []
    offset = 1
    rpp = 25
    scanned = 0
    while len(awards) < max_records and scanned < 3000:
        progress(f"NSF awards offset {offset}...", quiet=quiet)
        params: dict[str, Any] = {
            "pdPIName": pi_name.strip(),
            "rpp": rpp,
            "offset": offset,
            "printFields": "id,title,pdPIName,piFirstName,piLastName,awardeeName,startDate,expDate,estimatedTotalAmt,fundsObligatedAmt,agency",
        }
        if organization:
            # NSF treats an unquoted multi-word awardeeName as a loose token search.
            params["awardeeName"] = _nsf_phrase(organization)
        data = fetch(add_query(NSF, params), mailto=mailto)
        payload = (data or {}).get("response") or {}
        batch = payload.get("award") or []
        if isinstance(batch, dict):
            batch = [batch]
        scanned += len(batch)
        for item in batch:
            award = _simplify_nsf(item, pi_name=pi_name, organization=organization)
            if award is None:
                continue
            awards.append(award)
            if len(awards) >= max_records:
                break
        total = int((payload.get("metadata") or {}).get("totalCount") or 0)
        offset += rpp
        if not batch or offset > total or offset > 3000:
            break
    return awards


def _nih_awards(
    pi_name: str,
    *,
    organization: str | None,
    mailto: str | None,
    quiet: bool,
    max_records: int,
    fetch: Fetcher,
) -> list[dict[str, Any]]:
    first, last = _split_name(pi_name)
    awards: list[dict[str, Any]] = []
    offset = 0
    limit = 50
    while len(awards) < max_records:
        progress(f"NIH RePORTER offset {offset}...", quiet=quiet)
        criteria: dict[str, Any] = {
            "pi_names": [{"first_name": first, "last_name": last, "any_name": ""}],
            "exclude_subprojects": True,
        }
        if organization:
            criteria["org_names"] = [organization]
        payload = {
            "criteria": criteria,
            "include_fields": [
                "ApplId",
                "ProjectNum",
                "CoreProjectNum",
                "ProjectTitle",
                "AwardAmount",
                "Organization",
                "PrincipalInvestigators",
                "FiscalYear",
                "ProjectStartDate",
                "ProjectEndDate",
                "AgencyIcAdmin",
                "ActivityCode",
                "ProjectDetailUrl",
            ],
            "offset": offset,
            "limit": limit,
        }
        data = fetch(NIH, method="POST", payload=payload, mailto=mailto)
        batch = (data or {}).get("results") or []
        for item in batch:
            award = _simplify_nih(item, pi_name=pi_name, organization=organization)
            if award is None:
                continue
            awards.append(award)
            if len(awards) >= max_records:
                break
        total = int(((data or {}).get("meta") or {}).get("total") or 0)
        offset += limit
        if not batch or offset >= total or offset > 14999:
            break
    return awards


def _simplify_nsf(
    item: dict[str, Any],
    *,
    pi_name: str,
    organization: str | None,
) -> dict[str, Any] | None:
    title = item.get("title")
    award_pi = item.get("pdPIName")
    award_org = item.get("awardeeName")
    match = classify_pi_match(pi_name, award_pi)
    if not _keep_pi_match(pi_name, match):
        return None
    if organization and not organization_matches(organization, award_org):
        return None
    return {
        "source": "NSF Awards API",
        "award_id": str(item.get("id") or ""),
        "title": title,
        "pi_name": award_pi,
        "organization": award_org,
        "start_date": item.get("startDate"),
        "end_date": item.get("expDate"),
        "amount": _to_number(item.get("fundsObligatedAmt") or item.get("estimatedTotalAmt")),
        "amount_note": "Whole-award amount, not a per-paper figure.",
        "pi_match": match,
        "weak_link": _weak_link(title, None) or match == "partial",
        "url": f"https://www.nsf.gov/awardsearch/showAward?AWD_ID={item.get('id')}" if item.get("id") else None,
    }


def _simplify_nih(
    item: dict[str, Any],
    *,
    pi_name: str,
    organization: str | None,
) -> dict[str, Any] | None:
    org = item.get("organization") or {}
    pis = item.get("principal_investigators") or []
    pi_names = [p.get("full_name") for p in pis if p.get("full_name")]
    award_pi = "; ".join(pi_names) if pi_names else None
    award_org = org.get("org_name")
    match = classify_pi_match(pi_name, award_pi)
    if not _keep_pi_match(pi_name, match):
        return None
    if organization and not organization_matches(organization, award_org):
        return None
    title = item.get("project_title")
    activity = item.get("activity_code")
    return {
        "source": "NIH RePORTER",
        "award_id": item.get("project_num") or item.get("core_project_num"),
        "core_project_num": item.get("core_project_num"),
        "title": title,
        "pi_name": award_pi,
        "organization": award_org,
        "start_date": item.get("project_start_date"),
        "end_date": item.get("project_end_date"),
        "fiscal_year": item.get("fiscal_year"),
        "amount": item.get("award_amount"),
        "amount_note": "Whole-award amount, not a per-paper figure.",
        "activity_code": activity,
        "pi_match": match,
        "weak_link": _weak_link(title, activity) or match == "partial",
        "url": item.get("project_detail_url"),
    }


def _keep_pi_match(query: str, match: str) -> bool:
    if match == "none":
        return False
    if len(_name_tokens(query)) > 1 and match != "full":
        return False
    return True


def classify_pi_match(query: str, award_pi: str | None) -> str:
    """Return full, partial, or none for a PI name against an award record."""
    query_tokens = _name_tokens(query)
    if not query_tokens or not award_pi:
        return "none"
    candidates = [part.strip() for part in re.split(r"[;|/]", award_pi) if part.strip()]
    best = "none"
    for candidate in candidates or [award_pi]:
        pi_tokens = _name_tokens(candidate)
        if not pi_tokens:
            continue
        if len(query_tokens) == 1:
            if query_tokens[0] in pi_tokens:
                best = "partial"
            continue
        if query_tokens[0] == pi_tokens[0] and query_tokens[-1] == pi_tokens[-1]:
            return "full"
        if query_tokens[-1] == pi_tokens[-1] or query_tokens[-1] in pi_tokens:
            best = "partial"
    return best


def organization_matches(requested: str, award_org: str | None) -> bool:
    if not award_org:
        return False
    left = _normalize_org(requested)
    right = _normalize_org(award_org)
    if not left or not right:
        return False
    return left == right or left in right or right in left


def _nsf_phrase(value: str) -> str:
    text = value.strip()
    if text.startswith('"') and text.endswith('"'):
        return text
    return f'"{text}"'


def _weak_link(title: str | None, activity: str | None) -> bool:
    blob = f"{title or ''} {activity or ''}".lower()
    return any(hint in blob for hint in CENTER_HINTS)


def _split_name(name: str) -> tuple[str, str]:
    parts = [p for p in name.replace(",", " ").split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", parts[0]
    return parts[0], parts[-1]


def _name_tokens(name: str) -> list[str]:
    cleaned = re.sub(r"[^a-z\s]", " ", name.lower())
    return [token for token in cleaned.split() if token]


def _normalize_org(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", value.lower())
    return " ".join(cleaned.split())


def _to_number(value: Any) -> float | int | None:
    if value is None or value == "":
        return None
    try:
        number = float(str(value).replace(",", ""))
    except ValueError:
        return None
    if number.is_integer():
        return int(number)
    return number
