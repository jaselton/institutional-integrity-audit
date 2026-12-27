"""Spreadsheet checks for duplicated, transformed, and impossible values."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from integrity_audit.errors import AuditError
from integrity_audit.io_util import read_csv_rows
from integrity_audit.xlsx import list_xlsx_sheets, read_xlsx

MIN_SERIES = 5
ABS_TOL = 1e-9
REL_TOL = 1e-9
PERCENT_NAMES = re.compile(r"(percent|pct|percentage|%)", re.I)
PVALUE_NAMES = re.compile(r"(^p$|p[_-]?val|pvalue|p_value)", re.I)
COUNT_NAMES = re.compile(r"(^n$|\bcounts?\b|\bsamples?\b|\bn_samples\b|\bfreq\b)", re.I)
PROPORTION_NAMES = re.compile(r"(proportion|fraction|rate)$", re.I)
AXIS_NAMES = re.compile(r"(^index$|^id$|^n$|^time$|^hour$|^hours$|^day$|^x$|^axis$|_index$)", re.I)
REVIEW_BEFORE_KEEPING = [
    "repeated axes",
    "index rows",
    "shared controls",
    "covariates reused across panels",
    "unit conversions",
    "values equal by definition",
]


def load_table(path: str | Path, sheet: str | None = None) -> tuple[list[str], list[list[str]]]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix in {".csv", ".tsv", ".tab", ".txt"}:
        return read_csv_rows(file_path)
    if suffix in {".xlsx", ".xlsm"}:
        return read_xlsx(file_path, sheet=sheet)
    raise AuditError(
        f"unsupported spreadsheet type: {file_path.suffix or '(none)'}",
        hint="Pass a .csv, .tsv, or .xlsx file.",
    )


def check_spreadsheet(path: str | Path, sheet: str | None = None) -> dict[str, Any]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"} and sheet is None:
        return _check_workbook(file_path)
    header, rows = load_table(path, sheet=sheet)
    result = _check_table(path, header, rows, sheet=sheet)
    result["review_before_keeping"] = list(REVIEW_BEFORE_KEEPING)
    return result


def _check_workbook(path: Path) -> dict[str, Any]:
    sheet_names = list_xlsx_sheets(path)
    per_sheet: dict[str, Any] = {}
    tables: dict[str, tuple[list[str], list[list[str]]]] = {}
    flags: list[dict[str, Any]] = []
    for name in sheet_names:
        header, rows = read_xlsx(path, sheet=name)
        tables[name] = (header, rows)
        sheet_result = _check_table(path, header, rows, sheet=name)
        per_sheet[name] = {
            "rows": sheet_result["rows"],
            "columns": sheet_result["columns"],
            "flag_count": sheet_result["flag_count"],
            "flags": sheet_result["flags"],
        }
        for flag in sheet_result["flags"]:
            tagged = dict(flag)
            tagged["sheet"] = name
            flags.append(tagged)
    flags.extend(_cross_sheet_blocks(tables))
    flags.sort(key=lambda item: (0 if item["severity"] == "alert" else 1, item["check"], item.get("sheet") or ""))
    first_header, _first_rows = tables[sheet_names[0]]
    return {
        "file": str(path),
        "sheet": None,
        "sheets_checked": sheet_names,
        "rows": sum(len(rows) for _, rows in tables.values()),
        "columns": first_header,
        "flag_count": len(flags),
        "flags": flags,
        "per_sheet": per_sheet,
        "review_before_keeping": list(REVIEW_BEFORE_KEEPING),
        "note": (
            "Flags are candidate numeric anomalies. Recompute each one from the original file "
            "before keeping it. Describe findings as numeric anomalies or candidate duplications. "
            "Every sheet was checked. Identical blocks across sheets are candidates until repeated "
            "axes, index rows, shared controls, covariates, unit conversions and values equal by "
            "definition are ruled out."
        ),
    }


def _check_table(
    path: str | Path,
    header: list[str],
    rows: list[list[str]],
    *,
    sheet: str | None,
) -> dict[str, Any]:
    flags: list[dict[str, Any]] = []
    flags.extend(_duplicate_rows(header, rows))
    flags.extend(_duplicate_columns(header, rows))
    numeric = _numeric_columns(header, rows)
    flags.extend(_offset_ratio_scale(numeric))
    flags.extend(_repeated_segments(numeric))
    flags.extend(_decimal_endings(header, rows, numeric))
    flags.extend(_impossible_values(header, rows, numeric))
    flags.sort(key=lambda item: (0 if item["severity"] == "alert" else 1, item["check"]))
    return {
        "file": str(path),
        "sheet": sheet,
        "rows": len(rows),
        "columns": header,
        "flag_count": len(flags),
        "flags": flags,
        "note": (
            "Flags are candidate numeric anomalies. Recompute each one from the original file "
            "before keeping it. Describe findings as numeric anomalies or candidate duplications."
        ),
    }


def _duplicate_rows(header: list[str], rows: list[list[str]]) -> list[dict[str, Any]]:
    seen: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(rows, start=2):
        key = tuple(cell.strip() for cell in row)
        if any(key):
            seen[key].append(index)
    flags = []
    for key, lines in seen.items():
        if len(lines) > 1:
            flags.append(
                _flag(
                    "duplicated_rows",
                    "alert",
                    f"Rows {', '.join(map(str, lines))} are identical.",
                    matching_points=len(lines),
                    details={"rows": lines, "values": list(key)},
                )
            )
    return flags


def _duplicate_columns(header: list[str], rows: list[list[str]]) -> list[dict[str, Any]]:
    flags = []
    for i in range(len(header)):
        for j in range(i + 1, len(header)):
            left = [row[i].strip() for row in rows]
            right = [row[j].strip() for row in rows]
            if left == right and any(left):
                flags.append(
                    _flag(
                        "duplicated_columns",
                        "alert",
                        f"Columns {header[i]!r} and {header[j]!r} are identical.",
                        matching_points=sum(1 for value in left if value),
                        details={"columns": [header[i], header[j]]},
                    )
                )
    return flags


def _cross_sheet_blocks(
    tables: dict[str, tuple[list[str], list[list[str]]]],
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for sheet_name, (header, rows) in tables.items():
        blocks.extend(_numeric_blocks(sheet_name, header, rows))
    flags = []
    for i, left in enumerate(blocks):
        for right in blocks[i + 1 :]:
            if left["sheet"] == right["sheet"]:
                continue
            match = _matching_block(left["values"], right["values"])
            if match is None:
                continue
            left_start, right_start, length = match
            left_rows = left["rows"][left_start : left_start + length]
            right_rows = right["rows"][right_start : right_start + length]
            flags.append(
                _flag(
                    "cross_sheet_identical_block",
                    "alert",
                    (
                        f"Sheet {left['sheet']!r} column {left['column']!r} rows "
                        f"{left_rows[0]}-{left_rows[-1]} match sheet {right['sheet']!r} "
                        f"column {right['column']!r} rows {right_rows[0]}-{right_rows[-1]} "
                        f"across {length} values. Nearby labels: "
                        f"{_format_labels(left['nearby_labels'])} vs "
                        f"{_format_labels(right['nearby_labels'])}."
                    ),
                    matching_points=length,
                    details={
                        "locations": [
                            {
                                "sheet": left["sheet"],
                                "column": left["column"],
                                "rows": left_rows,
                                "nearby_labels": left["nearby_labels"],
                            },
                            {
                                "sheet": right["sheet"],
                                "column": right["column"],
                                "rows": right_rows,
                                "nearby_labels": right["nearby_labels"],
                            },
                        ],
                        "values": left["values"][left_start : left_start + length],
                    },
                )
            )
    return flags


def _numeric_blocks(sheet_name: str, header: list[str], rows: list[list[str]]) -> list[dict[str, Any]]:
    blocks = []
    for index, name in enumerate(header):
        values: list[float] = []
        row_numbers: list[int] = []
        for row_number, row in enumerate(rows, start=2):
            parsed = _parse_number(row[index] if index < len(row) else "")
            if parsed is None:
                continue
            values.append(parsed)
            row_numbers.append(row_number)
        if len(values) < MIN_SERIES or _looks_like_axis(name, values):
            continue
        blocks.append(
            {
                "sheet": sheet_name,
                "column": name,
                "values": values,
                "rows": row_numbers,
                "nearby_labels": _nearby_labels(header, rows, index),
            }
        )
    return blocks


def _matching_block(left: list[float], right: list[float]) -> tuple[int, int, int] | None:
    best: tuple[int, int, int] | None = None
    for left_start in range(len(left)):
        for right_start in range(len(right)):
            length = 0
            while (
                left_start + length < len(left)
                and right_start + length < len(right)
                and _close(left[left_start + length], right[right_start + length])
            ):
                length += 1
            if length >= MIN_SERIES and (best is None or length > best[2]):
                best = (left_start, right_start, length)
    return best


def _nearby_labels(header: list[str], rows: list[list[str]], numeric_index: int) -> list[str]:
    labels: list[str] = []
    seen: set[str] = set()
    for index, name in enumerate(header):
        if index == numeric_index:
            continue
        for row in rows:
            raw = row[index].strip() if index < len(row) else ""
            if not raw or _parse_number(raw) is not None:
                continue
            key = f"{name}={raw}"
            if key not in seen:
                seen.add(key)
                labels.append(key)
    return labels[:12]


def _format_labels(labels: list[str]) -> str:
    return ", ".join(labels) if labels else "(none)"


def _looks_like_axis(name: str, values: list[float]) -> bool:
    if AXIS_NAMES.search(name or ""):
        return True
    if len(values) < MIN_SERIES:
        return False
    if any(abs(value - round(value)) > 1e-9 for value in values):
        return False
    ints = [int(round(value)) for value in values]
    return ints == list(range(ints[0], ints[0] + len(ints)))


def _numeric_columns(header: list[str], rows: list[list[str]]) -> dict[str, list[float | None]]:
    columns: dict[str, list[float | None]] = {}
    for index, name in enumerate(header):
        parsed = [_parse_number(row[index]) for row in rows]
        numeric_count = sum(value is not None for value in parsed)
        if numeric_count >= MIN_SERIES:
            columns[name] = parsed
    return columns


def _offset_ratio_scale(numeric: dict[str, list[float | None]]) -> list[dict[str, Any]]:
    flags = []
    names = list(numeric)
    for i, left_name in enumerate(names):
        for right_name in names[i + 1 :]:
            pairs = [
                (a, b)
                for a, b in zip(numeric[left_name], numeric[right_name])
                if a is not None and b is not None
            ]
            if len(pairs) < MIN_SERIES:
                continue
            left = [a for a, _ in pairs]
            right = [b for _, b in pairs]
            offset = _constant_offset(left, right)
            if offset is not None and abs(offset) > ABS_TOL:
                flags.append(
                    _flag(
                        "fixed_offset",
                        "alert",
                        (
                            f"Column {right_name!r} equals {left_name!r} plus {offset:.12g} "
                            f"across {len(pairs)} paired values."
                        ),
                        matching_points=len(pairs),
                        details={
                            "source_column": left_name,
                            "derived_column": right_name,
                            "offset": offset,
                            "recipe": f"{right_name} = {left_name} + {offset:.12g}",
                        },
                    )
                )
                continue
            ratio = _constant_ratio(left, right)
            if ratio is not None and abs(ratio - 1.0) > REL_TOL:
                flags.append(
                    _flag(
                        "fixed_ratio",
                        "alert",
                        (
                            f"Column {right_name!r} equals {left_name!r} times {ratio:.12g} "
                            f"across {len(pairs)} paired values."
                        ),
                        matching_points=len(pairs),
                        details={
                            "source_column": left_name,
                            "derived_column": right_name,
                            "ratio": ratio,
                            "recipe": f"{right_name} = {left_name} * {ratio:.12g}",
                        },
                    )
                )
                continue
            affine = _affine_fit(left, right)
            if affine is not None:
                scale, intercept = affine
                if abs(scale - 1.0) > REL_TOL or abs(intercept) > ABS_TOL:
                    flags.append(
                        _flag(
                            "offset_and_scale",
                            "alert",
                            (
                                f"Column {right_name!r} equals {left_name!r} times {scale:.12g} "
                                f"plus {intercept:.12g} across {len(pairs)} paired values."
                            ),
                            matching_points=len(pairs),
                            details={
                                "source_column": left_name,
                                "derived_column": right_name,
                                "scale": scale,
                                "offset": intercept,
                                "recipe": f"{right_name} = {left_name} * {scale:.12g} + {intercept:.12g}",
                            },
                        )
                    )
    return flags


def _repeated_segments(numeric: dict[str, list[float | None]]) -> list[dict[str, Any]]:
    flags = []
    for name, series in numeric.items():
        values = [value for value in series if value is not None]
        if len(values) < MIN_SERIES * 2:
            continue
        hit = _find_repeated_segment(values)
        if hit:
            start_a, start_b, length = hit
            flags.append(
                _flag(
                    "repeated_segment",
                    "alert",
                    (
                        f"Column {name!r} repeats a segment of {length} values: "
                        f"positions {start_b + 1}-{start_b + length} match "
                        f"positions {start_a + 1}-{start_a + length}."
                    ),
                    matching_points=length,
                    details={
                        "column": name,
                        "first_start": start_a + 1,
                        "second_start": start_b + 1,
                        "length": length,
                    },
                )
            )
    return flags


def _decimal_endings(
    header: list[str],
    rows: list[list[str]],
    numeric: dict[str, list[float | None]],
) -> list[dict[str, Any]]:
    flags = []
    endings_by_col: dict[str, list[str | None]] = {}
    for name in numeric:
        index = header.index(name)
        endings = [_decimal_ending(row[index]) for row in rows]
        endings_by_col[name] = endings
        counted = Counter(ending for ending in endings if ending and len(ending) >= 4)
        for ending, count in counted.items():
            if count >= MIN_SERIES and count >= 0.8 * sum(1 for item in endings if item):
                flags.append(
                    _flag(
                        "identical_decimal_endings",
                        "alert",
                        (
                            f"Column {name!r} repeats the decimal ending {ending!r} "
                            f"in {count} values."
                        ),
                        matching_points=count,
                        details={"column": name, "ending": ending, "count": count},
                    )
                )

    names = list(numeric)
    for i, left_name in enumerate(names):
        for right_name in names[i + 1 :]:
            shared = 0
            hundred_shift = 0
            compared = 0
            for left_raw, right_raw, left_num, right_num in zip(
                [row[header.index(left_name)] for row in rows],
                [row[header.index(right_name)] for row in rows],
                numeric[left_name],
                numeric[right_name],
            ):
                left_end = _decimal_ending(left_raw)
                right_end = _decimal_ending(right_raw)
                if not left_end or not right_end or len(left_end) < 4:
                    continue
                compared += 1
                if left_end == right_end:
                    shared += 1
                    if (
                        left_num is not None
                        and right_num is not None
                        and abs(abs(right_num - left_num) % 100) < 1e-9
                        and abs(right_num - left_num) >= 100 - 1e-9
                    ):
                        hundred_shift += 1
            if compared >= MIN_SERIES and shared == compared:
                flags.append(
                    _flag(
                        "identical_decimal_endings",
                        "alert",
                        (
                            f"Columns {left_name!r} and {right_name!r} share identical decimal "
                            f"endings across {shared} paired values"
                            + (
                                f", and {hundred_shift} pairs differ by exact hundreds."
                                if hundred_shift
                                else "."
                            )
                        ),
                        matching_points=shared,
                        details={
                            "columns": [left_name, right_name],
                            "shared_endings": shared,
                            "exact_hundred_shifts": hundred_shift,
                        },
                    )
                )
    return flags


def _impossible_values(
    header: list[str],
    rows: list[list[str]],
    numeric: dict[str, list[float | None]],
) -> list[dict[str, Any]]:
    flags = []
    for name, series in numeric.items():
        bad: list[dict[str, Any]] = []
        for row_number, value in enumerate(series, start=2):
            if value is None:
                continue
            if not math.isfinite(value):
                bad.append({"row": row_number, "value": value, "reason": "not a finite number"})
                continue
            if PVALUE_NAMES.search(name) and not (0.0 <= value <= 1.0):
                bad.append({"row": row_number, "value": value, "reason": "p-value outside 0 to 1"})
            elif PERCENT_NAMES.search(name) and not (0.0 <= value <= 100.0):
                bad.append({"row": row_number, "value": value, "reason": "percent outside 0 to 100"})
            elif PROPORTION_NAMES.search(name) and not (0.0 <= value <= 1.0):
                bad.append({"row": row_number, "value": value, "reason": "proportion outside 0 to 1"})
            elif COUNT_NAMES.search(name) and (value < 0 or abs(value - round(value)) > 1e-9):
                bad.append({"row": row_number, "value": value, "reason": "count is negative or not an integer"})
        raw_index = header.index(name)
        for row_number, row in enumerate(rows, start=2):
            raw = row[raw_index].strip()
            if raw and _parse_number(raw) is None and re.search(r"[0-9]", raw):
                bad.append({"row": row_number, "value": raw, "reason": "value is not numeric"})
        if bad:
            flags.append(
                _flag(
                    "impossible_values",
                    "alert",
                    f"Column {name!r} has {len(bad)} impossible or non-numeric value(s).",
                    matching_points=len(bad),
                    details={"column": name, "values": bad[:20]},
                )
            )
    return flags


def _constant_offset(left: list[float], right: list[float]) -> float | None:
    diffs = [b - a for a, b in zip(left, right)]
    first = diffs[0]
    if all(_close(diff, first) for diff in diffs):
        return first
    return None


def _constant_ratio(left: list[float], right: list[float]) -> float | None:
    if any(abs(a) < ABS_TOL for a in left):
        return None
    ratios = [b / a for a, b in zip(left, right)]
    first = ratios[0]
    if all(_close(ratio, first) for ratio in ratios):
        return first
    return None


def _affine_fit(left: list[float], right: list[float]) -> tuple[float, float] | None:
    n = len(left)
    mean_x = sum(left) / n
    mean_y = sum(right) / n
    var_x = sum((x - mean_x) ** 2 for x in left)
    if var_x < ABS_TOL:
        return None
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(left, right))
    scale = cov / var_x
    intercept = mean_y - scale * mean_x
    if all(_close(scale * x + intercept, y) for x, y in zip(left, right)):
        return scale, intercept
    return None


def _find_repeated_segment(values: list[float]) -> tuple[int, int, int] | None:
    n = len(values)
    best: tuple[int, int, int] | None = None
    for length in range(min(n // 2, 200), MIN_SERIES - 1, -1):
        seen: dict[tuple[float, ...], int] = {}
        for start in range(0, n - length + 1):
            key = tuple(values[start : start + length])
            if key in seen and start >= seen[key] + length:
                return seen[key], start, length
            seen.setdefault(key, start)
        if best:
            return best
    return None


def _parse_number(value: str) -> float | None:
    text = value.strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _decimal_ending(value: str) -> str | None:
    text = value.strip().replace(",", "")
    if "." not in text:
        return None
    frac = text.split(".", 1)[1]
    frac = re.sub(r"[^0-9].*$", "", frac)
    return frac or None


def _close(left: float, right: float) -> bool:
    return abs(left - right) <= max(ABS_TOL, REL_TOL * max(abs(left), abs(right), 1.0))


def _flag(
    check: str,
    severity: str,
    message: str,
    *,
    matching_points: int,
    details: dict[str, Any],
) -> dict[str, Any]:
    return {
        "check": check,
        "severity": severity,
        "message": message,
        "matching_points": matching_points,
        "details": details,
        "wording": "numeric anomaly" if "impossible" in check or "offset" in check or "ratio" in check or "scale" in check or "decimal" in check or "segment" in check else "candidate duplication",
    }
