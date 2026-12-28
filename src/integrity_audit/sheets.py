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
    read_xlsx_table,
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
    r"(rep(licate)?s?[_-]?\d+|trial[_-]?\d+|obs(ervation)?[_-]?\d+|meas(urement)?[_-]?\d+)",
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
MIN_MIDPOINT_GROUPS = 3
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
            header, rows, first_data_row = read_xlsx_table(path, sheet=sheet)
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
            header, rows, first_data_row = read_xlsx_table(path, sheet=name)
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
        flags.extend(
            _midpoint_replicates(
                header,
                rows,
                first_data_row=first_data_row,
                grid=_grid_for_midpoint(grid),
            )
        )
    elif grid is not None:
        flags.extend(_midpoint_replicates([], [], first_data_row=first_data_row, grid=grid))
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
            "A midpoint-replicate flag is kept only when the pattern repeats across several groups "
            "or along a series. Ordinary summary formulas are not leftover-formula flags."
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


def _grid_for_midpoint(grid: dict[str, Any] | None) -> dict[str, Any] | None:
    if grid is None:
        return None
    cells = int(grid.get("max_row") or 0) * int(grid.get("max_col") or 0)
    if cells > 5000:
        return None
    return grid


def _midpoint_replicates(
    header: list[str],
    rows: list[list[str]],
    *,
    first_data_row: int,
    grid: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    groups = _table_midpoint_groups(header, rows, first_data_row=first_data_row)
    if grid is not None:
        groups.extend(_grid_midpoint_groups(grid))
    flags = []
    seen: set[tuple[Any, ...]] = set()
    for group in groups:
        key = (group["kind"], tuple(group["locations"][:6]), group["matching_groups"])
        if key in seen:
            continue
        seen.add(key)
        flags.append(_midpoint_flag(group))
    return flags


def _table_midpoint_groups(
    header: list[str],
    rows: list[list[str]],
    *,
    first_data_row: int,
) -> list[dict[str, Any]]:
    if not header or not rows:
        return []
    found: list[dict[str, Any]] = []
    replicate_sets = _replicate_column_sets(header)
    numeric_indexes = [
        index
        for index, name in enumerate(header)
        if not MEAN_NAMES.search(name or "")
        and not AXIS_NAMES.search(name or "")
        and sum(_parse_finite(row[index]) is not None for row in rows) >= MIN_MIDPOINT_GROUPS
    ]
    if not replicate_sets:
        replicate_sets = _similar_numeric_triples(header, numeric_indexes)
    for indexes in replicate_sets:
        if any(MEAN_NAMES.search(header[index] or "") for index in indexes):
            continue
        hits = []
        comparable = 0
        for offset, row in enumerate(rows):
            raw = [row[index] if index < len(row) else "" for index in indexes]
            parsed = [_parse_finite(value) for value in raw]
            if any(value is None for value in parsed):
                continue
            values = [value for value in parsed if value is not None]
            if _all_integers(values):
                continue
            comparable += 1
            match = _midpoint_match(values, raw)
            if match is None:
                continue
            row_number = first_data_row + offset
            hits.append(
                {
                    "row": row_number,
                    "columns": [header[index] for index in indexes],
                    "values": values,
                    "midpoint_column": header[indexes[match["index"]]],
                    "recipe": match["recipe"],
                }
            )
        flag = _keep_midpoint_hits(
            hits,
            comparable,
            kind="replicate_columns",
            locations=[header[index] for index in indexes],
        )
        if flag:
            found.append(flag)

    for index, name in enumerate(header):
        if MEAN_NAMES.search(name or "") or AXIS_NAMES.search(name or ""):
            continue
        series = []
        raw_series = []
        row_numbers = []
        for offset, row in enumerate(rows):
            raw = row[index] if index < len(row) else ""
            parsed = _parse_finite(raw)
            if parsed is None:
                continue
            series.append(parsed)
            raw_series.append(raw)
            row_numbers.append(first_data_row + offset)
        series_flag = _series_midpoint_hits(name, series, raw_series, row_numbers)
        if series_flag:
            found.append(series_flag)
    return found


def _grid_midpoint_groups(grid: dict[str, Any]) -> list[dict[str, Any]]:
    cells: dict[tuple[int, int], str] = grid["cells"]  # type: ignore[assignment]
    max_row = int(grid["max_row"])
    max_col = int(grid["max_col"])
    found: list[dict[str, Any]] = []
    mean_cols = {
        col
        for col in range(1, max_col + 1)
        if _row_or_col_is_mean(cells, row=None, col=col, max_row=max_row)
    }
    axis_cols = {
        col for col in range(1, max_col + 1) if _column_looks_like_axis(cells, col, max_row)
    }
    mean_rows = {
        row
        for row in range(1, max_row + 1)
        if _row_or_col_is_mean(cells, row=row, col=None, max_col=max_col)
    }
    usable_cols = [col for col in range(1, max_col + 1) if col not in mean_cols and col not in axis_cols]
    for row in range(1, max_row + 1):
        if row in mean_rows:
            continue
        run = _numeric_run(cells, [(row, col) for col in usable_cols])
        found.extend(_triple_groups_along(run, kind="horizontal_series", axis="row", fixed=row))
    for col in usable_cols:
        run = _numeric_run(
            cells,
            [(row, col) for row in range(1, max_row + 1) if row not in mean_rows],
        )
        found.extend(_triple_groups_along(run, kind="vertical_series", axis="column", fixed=col))
    return found


def _triple_groups_along(
    run: list[tuple[int, int, str, float]],
    *,
    kind: str,
    axis: str,
    fixed: int,
) -> list[dict[str, Any]]:
    values = [item[3] for item in run]
    if _all_integers(values) or _constant_step(values) or _looks_like_axis("", values):
        return []
    if len(run) < MIN_MIDPOINT_GROUPS * 3:
        if len(run) >= MIN_SERIES:
            series_hits = []
            comparable = 0
            for start in range(0, len(run) - 2):
                window = run[start : start + 3]
                raw = [item[2] for item in window]
                nums = [item[3] for item in window]
                if _all_integers(nums):
                    continue
                comparable += 1
                match = _midpoint_match(nums, raw)
                if match is None:
                    continue
                series_hits.append(
                    {
                        "cells": [cell_ref(item[0], item[1]) for item in window],
                        "values": nums,
                        "recipe": match["recipe"],
                    }
                )
            kept = _keep_midpoint_hits(
                series_hits,
                comparable,
                kind=kind,
                locations=[cell_ref(item[0], item[1]) for item in run[:3]],
                require_whole_series=True,
            )
            return [kept] if kept else []
        return []

    hits = []
    comparable = 0
    for start in range(0, len(run) - 2, 3):
        window = run[start : start + 3]
        if len(window) < 3:
            break
        raw = [item[2] for item in window]
        nums = [item[3] for item in window]
        if _all_integers(nums):
            continue
        comparable += 1
        match = _midpoint_match(nums, raw)
        if match is None:
            continue
        hits.append(
            {
                "cells": [cell_ref(item[0], item[1]) for item in window],
                "values": nums,
                "recipe": match["recipe"],
                axis: fixed,
            }
        )
    kept = _keep_midpoint_hits(
        hits,
        comparable,
        kind=kind,
        locations=[cell_ref(item[0], item[1]) for item in run[:3]],
    )
    return [kept] if kept else []


def _series_midpoint_hits(
    name: str,
    series: list[float],
    raw_series: list[str],
    row_numbers: list[int],
) -> dict[str, Any] | None:
    if len(series) < MIN_SERIES or _all_integers(series) or _constant_step(series) or _looks_like_axis(name, series):
        return None
    hits = []
    comparable = 0
    for start in range(0, len(series) - 2):
        values = series[start : start + 3]
        raw = raw_series[start : start + 3]
        if _all_integers(values):
            continue
        comparable += 1
        match = _midpoint_match(values, raw)
        if match is None:
            continue
        hits.append(
            {
                "rows": row_numbers[start : start + 3],
                "values": values,
                "recipe": match["recipe"],
            }
        )
    return _keep_midpoint_hits(
        hits,
        comparable,
        kind="column_series",
        locations=[name],
        require_whole_series=True,
    )


def _keep_midpoint_hits(
    hits: list[dict[str, Any]],
    comparable: int,
    *,
    kind: str,
    locations: list[str],
    require_whole_series: bool = False,
) -> dict[str, Any] | None:
    if comparable < MIN_MIDPOINT_GROUPS or len(hits) < MIN_MIDPOINT_GROUPS:
        return None
    share = len(hits) / comparable
    if share < MIDPOINT_SHARE:
        return None
    return {
        "kind": kind,
        "matching_groups": len(hits),
        "comparable_groups": comparable,
        "locations": locations,
        "examples": hits[:8],
    }


def _midpoint_flag(group: dict[str, Any]) -> dict[str, Any]:
    example = group["examples"][0]
    recipe = example.get("recipe", "one value equals the average of the other two")
    location = ", ".join(str(item) for item in group["locations"])
    message = (
        f"Midpoint-replicate pattern across {group['matching_groups']} of "
        f"{group['comparable_groups']} groups ({group['kind']}: {location}). "
        f"Example: {recipe}. One group can be chance; this pattern repeats."
    )
    return _flag(
        "midpoint_replicate",
        "alert",
        message,
        matching_points=group["matching_groups"],
        details=group,
    )


def _replicate_column_sets(header: list[str]) -> list[list[int]]:
    buckets: dict[str, list[int]] = defaultdict(list)
    for index, name in enumerate(header):
        if not REPLICATE_NAMES.search(name or ""):
            continue
        stem = REPLICATE_NAMES.sub("", name).strip("_- ") or "replicate"
        buckets[stem.lower()].append(index)
    return [indexes for indexes in buckets.values() if len(indexes) >= 3]


def _similar_numeric_triples(header: list[str], numeric_indexes: list[int]) -> list[list[int]]:
    buckets: dict[str, list[int]] = defaultdict(list)
    for index in numeric_indexes:
        name = header[index]
        stem = re.sub(r"[\s_-]*\d+$", "", name or "").strip().lower()
        if not stem or AXIS_NAMES.search(name or "") or MEAN_NAMES.search(name or ""):
            continue
        buckets[stem].append(index)
    return [indexes[:3] for indexes in buckets.values() if len(indexes) >= 3]


def _numeric_run(
    cells: dict[tuple[int, int], str],
    positions: list[tuple[int, int]],
) -> list[tuple[int, int, str, float]]:
    run: list[tuple[int, int, str, float]] = []
    best: list[tuple[int, int, str, float]] = []
    for row, col in positions:
        raw = cells.get((row, col), "")
        parsed = _parse_finite(raw)
        if parsed is None:
            if len(run) > len(best):
                best = run
            run = []
            continue
        run.append((row, col, raw, parsed))
    if len(run) > len(best):
        best = run
    return best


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
    if any(AXIS_NAMES.search(label) for label in labels):
        return True
    return _looks_like_axis(labels[0] if labels else "", values)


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


def _midpoint_match(values: list[float], raw: list[str]) -> dict[str, Any] | None:
    for index in range(3):
        others = [values[j] for j in range(3) if j != index]
        average = (others[0] + others[1]) / 2.0
        if _equals_within_rounding(values[index], average, raw[index], raw):
            left, right = others
            return {
                "index": index,
                "recipe": (
                    f"{values[index]:.12g} equals the average of {left:.12g} and {right:.12g}"
                ),
            }
    return None


def _equals_within_rounding(value: float, average: float, raw_value: str, raw_group: list[str]) -> bool:
    if _close(value, average):
        return True
    places = max(_decimal_places(item) for item in raw_group)
    if places <= 0:
        return False
    return _close(value, round(average, places))


def _decimal_places(value: str) -> int:
    text = value.strip().replace(",", "")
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
    derived_hits: list[dict[str, Any]] = []
    max_row = int(grid["max_row"])
    max_col = int(grid["max_col"])
    for (row, col), formula in sorted(formulas.items()):
        record = {
            "cell": cell_ref(row, col),
            "formula": formula if formula.startswith("=") else f"={formula}",
            "cached_value": cells.get((row, col), ""),
            "hidden_sheet": sheet_hidden,
            "hidden_row": row in hidden_rows,
            "hidden_column": col in hidden_cols,
        }
        if RANDOM_FORMULA.search(formula):
            random_hits.append(record)
            continue
        if _is_summary_formula(formula, cells, row, col, max_row, max_col):
            continue
        if CELL_REF.search(formula):
            derived_hits.append(record)
    flags = []
    if random_hits:
        flags.append(_formula_flag("leftover_random_formula", sheet, random_hits, "random-number"))
    if derived_hits:
        flags.append(
            _formula_flag(
                "leftover_derived_formula",
                sheet,
                derived_hits,
                "derived-measurement",
            )
        )
    return flags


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


def _formula_flag(check: str, sheet: str, hits: list[dict[str, Any]], kind: str) -> dict[str, Any]:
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
    message = (
        f"Sheet {sheet!r} has {len(hits)} leftover {kind} formula(s): "
        + "; ".join(preview)
        + extra
        + "."
        + hidden_note
        + " Ordinary summary formulas are not listed."
    )
    return _flag(
        check,
        "alert",
        message,
        matching_points=len(hits),
        details={"sheet": sheet, "cells": hits[:40], "hidden_count": total_hidden},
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
