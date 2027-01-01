"""Local, bounded evidence checks. See docs/evidence-checks.md for input contracts."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction

from .errors import AuditError
from .ids import DOI_RE


def require(condition, message):
    if not condition:
        raise AuditError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def norm(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def ids(row):
    """Only accept explicit fields. Do not mistake a second DOI in prose for a match."""
    result = {}
    for key in ("doi", "pmid"):
        value = row.get(key)
        if value is None or value == "":
            continue
        require(text(value), f"Expected a string for {key}")
        value = value.strip().lower()
        if key == "doi":
            value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value)
            require(DOI_RE.fullmatch(value), "Invalid DOI or unsupported characters")
        else:
            require(re.fullmatch("[1-9][0-9]*", value), "Invalid PMID")
        result[key] = value
    return result


def compare_reference(row):
    cited, record = row.get("cited"), row.get("record")
    if not isinstance(cited, dict) or not isinstance(record, dict):
        return {"status": "gap", "reason": "Missing citation or candidate record"}
    a, b = ids(cited), ids(record)
    compared = sorted(a.keys() & b.keys())
    differences = [k for k in compared if a[k] != b[k]]
    missing = []
    for k in ("title", "first_author", "year", "venue"):
        if not (text(cited.get(k)) and text(record.get(k))):
            missing.append(k)
        elif norm(cited[k]) != norm(record[k]):
            differences.append(k)
    status = "review" if differences else "gap" if missing or not compared else "aligned"
    return dict(status=status, compared_ids=compared, differences=differences, missing=missing,
                unpaired_ids=sorted(a.keys() ^ b.keys()))


def notice_index(events):
    require(isinstance(events, list), "Supply the events array from a dated source")
    index = defaultdict(set)
    seen = {}
    for event in events:
        require(isinstance(event, dict) and all(text(event.get(k)) for k in
                ("event", "kind", "source")), "Event needs event ID, kind and source")
        key = event["event"]
        if key in seen:
            require(seen[key] == event, "Conflicting event IDs. Reconcile the ledger first.")
            continue
        seen[key] = event
        for role in ("target", "notice"):
            data = event.get(role, {})
            require(isinstance(data, dict), "Invalid notice or target")
            fields = ids(data)
            require(fields or role == "notice", "Missing target ID")
            for identifier in fields.items():
                index[identifier].add((key, role, event["kind"], event["source"]))
    return index


def lookup(row, index):
    fields = ids(row)
    sets = [index.get(pair, set()) for pair in fields.items()]
    hits = set().union(*sets)
    if not fields:
        state = "gap"
    elif not hits:
        state = "no_local_match"
    elif any(s != hits for s in sets) or len({h[1] for h in hits}) > 1:
        state = "conflict"
    else:
        state = "notice_itself" if next(iter(hits))[1] == "notice" else "target_match"
    return dict(status=state, events=[dict(event=e, role=r, kind=k, source=s)
                                      for e, r, k, s in sorted(hits)])


def coverage(row):
    pages, total = row.get("pages"), row.get("expected")
    if not all(text(row.get(k)) for k in ("source", "query", "retrieved")):
        return {"status": "gap", "reason": "Missing search provenance"}
    if not pages or type(total) is not int or total < 0:
        return {"status": "gap", "reason": "Missing pages or expected count"}
    require(isinstance(pages, list), "Pages must be an array")
    seen, cursors, issues = set(), set(), []
    expected_cursor = "start"
    duplicates = 0
    for page in pages:
        require(isinstance(page, dict), "Expected a page object")
        cursor = page.get("cursor")
        if not text(cursor) or cursor != expected_cursor or cursor in cursors:
            issues.append("cursor chain")
        if text(cursor):
            cursors.add(cursor)
        expected_cursor = page.get("next")
        if "next" not in page or (expected_cursor is not None and not text(expected_cursor)):
            issues.append("unknown continuation")
        if page.get("ok") is not True:
            issues.append("failed page")
            continue
        items = page.get("ids")
        if not isinstance(items, list) or not all(map(text, items)):
            issues.append("missing IDs")
            continue
        for item in items:
            duplicates += int(item in seen)
            seen.add(item)
    if expected_cursor is not None:
        issues.append("unfinished pagination")
    if duplicates:
        issues.append("duplicate records")
    if len(seen) != total:
        issues.append("count mismatch")
    return dict(status="gap" if issues else "reconciled", unique=len(seen),
                duplicates=duplicates, issues=sorted(set(issues)))


def bounds(raw):
    require(text(raw) and re.fullmatch(r"[01](?:\.[0-9]{1,12})?", raw)
            and Fraction(raw) <= 1, "Use decimal strings from 0 to 1, up to 12 places")
    half = Fraction(1, 2 * 10 ** len(raw.partition(".")[2]))
    return max(0, Fraction(raw) - half), min(1, Fraction(raw) + half)


def binary(row):
    if row.get("model") != "unweighted-binary-sample":
        return {"status": "ineligible"}
    n = row.get("n")
    if type(n) is not int or n < 2 or not row.get("mean") or not row.get("sd"):
        return {"status": "gap", "reason": "Need integer n >= 2, mean and sample SD strings"}
    lo, hi = bounds(row["mean"])
    low_sd, high_sd = bounds(row["sd"])
    # Exact integer count interval. Fold the symmetric variance curve at n/2.
    first, last = -((-lo * n) // 1), (hi * n) // 1
    denom = n * (n - 1)
    for left, right, reverse in ((first, last, False), (n-last, n-first, True)):
        end = min(right, n // 2)
        while left < end:
            mid = (left + end) // 2
            if mid * (n-mid) < low_sd ** 2 * denom:
                left = mid + 1
            else:
                end = mid
        if left <= end and low_sd ** 2 * denom <= left * (n-left) <= high_sd ** 2 * denom:
            return {"status": "compatible", "example_count": n-left if reverse else left}
    return {"status": "review", "reason": "No common count under the stated rounding model"}


def panel(row):
    a, b = row.get("a"), row.get("b")
    for grid in (a, b):
        if not isinstance(grid, list) or not grid:
            return {"status": "gap"}
        require(all(isinstance(r, list) and r and len(r) == len(grid[0])
                    and all(type(p) is int and 0 <= p <= 255 for p in r)
                    for r in grid), "Use rectangular 8-bit grayscale grids")
        if len(set(pixel for r in grid for pixel in r)) == 1:
            return {"status": "gap", "reason": "Uniform panel"}
    matches = []
    for angle in (0, 90, 180, 270):
        if a == b:
            matches.append(f"rotate {angle}")
        if [r[::-1] for r in a] == b:
            matches.append(f"rotate {angle} then mirror horizontally")
        a = [list(r) for r in zip(*a[::-1])]
    require(type(row.get("shared_control", False)) is bool, "shared_control must be true or false")
    state = "no_exact_match"
    if matches:
        state = "control_review" if row.get("shared_control") is True else "candidate"
    return dict(status=state, transforms=matches)


def trial(row):
    versions = [row.get(k) for k in ("before", "after")]
    if not all(isinstance(v, dict) and text(v.get("trial")) and text(v.get("date"))
               and isinstance(v.get("outcomes"), list) for v in versions):
        return {"status": "gap", "reason": "Missing trial, dated version or outcomes"}
    old, new = versions
    try:
        ordered = date.fromisoformat(old["date"]) < date.fromisoformat(new["date"])
    except ValueError:
        ordered = False
    if not ordered or old["trial"] != new["trial"]:
        return {"status": "gap", "reason": "Check trial identity and dates"}
    tables = []
    for version in versions:
        table = {}
        for item in version["outcomes"]:
            if not (isinstance(item, dict) and all(text(item.get(k)) for k in
                    ("key", "measure", "time_frame")) and item.get("role") in
                    ("primary", "secondary", "other") and item["key"] not in table):
                return {"status": "gap", "reason": "Incomplete or ambiguous outcome key"}
            table[item["key"]] = item
        tables.append(table)
    a, b = tables
    if not a and not b:
        return {"status": "gap", "reason": "No outcomes"}
    changes = {}
    for key in sorted(a.keys() | b.keys()):
        if key not in a or key not in b:
            changes[key] = "added" if key in b else "removed"
        else:
            fields = {k: [a[key][k], b[key][k]] for k in ("role", "measure", "time_frame")
                      if norm(a[key][k]) != norm(b[key][k])}
            if fields:
                changes[key] = fields
    return dict(status="review" if changes else "unchanged", changes=changes)


CHECKS = {"references": compare_reference, "notices": None, "coverage": coverage,
          "binary": binary, "panels": panel, "trials": trial}


def review(check, data, *, images=False):
    require(check in CHECKS, "Unknown review check")
    require(check != "panels" or images, "Panel comparison requires --allow-images")
    require(isinstance(data, dict) and isinstance(data.get("rows"), list)
            and data["rows"], "Supply a nonempty rows array")
    index = notice_index(data.get("events")) if check == "notices" else None
    results, seen = [], set()
    for row in data["rows"]:
        require(isinstance(row, dict) and text(row.get("id")) and row["id"] not in seen,
                "Each input needs a unique string id")
        seen.add(row["id"])
        result = lookup(row, index) if index is not None else CHECKS[check](row)
        results.append({"id": row["id"], **result})
    return {"check": check, "total": len(results),
            "counts": dict(Counter(r["status"] for r in results)), "results": results}
