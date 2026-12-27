"""Minimal XLSX reader using only the standard library."""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from integrity_audit.errors import AuditError

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = {"r": "http://schemas.openxmlformats.org/package/2006/relationships"}
OFFICE_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def list_xlsx_sheets(path: str | Path) -> list[str]:
    file_path = Path(path)
    archive = _open_xlsx(file_path)
    with archive:
        return _sheet_names(archive)


def read_xlsx(path: str | Path, sheet: str | None = None) -> tuple[list[str], list[list[str]]]:
    file_path = Path(path)
    archive = _open_xlsx(file_path)
    with archive:
        shared = _shared_strings(archive)
        sheet_path = _sheet_path(archive, sheet)
        root = ET.fromstring(archive.read(sheet_path))
        rows: list[list[str]] = []
        for row in root.findall("m:sheetData/m:row", NS):
            values: dict[int, str] = {}
            max_idx = -1
            for cell in row.findall("m:c", NS):
                ref = cell.get("r") or ""
                idx = _col_index(ref)
                max_idx = max(max_idx, idx)
                values[idx] = _cell_value(cell, shared)
            if max_idx < 0:
                rows.append([])
            else:
                rows.append([values.get(i, "") for i in range(max_idx + 1)])
    if not rows:
        raise AuditError(f"{file_path} has no rows.", hint="The first row should be a header.")
    width = max(len(r) for r in rows)
    padded = [r + [""] * (width - len(r)) for r in rows]
    header = [cell.strip() or f"column_{i+1}" for i, cell in enumerate(padded[0])]
    body = [row[: len(header)] for row in padded[1:]]
    return header, body


def _open_xlsx(file_path: Path) -> zipfile.ZipFile:
    if not file_path.exists():
        raise AuditError(f"file not found: {file_path}", hint="Pass an .xlsx workbook.")
    try:
        return zipfile.ZipFile(file_path)
    except zipfile.BadZipFile as exc:
        raise AuditError(
            f"{file_path} is not a readable .xlsx file.",
            hint="Export the sheet as CSV and rerun `integrity-audit sheets`.",
        ) from exc


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    try:
        root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    strings = []
    for item in root.findall("m:si", NS):
        texts = [node.text or "" for node in item.findall(".//m:t", NS)]
        strings.append("".join(texts))
    return strings


def _sheet_names(archive: zipfile.ZipFile) -> list[str]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    sheets = workbook.findall("m:sheets/m:sheet", NS)
    if not sheets:
        raise AuditError("workbook has no sheets.", hint="Export a sheet as CSV.")
    return [sheet.get("name") or f"sheet_{index}" for index, sheet in enumerate(sheets, start=1)]


def _sheet_path(archive: zipfile.ZipFile, sheet: str | None) -> str:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    sheets = workbook.findall("m:sheets/m:sheet", NS)
    if not sheets:
        raise AuditError("workbook has no sheets.", hint="Export a sheet as CSV.")
    chosen = sheets[0]
    if sheet:
        match = next((s for s in sheets if (s.get("name") or "") == sheet), None)
        if match is None:
            names = ", ".join(s.get("name") or "?" for s in sheets)
            raise AuditError(
                f"sheet {sheet!r} not found.",
                hint=f"Available sheets: {names}",
            )
        chosen = match
    rel_id = chosen.get(OFFICE_REL)
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    for rel in rels:
        if rel.get("Id") == rel_id:
            target = rel.get("Target") or ""
            if target.startswith("/"):
                return target.lstrip("/")
            return "xl/" + target.lstrip("/")
    return "xl/worksheets/sheet1.xml"


def _cell_value(cell: ET.Element, shared: list[str]) -> str:
    cell_type = cell.get("t")
    if cell_type == "inlineStr":
        texts = [node.text or "" for node in cell.findall(".//m:t", NS)]
        return "".join(texts)
    value_node = cell.find("m:v", NS)
    if value_node is None or value_node.text is None:
        return ""
    raw = value_node.text
    if cell_type == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError):
            return raw
    return raw


def _col_index(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha())
    if not letters:
        return 0
    index = 0
    for ch in letters:
        index = index * 26 + (ord(ch.upper()) - 64)
    return index - 1
