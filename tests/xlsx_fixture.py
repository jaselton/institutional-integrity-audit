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
) -> Path:
    file_path = Path(path)
    names = list(sheets)
    chart_sheets = chart_sheets or set()
    with zipfile.ZipFile(file_path, "w") as archive:
        archive.writestr("[Content_Types].xml", _content_types(names, chart_sheets))
        archive.writestr("_rels/.rels", _root_rels())
        archive.writestr("xl/workbook.xml", _workbook(names))
        archive.writestr("xl/_rels/workbook.xml.rels", _workbook_rels(names, chart_sheets))
        for index, name in enumerate(names, start=1):
            if name in chart_sheets:
                archive.writestr(
                    f"xl/chartsheets/sheet{index}.xml",
                    '<?xml version="1.0" encoding="UTF-8"?><chartsheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
                )
            else:
                numbers = None if row_numbers is None else row_numbers.get(name)
                archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet(sheets[name], numbers))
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


def _workbook(names: list[str]) -> str:
    sheets = "".join(
        f'<sheet name="{escape(name)}" sheetId="{index}" r:id="rId{index}"/>'
        for index, name in enumerate(names, start=1)
    )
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


def _sheet(rows: list[list[str]], row_numbers: list[int] | None = None) -> str:
    xml_rows = []
    for offset, row in enumerate(rows):
        row_index = row_numbers[offset] if row_numbers else offset + 1
        cells = []
        for col_index, value in enumerate(row):
            if value == "":
                continue
            ref = f"{_col_letter(col_index)}{row_index}"
            cells.append(
                f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>'
            )
        xml_rows.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>'
    )


def _col_letter(index: int) -> str:
    letters = ""
    current = index + 1
    while current:
        current, remainder = divmod(current - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters
