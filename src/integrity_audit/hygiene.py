"""Data-hygiene checks for paper lists and other pulls."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from typing import Any

from integrity_audit.ids import normalize_doi

PAGE_CAPS = {100, 200, 500, 1000}


def check_works(
    works: list[dict[str, Any]],
    *,
    year_from: int | None = None,
    year_to: int | None = None,
    source: str = "works",
    pulled_at: str | None = None,
    newest_record: str | None = None,
    expected_cadence_days: int | None = None,
) -> dict[str, Any]:
    flags: list[dict[str, Any]] = []
    dois = [normalize_doi(str(item.get("doi") or "")) for item in works]
    missing_doi = sum(1 for doi in dois if not doi)
    counted = Counter(doi for doi in dois if doi)
    duplicate_dois = {doi: count for doi, count in counted.items() if count > 1}
    years = [item.get("publication_year") for item in works]
    missing_years = sum(1 for year in years if year in (None, "", 0))
    present_years = sorted({int(year) for year in years if isinstance(year, int) or (isinstance(year, str) and str(year).isdigit())})

    if len(works) in PAGE_CAPS:
        flags.append(
            _flag(
                source,
                "page_cap",
                f"row count is exactly {len(works)}",
                f"limit {len(works)}",
                "follow cursors until they are empty; this often means missed data",
                alert=True,
            )
        )
    if duplicate_dois:
        flags.append(
            _flag(
                source,
                "duplicates",
                f"{len(duplicate_dois)} DOI(s) repeat",
                "one record per DOI",
                "flag same-key repeats for review rather than dropping them silently",
                alert=True,
                extra={"dois": duplicate_dois},
            )
        )
    if missing_doi:
        flags.append(
            _flag(
                source,
                "missing_doi",
                f"{missing_doi} work(s) have no DOI",
                "DOI required for the audit list",
                "keep them in a separate unmatched list",
                alert=True,
            )
        )
    if missing_years:
        flags.append(
            _flag(
                source,
                "missing_years",
                f"{missing_years} work(s) have no publication year",
                "year present",
                "look up the year from Crossref or OpenAlex before filtering",
                alert=True,
            )
        )
    if year_from and year_to:
        expected = list(range(year_from, year_to + 1))
        missing = [year for year in expected if year not in present_years]
        if missing:
            flags.append(
                _flag(
                    source,
                    "gaps",
                    f"no rows for year(s) {', '.join(map(str, missing))}",
                    "every expected year has rows or a confirmed zero",
                    "leave missing periods blank, not zero, unless zero is confirmed",
                    alert=True,
                    extra={"missing_years": missing},
                )
            )
        if present_years and present_years[0] > year_from:
            flags.append(
                _flag(
                    source,
                    "partial_history",
                    f"source starts in {present_years[0]}, after window start {year_from}",
                    "coverage from the window start",
                    "flag partial history",
                    alert=True,
                )
            )

    if newest_record and expected_cadence_days:
        newest = _parse_date(newest_record)
        pulled = _parse_date(pulled_at) if pulled_at else date.today()
        if newest and pulled:
            age = (pulled - newest).days
            threshold = 2 * expected_cadence_days
            if age > threshold:
                flags.append(
                    _flag(
                        source,
                        "staleness",
                        f"newest record is {age} days old",
                        f"{threshold} days (twice the normal cadence)",
                        "refresh the source before relying on the pull",
                        alert=True,
                    )
                )

    notes = [
        f"[{source}] rows: {len(works)}",
        f"[{source}] unique DOIs: {len(counted)}",
        f"[{source}] missing years: {missing_years}",
    ]
    alerts = [flag for flag in flags if flag["alert"]]
    numbered = []
    for index, flag in enumerate(alerts, start=1):
        numbered.append({**flag, "decision": index})

    return {
        "source": source,
        "rows": len(works),
        "flags": numbered + [flag for flag in flags if not flag["alert"]],
        "data_notes": notes,
        "format": '[source] check: result (threshold) -> action',
    }


def format_flags(result: dict[str, Any]) -> str:
    lines = []
    for flag in result.get("flags") or []:
        prefix = f"{flag['decision']}. " if flag.get("decision") else ""
        lines.append(
            f"{prefix}[{flag['source']}] {flag['check']}: {flag['result']} "
            f"({flag['threshold']}) -> {flag['action']}"
        )
    lines.append("")
    lines.append("Data notes:")
    lines.extend(result.get("data_notes") or [])
    return "\n".join(lines) + "\n"


def _flag(
    source: str,
    check: str,
    result: str,
    threshold: str,
    action: str,
    *,
    alert: bool,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "source": source,
        "check": check,
        "result": result,
        "threshold": threshold,
        "action": action,
        "alert": alert,
        "line": f"[{source}] {check}: {result} ({threshold}) -> {action}",
    }
    if extra:
        payload["extra"] = extra
    return payload


def _parse_date(value: str) -> date | None:
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.date()
        except ValueError:
            continue
    return None
