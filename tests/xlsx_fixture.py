"""Write a minimal fictional .xlsx workbook for offline tests."""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


def write_xlsx(
    path: str | Path,
    sheets: dict[str, list[list[str]]],
    *,
    row_numbers: dict[str, list[int]] | None = None,
    chart_sheets: set[str] | None = None,
    formulas: dict[str, dict[tuple[int, int], str | dict[str, str]]] | None = None,
    hidden_sheets: set[str] | None = None,
    hidden_rows: dict[str, set[int]] | None = None,
    hidden_cols: dict[str, set[int]] | None = None,
) -> Path:
    file_path = Path(path)
    names = list(sheets)
    chart_sheets = chart_sheets or set()
    hidden_sheets = hidden_sheets or set()
    formulas = formulas or {}
    hidden_rows = hidden_rows or {}
    hidden_cols = hidden_cols or {}
    with zipfile.ZipFile(file_path, "w") as archive:
        archive.writestr("[Content_Types].xml", _content_types(names, chart_sheets))
        archive.writestr("_rels/.rels", _root_rels())
        archive.writestr("xl/workbook.xml", _workbook(names, hidden_sheets))
        archive.writestr("xl/_rels/workbook.xml.rels", _workbook_rels(names, chart_sheets))
        for index, name in enumerate(names, start=1):
            if name in chart_sheets:
                archive.writestr(
                    f"xl/chartsheets/sheet{index}.xml",
                    '<?xml version="1.0" encoding="UTF-8"?><chartsheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
                )
            else:
                numbers = None if row_numbers is None else row_numbers.get(name)
                archive.writestr(
                    f"xl/worksheets/sheet{index}.xml",
                    _sheet(
                        sheets[name],
                        numbers,
                        formulas=formulas.get(name),
                        hidden_rows=hidden_rows.get(name),
                        hidden_cols=hidden_cols.get(name),
                    ),
                )
    return file_path


def _content_types(names: list[str], chart_sheets: set[str]) -> str:
    overrides = []
    for index, name in enumerate(names, start=1):
        if name in chart_sheets:
            overrides.append(
                f'<Override PartName="/xl/chartsheets/sheet{index}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.chartsheet+xml"/>'
            )
        else:
            overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
    overrides = "\n".join(overrides)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        f"{overrides}</Types>"
    )


def _root_rels() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )


def _workbook(names: list[str], hidden_sheets: set[str]) -> str:
    parts = []
    for index, name in enumerate(names, start=1):
        state = ' state="hidden"' if name in hidden_sheets else ""
        parts.append(f'<sheet name="{escape(name)}" sheetId="{index}" r:id="rId{index}"{state}/>')
    sheets = "".join(parts)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets}</sheets></workbook>"
    )


def _workbook_rels(names: list[str], chart_sheets: set[str]) -> str:
    parts = []
    for index, name in enumerate(names, start=1):
        if name in chart_sheets:
            parts.append(
                f'<Relationship Id="rId{index}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chartsheet" '
                f'Target="chartsheets/sheet{index}.xml"/>'
            )
        else:
            parts.append(
                f'<Relationship Id="rId{index}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{index}.xml"/>'
            )
    rels = "".join(parts)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels}</Relationships>"
    )


def _sheet(
    rows: list[list[str]],
    row_numbers: list[int] | None = None,
    *,
    formulas: dict[tuple[int, int], str | dict[str, str]] | None = None,
    hidden_rows: set[int] | None = None,
    hidden_cols: set[int] | None = None,
) -> str:
    formulas = formulas or {}
    hidden_rows = hidden_rows or set()
    hidden_cols = hidden_cols or set()
    xml_rows = []
    seen_rows: set[int] = set()
    for offset, row in enumerate(rows):
        row_index = row_numbers[offset] if row_numbers else offset + 1
        seen_rows.add(row_index)
        xml_rows.append(_row_xml(row_index, row, formulas, hidden_rows))
    extra_rows = sorted({row for row, _col in formulas} - seen_rows)
    for row_index in extra_rows:
        xml_rows.append(_row_xml(row_index, [], formulas, hidden_rows))
    cols_xml = ""
    if hidden_cols:
        col_parts = [
            f'<col min="{col}" max="{col}" hidden="1"/>' for col in sorted(hidden_cols)
        ]
        cols_xml = f'<cols>{"".join(col_parts)}</cols>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{cols_xml}<sheetData>{''.join(xml_rows)}</sheetData></worksheet>"
    )


def _row_xml(
    row_index: int,
    row: list[str],
    formulas: dict[tuple[int, int], str | dict[str, str]],
    hidden_rows: set[int],
) -> str:
    cells = []
    width = max(len(row), max((col for r, col in formulas if r == row_index), default=0))
    for col_index in range(1, width + 1):
        value = row[col_index - 1] if col_index <= len(row) else ""
        formula = formulas.get((row_index, col_index), "")
        if value == "" and not formula:
            continue
        ref = f"{_col_letter(col_index - 1)}{row_index}"
        cells.append(_cell_xml(ref, value, formula))
    hidden_attr = ' hidden="1"' if row_index in hidden_rows else ""
    return f'<row r="{row_index}"{hidden_attr}>{"".join(cells)}</row>'


def _cell_xml(ref: str, value: str, formula: str | dict[str, str]) -> str:
    formula_xml = _formula_xml(formula)
    has_formula = bool(formula)
    if has_formula and (value == "" or _looks_numeric(value)):
        cached = f"<v>{escape(value)}</v>" if value else ""
        return f'<c r="{ref}">{formula_xml}{cached}</c>'
    if value == "":
        return f'<c r="{ref}">{formula_xml}</c>'
    return f'<c r="{ref}" t="inlineStr">{formula_xml}<is><t>{escape(str(value))}</t></is></c>'


def _formula_xml(formula: str | dict[str, str]) -> str:
    if not formula:
        return ""
    if isinstance(formula, dict):
        shared = escape(formula.get("si", "0"))
        text = escape((formula.get("formula") or "").lstrip("="))
        ref = formula.get("ref")
        ref_attr = f' ref="{escape(ref)}"' if ref else ""
        if text:
            return f'<f t="shared" si="{shared}"{ref_attr}>{text}</f>'
        return f'<f t="shared" si="{shared}"/>'
    return f"<f>{escape(str(formula).lstrip('='))}</f>"


def _looks_numeric(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def _col_letter(index: int) -> str:
    letters = ""
    current = index + 1
    while current:
        current, remainder = divmod(current - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters
