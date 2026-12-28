"""Spreadsheet checks for duplicated, transformed, and impossible values."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from integrity_audit.errors import AuditError
from integrity_audit.io_util import read_csv_rows
from integrity_audit.xlsx import (
    cell_ref,
    list_xlsx_sheet_entries,
    range_ref,
    read_xlsx,
    read_xlsx_grid,
    table_from_grid,
)

MIN_SERIES = 5
ABS_TOL = 1e-9
REL_TOL = 1e-9
PERCENT_NAMES = re.compile(r"(percent|pct|percentage|%)", re.I)
PVALUE_NAMES = re.compile(r"(^p$|p[_-]?val|pvalue|p_value)", re.I)
COUNT_NAMES = re.compile(r"(^n$|\bcounts?\b|\bsamples?\b|\bn_samples\b|\bfreq\b)", re.I)
PROPORTION_NAMES = re.compile(r"(proportion|fraction|rate)$", re.I)
AXIS_NAMES = re.compile(r"(^index$|^id$|^n$|^time$|^hour$|^hours$|^day$|^x$|^axis$|_index$)", re.I)
MEAN_NAMES = re.compile(r"(^mean$|^average$|^avg$|\bmean\b|\baverage\b|\bavg\b)", re.I)
SUMMARY_NAMES = re.compile(
    r"(^mean$|^average$|^avg$|^sd$|^std$|^stdev$|^sem$|^n$|\bmean\b|\baverage\b|\bstdev\b|\bstd\b)",
    re.I,
)
REPLICATE_NAMES = re.compile(
    r"(?:rep(?:licate)?s?|trial|obs(?:ervation)?|meas(?:urement)?|\br)[_-]?\d+",
    re.I,
)
RANDOM_FORMULA = re.compile(r"\b(RAND|RANDBETWEEN|RANDARRAY)\s*\(", re.I)
SUMMARY_FORMULA = re.compile(
    r"^\s*(ROUND|ROUNDDOWN|ROUNDUP|ABS)?\s*\(?\s*"
    r"(AVERAGE|AVERAGEA|AVERAGEIF|AVERAGEIFS|STDEV|STDEV\.S|STDEV\.P|STDEVA|STDEVPA|"
    r"STDEV\.P|SUM|SUMIF|SUMIFS|COUNT|COUNTA|COUNTIF|COUNTIFS|MIN|MAX|MEDIAN|"
    r"VAR|VAR\.S|VAR\.P|VARA|MODE|MODE\.SNGL|QUARTILE|PERCENTILE|PERCENTILE\.INC)\s*\(",
    re.I,
)
CELL_REF = re.compile(r"(?:'[^']+'!|[A-Za-z0-9_]+!)?\$?[A-Za-z]{1,3}\$?\d+", re.I)
FORMULA_REF = re.compile(
    r"(?:'[^']+'!|[A-Za-z0-9_]+!)?\$?(?P<col>[A-Za-z]{1,3})\$?(?P<row>\d+)",
    re.I,
)
REVIEW_BEFORE_KEEPING = [
    "repeated axes",
    "index rows",
    "shared controls",
    "covariates reused across panels",
    "unit conversions",
    "values equal by definition",
    "a column or row labeled or used as a mean",
    "low-precision integers that land on a midpoint by chance",
    "ordinary summary formulas such as a labeled mean or standard deviation",
]
MIN_MIDPOINT_GROUPS = 4
MIDPOINT_SHARE = 0.8
CROSS_SHEET_FLAG_LIMIT = 50
MIN_DISTINCT = 3
MAX_WINDOW_HITS = 40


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
    first_data_row = 2
    grid = None
    if Path(path).suffix.lower() in {".xlsx", ".xlsm"}:
        grid = read_xlsx_grid(path, sheet=sheet)
        try:
            header, rows, first_data_row = table_from_grid(grid, path)
        except AuditError:
            if grid.get("formulas"):
                header, rows, first_data_row = [], [], 2
            else:
                raise
    else:
        header, rows = load_table(path, sheet=sheet)
    result = _check_table(
        path,
        header,
        rows,
        sheet=sheet,
        first_data_row=first_data_row,
        grid=grid,
    )
    result["review_before_keeping"] = list(REVIEW_BEFORE_KEEPING)
    return result


def _check_workbook(path: Path) -> dict[str, Any]:
    entries = list_xlsx_sheet_entries(path)
    sheet_names: list[str] = []
    skipped: list[dict[str, str]] = []
    per_sheet: dict[str, Any] = {}
    grids: dict[str, dict[str, Any]] = {}
    flags: list[dict[str, Any]] = []
    first_header: list[str] = []
    total_rows = 0
    for entry in entries:
        name = entry["name"]
        if entry["kind"] != "worksheet":
            skipped.append({"sheet": name, "reason": f"{entry['kind']} is not a worksheet"})
            continue
        grid = read_xlsx_grid(path, sheet=name)
        if grid["empty"]:
            skipped.append({"sheet": name, "reason": "empty sheet"})
            continue
        sheet_names.append(name)
        grids[name] = grid
        try:
            header, rows, first_data_row = table_from_grid(grid, path)
        except AuditError:
            header, rows, first_data_row = [], [], 2
        if not first_header:
            first_header = header
        total_rows += len(rows)
        sheet_result = _check_table(
            path,
            header,
            rows,
            sheet=name,
            first_data_row=first_data_row,
            grid=grid,
        )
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
    cross_flags, omitted = _cross_sheet_blocks(grids)
    flags.extend(cross_flags)
    flags.sort(key=lambda item: (0 if item["severity"] == "alert" else 1, item["check"], item.get("sheet") or ""))
    return {
        "file": str(path),
        "sheet": None,
        "sheets_checked": sheet_names,
        "sheets_skipped": skipped,
        "rows": total_rows,
        "columns": first_header,
        "flag_count": len(flags),
        "flags": flags,
        "cross_sheet_flags_omitted": omitted,
        "per_sheet": per_sheet,
        "review_before_keeping": list(REVIEW_BEFORE_KEEPING),
        "note": (
            "Flags are candidate numeric anomalies. Recompute each one from the original file "
            "before keeping it. Describe findings as numeric anomalies or candidate duplications. "
            "Every worksheet was checked, including row 1, hidden sheets, hidden rows and "
            "hidden columns. Identical blocks across sheets are candidates until repeated axes, "
            "index rows, shared controls, covariates, unit conversions and values equal by "
            "definition are ruled out. Midpoint-replicate flags need the pattern across several "
            "groups. Leftover-formula flags skip ordinary summary formulas."
        ),
    }


def _check_table(
    path: str | Path,
    header: list[str],
    rows: list[list[str]],
    *,
    sheet: str | None,
    first_data_row: int = 2,
    grid: dict[str, Any] | None = None,
) -> dict[str, Any]:
    flags: list[dict[str, Any]] = []
    if header and rows:
        flags.extend(_duplicate_rows(header, rows, first_data_row=first_data_row))
        flags.extend(_duplicate_columns(header, rows))
        numeric = _numeric_columns(header, rows)
        flags.extend(_offset_ratio_scale(numeric))
        flags.extend(_repeated_segments(numeric))
        flags.extend(_decimal_endings(header, rows, numeric))
        flags.extend(_impossible_values(header, rows, numeric, first_data_row=first_data_row))
    midpoint_grid = grid if grid is not None else _grid_from_table(header, rows, first_data_row, sheet)
    flags.extend(_midpoint_replicates(midpoint_grid, sheet=sheet or str(midpoint_grid.get("name") or "")))
    if grid is not None:
        flags.extend(_leftover_formulas(grid, sheet=sheet or str(grid.get("name") or "")))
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
            "before keeping it. Describe findings as numeric anomalies or candidate duplications. "
            "A midpoint-replicate flag is kept only when the pattern repeats across several groups. "
            "Random-number formulas are alerts. Other derived formulas are listed for review unless "
            "they sit in a hidden location or make one replicate depend on another in the same block."
        ),
    }


def _duplicate_rows(
    header: list[str],
    rows: list[list[str]],
    *,
    first_data_row: int = 2,
) -> list[dict[str, Any]]:
    seen: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(rows, start=first_data_row):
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


def _cross_sheet_blocks(grids: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    runs: list[dict[str, Any]] = []
    for sheet_name, grid in grids.items():
        runs.extend(_sheet_runs(sheet_name, grid))
    index: dict[tuple[str, tuple[str, ...]], list[tuple[int, int]]] = defaultdict(list)
    for run_index, run in enumerate(runs):
        values = run["values"]
        for start in range(0, len(values) - MIN_SERIES + 1):
            window = values[start : start + MIN_SERIES]
            if not _informative(window):
                continue
            key = (run["orientation"], tuple(_index_token(value) for value in window))
            index[key].append((run_index, start))

    seen: set[tuple[Any, ...]] = set()
    covered: dict[tuple[int, int], list[tuple[int, int, int, int]]] = defaultdict(list)
    matches: list[dict[str, Any]] = []
    for hits in index.values():
        if len(hits) < 2 or len(hits) > MAX_WINDOW_HITS:
            continue
        for i, (left_run_index, left_start) in enumerate(hits):
            for right_run_index, right_start in hits[i + 1 :]:
                left = runs[left_run_index]
                right = runs[right_run_index]
                if left["sheet"] == right["sheet"]:
                    continue
                if _window_already_covered(covered, left_run_index, right_run_index, left_start, right_start):
                    continue
                back = _extend_match_backward(left["values"], left_start, right["values"], right_start)
                match_left = left_start - back
                match_right = right_start - back
                length = back + _extend_match(left["values"], left_start, right["values"], right_start)
                if length < MIN_SERIES:
                    continue
                left_values = left["values"][match_left : match_left + length]
                if not _informative(left_values):
                    continue
                record = _match_record(left, match_left, right, match_right, length)
                key = (
                    record["left"]["sheet"],
                    record["left"]["ref"],
                    record["right"]["sheet"],
                    record["right"]["ref"],
                )
                reverse = (key[2], key[3], key[0], key[1])
                if key in seen or reverse in seen:
                    continue
                seen.add(key)
                matches.append(record)
                covered[(left_run_index, right_run_index)].append(
                    (match_left, match_left + length - 1, match_right, match_right + length - 1)
                )

    merged = _drop_contained_matches(_merge_adjacent_matches(matches))
    merged.sort(key=lambda item: (-item["matching_points"], item["left"]["sheet"], item["left"]["ref"]))
    omitted = max(0, len(merged) - CROSS_SHEET_FLAG_LIMIT)
    reported = merged[:CROSS_SHEET_FLAG_LIMIT]
    for item in reported:
        item["left"]["nearby_labels"] = _nearby_labels(
            grids[item["left"]["sheet"]],
            item["left"]["row_start"],
            item["left"]["col_start"],
            item["left"]["row_end"],
            item["left"]["col_end"],
        )
        item["right"]["nearby_labels"] = _nearby_labels(
            grids[item["right"]["sheet"]],
            item["right"]["row_start"],
            item["right"]["col_start"],
            item["right"]["row_end"],
            item["right"]["col_end"],
        )
    flags = [
        _match_flag(item, omitted_note=(omitted if index == len(reported) - 1 else 0))
        for index, item in enumerate(reported)
    ]
    return flags, omitted


def _sheet_runs(sheet_name: str, grid: dict[str, Any]) -> list[dict[str, Any]]:
    cells: dict[tuple[int, int], str] = grid["cells"]
    max_row = int(grid["max_row"])
    max_col = int(grid["max_col"])
    runs: list[dict[str, Any]] = []
    for col in range(1, max_col + 1):
        runs.extend(_runs_along(sheet_name, cells, "column", col, 1, max_row, grid))
    for row in range(1, max_row + 1):
        runs.extend(_runs_along(sheet_name, cells, "row", row, 1, max_col, grid))
    return runs


def _runs_along(
    sheet_name: str,
    cells: dict[tuple[int, int], str],
    orientation: str,
    fixed: int,
    start: int,
    end: int,
    grid: dict[str, Any],
) -> list[dict[str, Any]]:
    runs = []
    current: list[tuple[int, int, float]] = []
    for position in range(start, end + 1):
        row, col = (position, fixed) if orientation == "column" else (fixed, position)
        parsed = _parse_finite(cells.get((row, col), ""))
        if parsed is None:
            if current:
                runs.append(_finish_run(sheet_name, orientation, current, grid))
                current = []
            continue
        current.append((row, col, parsed))
    if current:
        runs.append(_finish_run(sheet_name, orientation, current, grid))
    return [run for run in runs if run is not None]


def _finish_run(
    sheet_name: str,
    orientation: str,
    cells_in_run: list[tuple[int, int, float]],
    grid: dict[str, Any],
) -> dict[str, Any] | None:
    values = [item[2] for item in cells_in_run]
    if len(values) < MIN_SERIES or not _informative(values) or _looks_like_axis("", values):
        return None
    return {
        "sheet": sheet_name,
        "orientation": orientation,
        "cells": cells_in_run,
        "values": values,
        "grid": grid,
    }


def _window_already_covered(
    covered: dict[tuple[int, int], list[tuple[int, int, int, int]]],
    left_run_index: int,
    right_run_index: int,
    left_start: int,
    right_start: int,
) -> bool:
    for left_lo, left_hi, right_lo, right_hi in covered.get((left_run_index, right_run_index), []):
        if left_lo <= left_start <= left_hi and right_lo <= right_start <= right_hi:
            return True
    return False


def _extend_match_backward(left: list[float], left_start: int, right: list[float], right_start: int) -> int:
    back = 0
    while (
        left_start - back - 1 >= 0
        and right_start - back - 1 >= 0
        and _close(left[left_start - back - 1], right[right_start - back - 1])
    ):
        back += 1
    return back


def _extend_match(left: list[float], left_start: int, right: list[float], right_start: int) -> int:
    length = 0
    while (
        left_start + length < len(left)
        and right_start + length < len(right)
        and _close(left[left_start + length], right[right_start + length])
    ):
        length += 1
    return length


def _match_record(
    left: dict[str, Any],
    left_start: int,
    right: dict[str, Any],
    right_start: int,
    length: int,
) -> dict[str, Any]:
    left_cells = left["cells"][left_start : left_start + length]
    right_cells = right["cells"][right_start : right_start + length]
    return {
        "orientation": left["orientation"],
        "matching_points": length,
        "values": left["values"][left_start : left_start + length],
        "left": _location(left, left_cells),
        "right": _location(right, right_cells),
    }


def _location(run: dict[str, Any], cells_in_match: list[tuple[int, int, float]]) -> dict[str, Any]:
    rows = [item[0] for item in cells_in_match]
    cols = [item[1] for item in cells_in_match]
    row1, row2 = min(rows), max(rows)
    col1, col2 = min(cols), max(cols)
    return {
        "sheet": run["sheet"],
        "ref": range_ref(row1, col1, row2, col2),
        "row_start": row1,
        "row_end": row2,
        "col_start": col1,
        "col_end": col2,
        "nearby_labels": {},
    }


LABEL_CAP = 6


def _nearby_labels(grid: dict[str, Any], row1: int, col1: int, row2: int, col2: int) -> dict[str, Any]:
    cells: dict[tuple[int, int], str] = grid["cells"]
    row_labels: list[str] = []
    for row in range(row1, row2 + 1):
        label = _label_to_left(cells, row, col1)
        if label and label not in row_labels:
            row_labels.append(label)
        if len(row_labels) >= LABEL_CAP:
            break
    column_labels: list[str] = []
    for col in range(col1, col2 + 1):
        label = _label_above(cells, row1, col)
        if label and label not in column_labels:
            column_labels.append(label)
        if len(column_labels) >= LABEL_CAP:
            break
    section_heading = None
    for row in range(row1 - 1, 0, -1):
        texts = []
        has_number = False
        for col in range(1, int(grid["max_col"]) + 1):
            text = cells.get((row, col), "").strip()
            if not text:
                continue
            if _parse_finite(text) is not None:
                has_number = True
                break
            texts.append(text)
        if has_number or not texts:
            continue
        if texts[0] not in column_labels and texts[0] not in row_labels:
            section_heading = texts[0]
            break
    return {
        "row_label": row_labels[0] if row_labels else None,
        "row_labels": row_labels,
        "column_label": column_labels[0] if column_labels else None,
        "column_labels": column_labels,
        "section_heading": section_heading,
    }


def _label_to_left(cells: dict[tuple[int, int], str], row: int, col1: int) -> str | None:
    for col in range(col1 - 1, 0, -1):
        text = cells.get((row, col), "").strip()
        if text and _parse_number(text) is None:
            return text
    return None


def _label_above(cells: dict[tuple[int, int], str], row1: int, col: int) -> str | None:
    for row in range(row1 - 1, 0, -1):
        text = cells.get((row, col), "").strip()
        if text and _parse_number(text) is None:
            return text
    return None


def _merge_adjacent_matches(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for match in matches:
        left_sheet, right_sheet = match["left"]["sheet"], match["right"]["sheet"]
        if left_sheet > right_sheet:
            match = {**match, "left": match["right"], "right": match["left"]}
            left_sheet, right_sheet = right_sheet, left_sheet
        shift = (
            match["left"]["row_start"] - match["right"]["row_start"],
            match["left"]["col_start"] - match["right"]["col_start"],
        )
        groups[(left_sheet, right_sheet, shift)].append(match)

    merged: list[dict[str, Any]] = []
    for group in groups.values():
        group.sort(key=lambda item: (item["left"]["row_start"], item["left"]["col_start"]))
        parent = list(range(len(group)))

        def find(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        for i, left in enumerate(group):
            for j in range(i + 1, len(group)):
                right = group[j]
                if right["left"]["row_start"] > left["left"]["row_end"] + 1:
                    break
                if _adjacent_or_overlap(left["left"], right["left"]) and _adjacent_or_overlap(left["right"], right["right"]):
                    parent[find(j)] = find(i)
        clusters: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for index, match in enumerate(group):
            clusters[find(index)].append(match)
        for cluster in clusters.values():
            current = cluster[0]
            pending = cluster[1:]
            changed = True
            while pending and changed:
                changed = False
                rest = []
                for other in pending:
                    combined = _try_merge(current, other)
                    if combined is None:
                        rest.append(other)
                    else:
                        current = combined
                        changed = True
                pending = rest
            merged.append(current)
    return merged


def _drop_contained_matches(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(matches, key=lambda item: -item["matching_points"])
    kept: list[dict[str, Any]] = []
    for match in ordered:
        if any(_match_contains(larger, match) for larger in kept):
            continue
        kept.append(match)
    return kept


def _match_contains(larger: dict[str, Any], smaller: dict[str, Any]) -> bool:
    if larger is smaller:
        return False
    return _location_contains(larger["left"], smaller["left"]) and _location_contains(larger["right"], smaller["right"]) or (
        _location_contains(larger["left"], smaller["right"]) and _location_contains(larger["right"], smaller["left"])
    )


def _location_contains(outer: dict[str, Any], inner: dict[str, Any]) -> bool:
    return (
        outer["sheet"] == inner["sheet"]
        and outer["row_start"] <= inner["row_start"]
        and outer["row_end"] >= inner["row_end"]
        and outer["col_start"] <= inner["col_start"]
        and outer["col_end"] >= inner["col_end"]
        and (outer["ref"] != inner["ref"])
    )


def _try_merge(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any] | None:
    if left["left"]["sheet"] != right["left"]["sheet"] or left["right"]["sheet"] != right["right"]["sheet"]:
        if left["left"]["sheet"] == right["right"]["sheet"] and left["right"]["sheet"] == right["left"]["sheet"]:
            right = {
                **right,
                "left": right["right"],
                "right": right["left"],
            }
        else:
            return None
    if not _same_shift(left, right):
        return None
    if not _adjacent_or_overlap(left["left"], right["left"]) or not _adjacent_or_overlap(left["right"], right["right"]):
        return None
    merged_left = _union_location(left["left"], right["left"])
    merged_right = _union_location(left["right"], right["right"])
    points = (merged_left["row_end"] - merged_left["row_start"] + 1) * (
        merged_left["col_end"] - merged_left["col_start"] + 1
    )
    return {
        "orientation": "block",
        "matching_points": points,
        "values": left["values"],
        "left": merged_left,
        "right": merged_right,
    }


def _same_shift(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return (
        left["left"]["row_start"] - left["right"]["row_start"]
        == right["left"]["row_start"] - right["right"]["row_start"]
        and left["left"]["col_start"] - left["right"]["col_start"]
        == right["left"]["col_start"] - right["right"]["col_start"]
    )


def _adjacent_or_overlap(left: dict[str, Any], right: dict[str, Any]) -> bool:
    rows_touch = left["row_start"] <= right["row_end"] + 1 and right["row_start"] <= left["row_end"] + 1
    cols_touch = left["col_start"] <= right["col_end"] + 1 and right["col_start"] <= left["col_end"] + 1
    same_rows = left["row_start"] == right["row_start"] and left["row_end"] == right["row_end"]
    same_cols = left["col_start"] == right["col_start"] and left["col_end"] == right["col_end"]
    return (same_rows and cols_touch) or (same_cols and rows_touch)


def _union_location(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    row1 = min(left["row_start"], right["row_start"])
    row2 = max(left["row_end"], right["row_end"])
    col1 = min(left["col_start"], right["col_start"])
    col2 = max(left["col_end"], right["col_end"])
    labels = left["nearby_labels"]
    return {
        "sheet": left["sheet"],
        "ref": range_ref(row1, col1, row2, col2),
        "row_start": row1,
        "row_end": row2,
        "col_start": col1,
        "col_end": col2,
        "nearby_labels": labels,
    }


def _match_flag(match: dict[str, Any], *, omitted_note: int) -> dict[str, Any]:
    left = match["left"]
    right = match["right"]
    message = (
        f"Sheet {left['sheet']!r} {left['ref']} matches sheet {right['sheet']!r} {right['ref']} "
        f"across {match['matching_points']} values. "
        f"Labels: {_format_label_map(left['nearby_labels'])} vs {_format_label_map(right['nearby_labels'])}."
    )
    if omitted_note:
        message += f" {omitted_note} further cross-sheet match(es) were omitted."
    return _flag(
        "cross_sheet_identical_block",
        "alert",
        message,
        matching_points=match["matching_points"],
        details={
            "locations": [left, right],
            "values": match["values"][:20],
            "orientation": match["orientation"],
        },
    )


def _format_label_map(labels: dict[str, Any]) -> str:
    parts = []
    for key in ("row_labels", "column_labels", "section_heading"):
        value = labels.get(key)
        if isinstance(value, list) and value:
            parts.append(f"{key}={', '.join(value)}")
        elif value:
            parts.append(f"{key}={value}")
    return ", ".join(parts) if parts else "(none)"


def _informative(values: list[float]) -> bool:
    if len(values) < MIN_SERIES:
        return False
    if all(abs(value) <= ABS_TOL for value in values):
        return False
    distinct = {round(value, 9) for value in values}
    if len(distinct) < MIN_DISTINCT:
        return False
    if len(distinct) == 1:
        return False
    return True


def _index_token(value: float) -> str:
    return f"{value:.9g}"


def _looks_like_axis(name: str, values: list[float]) -> bool:
    if AXIS_NAMES.search(name or ""):
        return True
    if len(values) < MIN_SERIES:
        return False
    if any(not math.isfinite(value) or abs(value - round(value)) > 1e-9 for value in values):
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
    *,
    first_data_row: int = 2,
) -> list[dict[str, Any]]:
    flags = []
    for name, series in numeric.items():
        bad: list[dict[str, Any]] = []
        for row_number, value in enumerate(series, start=first_data_row):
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
        for row_number, row in enumerate(rows, start=first_data_row):
            raw = row[raw_index].strip()
            parsed = _parse_number(raw)
            if parsed is not None and not math.isfinite(parsed):
                bad.append({"row": row_number, "value": raw, "reason": "not a finite number"})
            elif raw and parsed is None and re.search(r"[0-9]", raw):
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


def _grid_from_table(
    header: list[str],
    rows: list[list[str]],
    first_data_row: int,
    sheet: str | None,
) -> dict[str, Any]:
    cells: dict[tuple[int, int], str] = {}
    header_row = max(1, first_data_row - 1)
    for col, name in enumerate(header, start=1):
        if name:
            cells[(header_row, col)] = name
    max_col = len(header)
    max_row = header_row
    for offset, row in enumerate(rows):
        row_number = first_data_row + offset
        max_row = max(max_row, row_number)
        for col, value in enumerate(row, start=1):
            if value:
                cells[(row_number, col)] = value
                max_col = max(max_col, col)
    return {
        "name": sheet or "",
        "kind": "worksheet",
        "hidden": "visible",
        "cells": cells,
        "formulas": {},
        "hidden_rows": [],
        "hidden_cols": [],
        "max_row": max_row,
        "max_col": max_col,
        "empty": not cells,
    }


def _midpoint_replicates(grid: dict[str, Any], *, sheet: str) -> list[dict[str, Any]]:
    groups = _grid_midpoint_groups(grid, sheet=sheet)
    flags = []
    seen: set[tuple[Any, ...]] = set()
    for group in groups:
        key = (group["kind"], tuple(group["locations"][:8]), group["matching_groups"])
        if key in seen:
            continue
        seen.add(key)
        flags.append(_midpoint_flag(group))
    return flags


def _grid_midpoint_groups(grid: dict[str, Any], *, sheet: str) -> list[dict[str, Any]]:
    cells: dict[tuple[int, int], str] = grid["cells"]  # type: ignore[assignment]
    max_row = int(grid["max_row"])
    max_col = int(grid["max_col"])
    if max_row < 1 or max_col < 1:
        return []
    axis_cols = {
        col for col in range(1, max_col + 1) if _column_looks_like_axis(cells, col, max_row)
    }
    mean_cols = {
        col
        for col in range(1, max_col + 1)
        if _row_or_col_is_mean(cells, row=None, col=col, max_row=max_row)
    }
    mean_rows = {
        row
        for row in range(1, max_row + 1)
        if _row_or_col_is_mean(cells, row=row, col=None, max_col=max_col)
    }
    axis_rows = {
        row for row in range(1, max_row + 1) if _row_looks_like_axis(cells, row, max_col)
    }
    precision = {
        col: _column_precision(cells, col, max_row) for col in range(1, max_col + 1)
    }
    found: list[dict[str, Any]] = []
    labeled = _labeled_replicate_groups(cells, max_row, max_col, axis_cols | mean_cols)
    found.extend(
        _score_column_groups(
            cells,
            labeled,
            sheet=sheet,
            max_row=max_row,
            skip_rows=mean_rows | axis_rows,
            precision=precision,
            kind="labeled_block",
        )
    )
    covered_cols = {col for group in labeled for col in group}
    found.extend(
        _collect_oriented_blocks(
            cells,
            sheet=sheet,
            orientation="horizontal",
            outer_range=range(1, max_row + 1),
            inner_range=range(1, max_col + 1),
            skip_outer=mean_rows | axis_rows,
            skip_inner=axis_cols | mean_cols | covered_cols,
            precision=precision,
        )
    )
    found.extend(
        _collect_vertical_blocks(
            cells,
            sheet=sheet,
            max_row=max_row,
            max_col=max_col,
            skip_cols=axis_cols | mean_cols,
            skip_rows=mean_rows | axis_rows,
            precision=precision,
        )
    )
    return found


def _collect_oriented_blocks(
    cells: dict[tuple[int, int], str],
    *,
    sheet: str,
    orientation: str,
    outer_range: range,
    inner_range: range,
    skip_outer: set[int],
    skip_inner: set[int],
    precision: dict[int, int],
) -> list[dict[str, Any]]:
    block_hits: dict[tuple[Any, ...], dict[str, Any]] = {}
    for outer in outer_range:
        if outer in skip_outer:
            continue
        runs = _numeric_runs_along(cells, orientation, outer, inner_range, skip_inner)
        for run in runs:
            run_values = [item[3] for item in run]
            if len(run) > 3 and (_constant_step(run_values) or _looks_like_axis("", run_values)):
                continue
            if _nearly_identical(run_values, [item[2] for item in run]):
                continue
            for group in _candidate_groups(run, orientation=orientation):
                _record_group_match(
                    block_hits,
                    group,
                    key=tuple(item[1] for item in group),
                    sheet=sheet,
                    kind="horizontal_block",
                    precision=precision,
                )
    return _flags_from_block_hits(block_hits, sheet=sheet)


def _collect_vertical_blocks(
    cells: dict[tuple[int, int], str],
    *,
    sheet: str,
    max_row: int,
    max_col: int,
    skip_cols: set[int],
    skip_rows: set[int],
    precision: dict[int, int],
) -> list[dict[str, Any]]:
    block_hits: dict[tuple[Any, ...], dict[str, Any]] = {}
    seen_triplets: set[tuple[Any, ...]] = set()
    for col in range(1, max_col + 1):
        if col in skip_cols:
            continue
        runs = _numeric_runs_along(cells, "vertical", col, range(1, max_row + 1), skip_rows)
        for run in runs:
            run_values = [item[3] for item in run]
            if _monotonic_design_series(run_values):
                continue
            if _nearly_identical(run_values, [item[2] for item in run]):
                continue
            for group in _vertical_aligned_triples(run):
                values = tuple(round(item[3], 9) for item in group)
                row_key = tuple(item[0] for item in group)
                evidence = (row_key, values)
                if evidence in seen_triplets:
                    continue
                seen_triplets.add(evidence)
                _record_group_match(
                    block_hits,
                    group,
                    key=("rows", row_key),
                    sheet=sheet,
                    kind="vertical_block",
                    precision=precision,
                )
    return _flags_from_block_hits(block_hits, sheet=sheet)


def _vertical_aligned_triples(
    run: list[tuple[int, int, str, float]],
) -> list[list[tuple[int, int, str, float]]]:
    if len(run) < 3:
        return []
    groups = []
    for start in range(0, len(run) - 2, 3):
        group = run[start : start + 3]
        if len(group) < 3:
            break
        rows = [item[0] for item in group]
        if rows[-1] - rows[0] != 2:
            continue
        groups.append(group)
    return groups


def _monotonic_design_series(values: list[float]) -> bool:
    if len(values) < 3:
        return False
    if _constant_step(values) or _looks_like_axis("", values):
        return True
    distinct = {round(value, 9) for value in values}
    if len(distinct) <= max(3, len(values) // 3):
        increasing = all(values[index] >= values[index - 1] - 1e-12 for index in range(1, len(values)))
        decreasing = all(values[index] <= values[index - 1] + 1e-12 for index in range(1, len(values)))
        return increasing or decreasing
    return False


def _record_group_match(
    block_hits: dict[tuple[Any, ...], dict[str, Any]],
    group: list[tuple[int, int, str, float]],
    *,
    key: tuple[Any, ...],
    sheet: str,
    kind: str,
    precision: dict[int, int],
) -> None:
    values = [item[3] for item in group]
    raw = [item[2] for item in group]
    places = [precision.get(item[1], _decimal_places(item[2])) for item in group]
    if _skip_midpoint_group(values, raw, places):
        return
    record = block_hits.setdefault(
        key,
        {
            "kind": kind,
            "sheet": sheet,
            "hits": [],
            "comparable": 0,
            "locations": [],
            "refs": [],
            "midpoint_indexes": [],
            "places": places,
            "sample_values": [],
        },
    )
    record["comparable"] += 1
    matches = _midpoint_matches(values, raw, places)
    refs = [cell_ref(item[0], item[1]) for item in group]
    record["locations"] = refs
    record["sample_values"].extend(values)
    if not matches:
        return
    for match in matches:
        record["midpoint_indexes"].append(match["index"])
        record["hits"].append(
            {
                "cells": refs,
                "values": values,
                "recipe": match["recipe"],
                "midpoint_cell": refs[match["index"]],
                "midpoint_index": match["index"],
                "group_id": record["comparable"],
            }
        )
    record["refs"].append(range_ref(group[0][0], group[0][1], group[-1][0], group[-1][1]))


def _flags_from_block_hits(
    block_hits: dict[tuple[Any, ...], dict[str, Any]],
    *,
    sheet: str,
) -> list[dict[str, Any]]:
    found = []
    for record in block_hits.values():
        kept = _keep_midpoint_hits(
            record["hits"],
            record["comparable"],
            kind=record["kind"],
            locations=record["refs"][:8] or record["locations"],
            sheet=sheet,
            midpoint_indexes=record["midpoint_indexes"],
            places=record["places"],
            sample_values=record["sample_values"],
        )
        if kept:
            found.append(kept)
    return found


def _labeled_replicate_groups(
    cells: dict[tuple[int, int], str],
    max_row: int,
    max_col: int,
    skip_cols: set[int],
) -> list[list[int]]:
    header_row = _header_row(cells, max_row, max_col)
    if header_row is None:
        return []
    labels = [cells.get((header_row, col), "").strip() for col in range(1, max_col + 1)]
    groups: list[list[int]] = []
    named: dict[str, list[int]] = defaultdict(list)
    for index, label in enumerate(labels, start=1):
        if index in skip_cols or not REPLICATE_NAMES.search(label or ""):
            continue
        stem = REPLICATE_NAMES.sub("", label).strip("_- ") or "replicate"
        named[stem.lower()].append(index)
    groups.extend(cols for cols in named.values() if len(cols) >= 3)
    col = 1
    while col <= max_col:
        label = labels[col - 1]
        if col in skip_cols or not label or _parse_finite(label) is not None or REPLICATE_NAMES.search(label):
            col += 1
            continue
        block = [col]
        nxt = col + 1
        while nxt <= max_col and nxt not in skip_cols:
            next_label = labels[nxt - 1]
            if next_label and _parse_finite(next_label) is None:
                break
            block.append(nxt)
            nxt += 1
        if len(block) >= 3:
            if len(block) % 3 == 0:
                groups.extend(block[index : index + 3] for index in range(0, len(block), 3))
            else:
                groups.append(block)
        col = nxt if nxt > col else col + 1
    unique: list[list[int]] = []
    seen: set[tuple[int, ...]] = set()
    for group in groups:
        key = tuple(group)
        if key in seen:
            continue
        seen.add(key)
        unique.append(group)
    return unique


def _header_row(cells: dict[tuple[int, int], str], max_row: int, max_col: int) -> int | None:
    for row in range(1, min(max_row, 8) + 1):
        labels = 0
        numbers = 0
        for col in range(1, max_col + 1):
            text = cells.get((row, col), "").strip()
            if not text:
                continue
            if _parse_finite(text) is None:
                labels += 1
            else:
                numbers += 1
        if labels >= 2 and labels >= numbers:
            return row
    return None


def _score_column_groups(
    cells: dict[tuple[int, int], str],
    groups: list[list[int]],
    *,
    sheet: str,
    max_row: int,
    skip_rows: set[int],
    precision: dict[int, int],
    kind: str,
) -> list[dict[str, Any]]:
    block_hits: dict[tuple[Any, ...], dict[str, Any]] = {}
    header = _header_row(cells, max_row, max(groups[0]) if groups else 1)
    start_row = (header or 0) + 1
    for cols in groups:
        for row in range(start_row, max_row + 1):
            if row in skip_rows:
                continue
            group = []
            missing = False
            for col in cols:
                raw = cells.get((row, col), "")
                parsed = _parse_finite(raw)
                if parsed is None:
                    missing = True
                    break
                group.append((row, col, raw, parsed))
            if missing or len(group) < 3:
                continue
            if len(group) == 3:
                parts = [group]
            elif len(group) % 3 == 0:
                parts = [group[index : index + 3] for index in range(0, len(group), 3)]
            elif 4 <= len(group) <= 8:
                parts = [group[index : index + 3] for index in range(0, len(group) - 2)]
            else:
                parts = [group]
            for part in parts:
                _record_group_match(
                    block_hits,
                    part,
                    key=tuple(item[1] for item in part),
                    sheet=sheet,
                    kind=kind,
                    precision=precision,
                )
    return _flags_from_block_hits(block_hits, sheet=sheet)


def _numeric_runs_along(
    cells: dict[tuple[int, int], str],
    orientation: str,
    outer: int,
    inner_range: range,
    skip_inner: set[int],
) -> list[list[tuple[int, int, str, float]]]:
    runs: list[list[tuple[int, int, str, float]]] = []
    current: list[tuple[int, int, str, float]] = []
    for inner in inner_range:
        row, col = (outer, inner) if orientation == "horizontal" else (inner, outer)
        if inner in skip_inner:
            if current:
                runs.append(current)
                current = []
            continue
        raw = cells.get((row, col), "")
        parsed = _parse_finite(raw)
        if parsed is None:
            if current:
                runs.append(current)
                current = []
            continue
        current.append((row, col, raw, parsed))
    if current:
        runs.append(current)
    return [run for run in runs if len(run) >= 3]


def _candidate_groups(
    run: list[tuple[int, int, str, float]],
    *,
    orientation: str = "horizontal",
) -> list[list[tuple[int, int, str, float]]]:
    if len(run) < 3:
        return []
    if len(run) == 3:
        return [run]
    if len(run) % 3 == 0:
        return [run[index : index + 3] for index in range(0, len(run), 3)]
    if 4 <= len(run) <= 8:
        return [run[index : index + 3] for index in range(0, len(run) - 2)]
    if len(run) <= 15:
        groups = []
        for i in range(len(run)):
            for j in range(i + 1, len(run)):
                for k in range(j + 1, len(run)):
                    groups.append([run[i], run[j], run[k]])
        return groups
    return [run[index : index + 3] for index in range(0, len(run) - 2)]


def _skip_midpoint_group(values: list[float], raw: list[str], places: list[int] | None = None) -> bool:
    if len(values) < 3:
        return True
    if _nearly_identical(values, raw, places):
        return True
    if _coarse_integer_group(values):
        return True
    if not _comparable_scale(values):
        return True
    return False


def _keep_midpoint_hits(
    hits: list[dict[str, Any]],
    comparable: int,
    *,
    kind: str,
    locations: list[str],
    sheet: str = "",
    midpoint_indexes: list[int] | None = None,
    places: list[int] | None = None,
    sample_values: list[float] | None = None,
    require_whole_series: bool = False,
) -> dict[str, Any] | None:
    del require_whole_series
    if comparable < MIN_MIDPOINT_GROUPS or len(hits) < MIN_MIDPOINT_GROUPS:
        return None
    indexes = midpoint_indexes or [hit.get("midpoint_index", -1) for hit in hits]
    if not indexes:
        return None
    majority = max(set(indexes), key=indexes.count)
    consistent = []
    seen_groups: set[Any] = set()
    for hit in hits:
        if hit.get("midpoint_index") != majority:
            continue
        group_id = hit.get("group_id", id(hit))
        if group_id in seen_groups:
            continue
        seen_groups.add(group_id)
        consistent.append(hit)
    if len(consistent) < MIN_MIDPOINT_GROUPS:
        return None
    share = len(consistent) / comparable
    if share < MIDPOINT_SHARE:
        return None
    chance = _chance_midpoint_rate(sample_values or [], places or [])
    if share < chance + 0.35 or share < max(MIDPOINT_SHARE, 3.0 * chance):
        return None
    return {
        "kind": kind,
        "sheet": sheet,
        "matching_groups": len(consistent),
        "comparable_groups": comparable,
        "locations": locations,
        "examples": consistent[:8],
        "midpoint_index": majority,
        "chance_rate": chance,
    }


def _midpoint_flag(group: dict[str, Any]) -> dict[str, Any]:
    example = group["examples"][0]
    recipe = example.get("recipe", "one value equals the average of the other two")
    sheet = group.get("sheet") or ""
    refs = example.get("cells") or group["locations"]
    location = ", ".join(str(item) for item in refs)
    sheet_bit = f"Sheet {sheet!r} " if sheet else ""
    message = (
        f"{sheet_bit}{location}: midpoint-replicate pattern across {group['matching_groups']} of "
        f"{group['comparable_groups']} groups. "
        f"Example: {recipe}. One group can be chance; this pattern repeats."
    )
    return _flag(
        "midpoint_replicate",
        "alert",
        message,
        matching_points=group["matching_groups"],
        details=group,
    )


def _row_looks_like_axis(cells: dict[tuple[int, int], str], row: int, max_col: int) -> bool:
    labels = []
    values = []
    for col in range(1, max_col + 1):
        text = cells.get((row, col), "").strip()
        if not text:
            continue
        parsed = _parse_finite(text)
        if parsed is None:
            labels.append(text)
        else:
            values.append(parsed)
    if any(AXIS_NAMES.search(label) for label in labels) and len(values) < 3:
        return True
    return False


def _nearly_identical(values: list[float], raw: list[str], places: list[int] | None = None) -> bool:
    span = max(values) - min(values)
    inferred = max(places or [_decimal_places(item) for item in raw] or [0])
    half_unit = 0.5 * (10 ** (-inferred) if inferred else 1.0)
    scale = max(abs(value) for value in values) or 1.0
    return span <= max(half_unit, 1e-9 * scale)


def _coarse_integer_group(values: list[float]) -> bool:
    if not _all_integers(values):
        return False
    return max(abs(value) for value in values) < 100


def _comparable_scale(values: list[float]) -> bool:
    magnitudes = [abs(value) for value in values if abs(value) > ABS_TOL]
    if len(magnitudes) < 2:
        return True
    return max(magnitudes) / min(magnitudes) <= 25.0


def _column_precision(cells: dict[tuple[int, int], str], col: int, max_row: int) -> int:
    places = []
    for row in range(1, max_row + 1):
        raw = cells.get((row, col), "")
        if _parse_finite(raw) is None:
            continue
        places.append(_decimal_places(raw))
    if not places:
        return 0
    counts = Counter(places)
    robust = [place for place, count in counts.items() if count >= 2 or count == len(places)]
    return max(robust) if robust else max(places)


def _chance_midpoint_rate(values: list[float], places: list[int]) -> float:
    if len(values) < 3:
        return 1.0
    inferred = max(places or [0])
    scale = 10 ** inferred if inferred else 1.0
    quantized = {round(value * scale) for value in values}
    levels = max(len(quantized), 1)
    spread = max(values) - min(values)
    if inferred == 0:
        levels = max(levels, int(round(spread)) + 1)
    else:
        levels = max(levels, int(round(spread * scale)) + 1)
    group_size = max(3, len(places) or 3)
    pair_count = max(1, (group_size - 1) * (group_size - 2) // 2)
    return min(0.9, pair_count / max(levels, 2))


def _column_looks_like_axis(cells: dict[tuple[int, int], str], col: int, max_row: int) -> bool:
    labels = []
    values = []
    for row in range(1, max_row + 1):
        text = cells.get((row, col), "").strip()
        if not text:
            continue
        parsed = _parse_finite(text)
        if parsed is None:
            labels.append(text)
        else:
            values.append(parsed)
    if any(AXIS_NAMES.search(label) for label in labels) and _axis_values(values):
        return True
    return _looks_like_axis("", values)


def _axis_values(values: list[float]) -> bool:
    if len(values) < 3:
        return False
    if _looks_like_axis("", values):
        return True
    distinct = {round(value, 9) for value in values}
    return len(distinct) <= max(3, len(values) // 3)


def _row_or_col_is_mean(
    cells: dict[tuple[int, int], str],
    *,
    row: int | None,
    col: int | None,
    max_row: int = 0,
    max_col: int = 0,
) -> bool:
    if row is not None:
        for index in range(1, max_col + 1):
            text = cells.get((row, index), "")
            if text and _parse_finite(text) is None and MEAN_NAMES.search(text):
                return True
    if col is not None:
        for index in range(1, max_row + 1):
            text = cells.get((index, col), "")
            if text and _parse_finite(text) is None and MEAN_NAMES.search(text):
                return True
    return False


def _midpoint_match(
    values: list[float],
    raw: list[str],
    places: list[int] | None = None,
) -> dict[str, Any] | None:
    matches = _midpoint_matches(values, raw, places)
    return matches[0] if matches else None


def _midpoint_matches(
    values: list[float],
    raw: list[str],
    places: list[int] | None = None,
) -> list[dict[str, Any]]:
    n = len(values)
    inferred = places or [_decimal_places(item) for item in raw]
    matches = []
    seen: set[int] = set()
    for index in range(n):
        for left_i in range(n):
            if left_i == index:
                continue
            for right_i in range(left_i + 1, n):
                if right_i == index:
                    continue
                average = (values[left_i] + values[right_i]) / 2.0
                if _equals_within_rounding(values[index], average, inferred) and index not in seen:
                    seen.add(index)
                    matches.append(
                        {
                            "index": index,
                            "recipe": (
                                f"{values[index]:.12g} equals the average of "
                                f"{values[left_i]:.12g} and {values[right_i]:.12g}"
                            ),
                        }
                    )
    return matches


def _equals_within_rounding(value: float, average: float, places: list[int]) -> bool:
    if _close(value, average):
        return True
    inferred = max(places or [0])
    half_unit = 0.5 * (10 ** (-inferred) if inferred else 1.0)
    return abs(value - average) <= half_unit + 1e-9


def _normalize_numeric_text(value: str) -> str:
    parsed = _parse_finite(value)
    if parsed is None:
        return value.strip()
    text = f"{parsed:.12g}"
    if "e" in text.lower():
        text = f"{parsed:.12f}".rstrip("0").rstrip(".")
    return text


def _decimal_places(value: str) -> int:
    text = _normalize_numeric_text(value).replace(",", "")
    if "." not in text:
        return 0
    frac = re.sub(r"[^0-9].*$", "", text.split(".", 1)[1])
    return len(frac)


def _all_integers(values: list[float]) -> bool:
    return bool(values) and all(abs(value - round(value)) <= 1e-9 for value in values)


def _constant_step(values: list[float]) -> bool:
    if len(values) < 3:
        return False
    step = values[1] - values[0]
    return all(_close(values[index] - values[index - 1], step) for index in range(2, len(values)))


def _leftover_formulas(grid: dict[str, Any], *, sheet: str) -> list[dict[str, Any]]:
    formulas: dict[tuple[int, int], str] = grid.get("formulas") or {}  # type: ignore[assignment]
    if not formulas:
        return []
    cells: dict[tuple[int, int], str] = grid["cells"]  # type: ignore[assignment]
    hidden_rows = set(grid.get("hidden_rows") or [])
    hidden_cols = set(grid.get("hidden_cols") or [])
    sheet_hidden = str(grid.get("hidden") or "visible") not in {"", "visible"}
    random_hits: list[dict[str, Any]] = []
    alert_derived: list[dict[str, Any]] = []
    review_by_column: dict[int, list[dict[str, Any]]] = defaultdict(list)
    max_row = int(grid["max_row"])
    max_col = int(grid["max_col"])
    blocks = _replicate_formula_blocks(cells, max_row, max_col)
    for (row, col), formula in sorted(formulas.items()):
        hidden = sheet_hidden or row in hidden_rows or col in hidden_cols
        record = {
            "cell": cell_ref(row, col),
            "formula": formula if formula.startswith("=") else f"={formula}",
            "cached_value": cells.get((row, col), ""),
            "hidden_sheet": sheet_hidden,
            "hidden_row": row in hidden_rows,
            "hidden_column": col in hidden_cols,
            "column": col,
            "column_label": _label_above(cells, row, col) or "",
        }
        if RANDOM_FORMULA.search(formula):
            random_hits.append(record)
            continue
        if _is_summary_formula(formula, cells, row, col, max_row, max_col):
            continue
        if not CELL_REF.search(formula):
            continue
        if hidden or _formula_derives_replicate(formula, row, col, cells, blocks):
            alert_derived.append(record)
        else:
            review_by_column[col].append(record)
    flags = []
    if random_hits:
        flags.append(_formula_flag("leftover_random_formula", sheet, random_hits, "random-number", "alert"))
    if alert_derived:
        flags.append(
            _formula_flag(
                "leftover_derived_formula",
                sheet,
                alert_derived,
                "derived-measurement",
                "alert",
            )
        )
    if review_by_column:
        review_hits = [hit for col in sorted(review_by_column) for hit in review_by_column[col]]
        flags.append(_review_formula_flag(sheet, review_by_column, review_hits))
    return flags


def _review_formula_flag(
    sheet: str,
    review_by_column: dict[int, list[dict[str, Any]]],
    hits: list[dict[str, Any]],
) -> dict[str, Any]:
    columns = []
    for col in sorted(review_by_column):
        label = next((hit["column_label"] for hit in review_by_column[col] if hit["column_label"]), "")
        letter = cell_ref(1, col)[:-1]
        columns.append(f"{letter} ({label})" if label else letter)
    preview = "; ".join(
        f"{hit['cell']} {hit['formula']}" for hit in hits[:8]
    )
    extra = "" if len(hits) <= 8 else f" and {len(hits) - 8} more"
    message = (
        f"Sheet {sheet!r} has {len(hits)} derived formula(s) to review in columns "
        + ", ".join(columns)
        + f": {preview}{extra}. Ordinary summary formulas are not listed."
    )
    return _flag(
        "leftover_derived_formula",
        "review",
        message,
        matching_points=len(hits),
        details={"sheet": sheet, "cells": hits[:40], "columns": columns},
    )


def _replicate_formula_blocks(
    cells: dict[tuple[int, int], str],
    max_row: int,
    max_col: int,
) -> list[dict[str, Any]]:
    skip_cols = {
        col
        for col in range(1, max_col + 1)
        if _column_looks_like_axis(cells, col, max_row)
        or _row_or_col_is_mean(cells, row=None, col=col, max_row=max_row)
    }
    blocks = []
    for header, end_row in _table_spans(cells, max_row, max_col):
        groups = _labeled_replicate_groups_at(cells, header, end_row, max_col, skip_cols)
        for cols in groups:
            cells_in_block: set[tuple[int, int]] = set()
            values: list[float] = []
            for row in range(header + 1, end_row + 1):
                for col in cols:
                    cells_in_block.add((row, col))
                    parsed = _parse_finite(cells.get((row, col), ""))
                    if parsed is not None:
                        values.append(parsed)
            blocks.append(
                {
                    "cols": set(cols),
                    "cells": cells_in_block,
                    "values": values,
                    "start": header + 1,
                    "end": end_row,
                }
            )
    return blocks


def _table_spans(
    cells: dict[tuple[int, int], str],
    max_row: int,
    max_col: int,
) -> list[tuple[int, int]]:
    headers = []
    for row in range(1, max_row + 1):
        labels = 0
        numbers = 0
        for col in range(1, max_col + 1):
            text = cells.get((row, col), "").strip()
            if not text:
                continue
            if _parse_finite(text) is None:
                labels += 1
            else:
                numbers += 1
        if labels >= 2 and labels >= numbers:
            headers.append(row)
    spans = []
    for index, header in enumerate(headers):
        limit = headers[index + 1] - 1 if index + 1 < len(headers) else max_row
        end = header
        blank_run = 0
        for row in range(header + 1, limit + 1):
            empty = all(not cells.get((row, col), "").strip() for col in range(1, max_col + 1))
            if empty:
                blank_run += 1
                if blank_run >= 1 and end > header:
                    break
                continue
            blank_run = 0
            end = row
        if end > header:
            spans.append((header, end))
    return spans


def _labeled_replicate_groups_at(
    cells: dict[tuple[int, int], str],
    header_row: int,
    end_row: int,
    max_col: int,
    skip_cols: set[int],
) -> list[list[int]]:
    del end_row
    labels = [cells.get((header_row, col), "").strip() for col in range(1, max_col + 1)]
    groups: list[list[int]] = []
    named: dict[str, list[int]] = defaultdict(list)
    for index, label in enumerate(labels, start=1):
        if index in skip_cols or not REPLICATE_NAMES.search(label or ""):
            continue
        stem = REPLICATE_NAMES.sub("", label).strip("_- ") or "replicate"
        named[stem.lower()].append(index)
    groups.extend(cols for cols in named.values() if len(cols) >= 3)
    return groups


def _formula_derives_replicate(
    formula: str,
    row: int,
    col: int,
    cells: dict[tuple[int, int], str],
    blocks: list[dict[str, Any]],
) -> bool:
    home = next(
        (
            block
            for block in blocks
            if col in block["cols"] and block["start"] <= row <= block["end"]
        ),
        None,
    )
    if home is None:
        return False
    for match in FORMULA_REF.finditer(formula):
        ref_row = int(match.group("row"))
        ref_col = _col_index_from_letters(match.group("col"))
        if (
            ref_col in home["cols"]
            and ref_col != col
            and home["start"] <= ref_row <= home["end"]
        ):
            return True
    values = home["values"]
    if len(values) >= 3 and _nearly_identical(values, [str(value) for value in values]):
        return (row, col) in home["cells"]
    return False


def _col_index_from_letters(letters: str) -> int:
    index = 0
    for ch in letters:
        index = index * 26 + (ord(ch.upper()) - 64)
    return index


def _is_summary_formula(
    formula: str,
    cells: dict[tuple[int, int], str],
    row: int,
    col: int,
    max_row: int,
    max_col: int,
) -> bool:
    text = formula.lstrip("=").strip()
    if SUMMARY_FORMULA.search(text):
        return True
    if _row_or_col_is_mean(cells, row=row, col=None, max_col=max_col) or _row_or_col_is_mean(
        cells, row=None, col=col, max_row=max_row
    ):
        if re.search(r"\b(AVERAGE|SUM|STDEV)", text, re.I) or re.search(r"/ ?\d+", text):
            return True
        label = _label_above(cells, row, col) or _label_to_left(cells, row, col) or ""
        if SUMMARY_NAMES.search(label):
            return True
    label = _label_above(cells, row, col) or ""
    if SUMMARY_NAMES.search(label) and (
        SUMMARY_FORMULA.search(text) or re.search(r"\b(AVERAGE|STDEV|SUM|COUNT)\s*\(", text, re.I)
    ):
        return True
    return False


def _formula_flag(
    check: str,
    sheet: str,
    hits: list[dict[str, Any]],
    kind: str,
    severity: str,
    *,
    column_label: str = "",
    column: int | None = None,
) -> dict[str, Any]:
    preview = []
    for hit in hits[:8]:
        hidden_bits = []
        if hit["hidden_sheet"]:
            hidden_bits.append("hidden sheet")
        if hit["hidden_row"]:
            hidden_bits.append("hidden row")
        if hit["hidden_column"]:
            hidden_bits.append("hidden column")
        suffix = f" ({', '.join(hidden_bits)})" if hidden_bits else ""
        preview.append(f"{hit['cell']} {hit['formula']}{suffix}")
    extra = "" if len(hits) <= 8 else f" and {len(hits) - 8} more"
    hidden_note = ""
    total_hidden = sum(
        1 for hit in hits if hit["hidden_sheet"] or hit["hidden_row"] or hit["hidden_column"]
    )
    if total_hidden:
        hidden_note = f" {total_hidden} of these cells are on a hidden sheet, row or column."
    column_note = ""
    if column is not None:
        letter = cell_ref(1, column)[:-1]
        label_bit = f" ({column_label})" if column_label else ""
        column_note = f" Column {letter}{label_bit}."
    review_note = " Review these derived formulas before keeping them." if severity == "review" else ""
    message = (
        f"Sheet {sheet!r} has {len(hits)} leftover {kind} formula(s): "
        + "; ".join(preview)
        + extra
        + "."
        + column_note
        + hidden_note
        + review_note
        + " Ordinary summary formulas are not listed."
    )
    return _flag(
        check,
        severity,
        message,
        matching_points=len(hits),
        details={
            "sheet": sheet,
            "cells": hits[:40],
            "hidden_count": total_hidden,
            "column_label": column_label,
        },
    )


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
    if n < MIN_SERIES * 2:
        return None
    seen: dict[tuple[str, ...], int] = {}
    best: tuple[int, int, int] | None = None
    for start in range(0, n - MIN_SERIES + 1):
        key = tuple(_index_token(value) for value in values[start : start + MIN_SERIES])
        previous = seen.get(key)
        if previous is None or start < previous + MIN_SERIES:
            seen.setdefault(key, start)
            continue
        length = MIN_SERIES
        while (
            previous + length < start
            and start + length < n
            and _close(values[previous + length], values[start + length])
        ):
            length += 1
        if best is None or length > best[2]:
            best = (previous, start, length)
    return best


def _parse_number(value: str) -> float | None:
    text = value.strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_finite(value: str) -> float | None:
    parsed = _parse_number(value)
    if parsed is None or not math.isfinite(parsed):
        return None
    return parsed


def _decimal_ending(value: str) -> str | None:
    text = value.strip().replace(",", "")
    if "." not in text:
        return None
    frac = text.split(".", 1)[1]
    frac = re.sub(r"[^0-9].*$", "", frac)
    return frac or None


def _close(left: float, right: float) -> bool:
    if not math.isfinite(left) or not math.isfinite(right):
        return False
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
        "wording": (
            "numeric anomaly"
            if any(
                token in check
                for token in (
                    "impossible",
                    "offset",
                    "ratio",
                    "scale",
                    "decimal",
                    "segment",
                    "midpoint",
                    "formula",
                )
            )
            else "candidate duplication"
        ),
    }
