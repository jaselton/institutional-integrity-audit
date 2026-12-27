"""Read and write JSON, CSV, and DOI lists."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterable

from integrity_audit.errors import AuditError
from integrity_audit.ids import normalize_doi


def read_json(path: str | Path) -> Any:
    file_path = Path(path)
    if not file_path.exists():
        raise AuditError(
            f"file not found: {file_path}",
            hint="Check the path, or run the command from the repository root.",
        )
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuditError(
            f"{file_path} is not valid JSON ({exc.msg} at line {exc.lineno}).",
            hint="Fix the file or pass a different --works / --dois-file path.",
        ) from exc


def write_json(path: str | Path | None, data: Any) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path is None:
        print(text, end="")
        return
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def write_text(path: str | Path, text: str) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def load_notice_inputs(path: str | Path) -> dict[str, Any]:
    """Return DOIs plus papers that have no DOI, for notice lookups."""
    file_path = Path(path)
    if not file_path.exists():
        raise AuditError(
            f"file not found: {file_path}",
            hint="Pass a papers JSON file, a JSON DOI list, or a text file with one DOI per line.",
        )
    text = file_path.read_text(encoding="utf-8")
    no_doi: list[dict[str, Any]] = []
    if file_path.suffix.lower() == ".json":
        data = read_json(file_path)
        dois, no_doi = _notice_records_from_json(data, file_path)
    else:
        dois = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            doi = normalize_doi(stripped.split(",")[0])
            if doi:
                dois.append(doi)
            else:
                no_doi.append({"raw": stripped, "reason": "no DOI"})
        dois = _unique(dois)
    if not dois and not no_doi:
        raise AuditError(
            f"no DOIs found in {file_path}",
            hint="Use one DOI per line, or a works JSON file with a doi field.",
        )
    return {"dois": dois, "no_doi": no_doi}


def load_dois(path: str | Path) -> list[str]:
    file_path = Path(path)
    if not file_path.exists():
        raise AuditError(
            f"file not found: {file_path}",
            hint="Pass a JSON works file, a JSON list of DOIs, or a text file with one DOI per line.",
        )
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        data = read_json(file_path)
        return _dois_from_json(data, file_path)
    dois: list[str] = []
    for line in file_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        doi = normalize_doi(stripped.split(",")[0])
        if doi:
            dois.append(doi)
    if not dois:
        raise AuditError(
            f"no DOIs found in {file_path}",
            hint="Use one DOI per line, or a works JSON file with a doi field.",
        )
    return _unique(dois)


def _notice_records_from_json(data: Any, file_path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    records: Iterable[Any]
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        if isinstance(data.get("works"), list):
            records = data["works"]
        elif isinstance(data.get("dois"), list):
            records = data["dois"]
        elif isinstance(data.get("papers"), list):
            records = data["papers"]
        else:
            raise AuditError(
                f"{file_path} does not contain a works, papers, or dois list.",
                hint="Pass the JSON written by `integrity-audit works`, or a list of DOI strings.",
            )
    else:
        raise AuditError(
            f"{file_path} must be a JSON list or object.",
            hint="Pass a works file or a list of DOIs.",
        )

    dois: list[str] = []
    no_doi: list[dict[str, Any]] = []
    for item in records:
        if isinstance(item, str):
            doi = normalize_doi(item)
            if doi:
                dois.append(doi)
            else:
                no_doi.append({"raw": item, "reason": "no DOI"})
        elif isinstance(item, dict):
            doi = normalize_doi(str(item.get("doi") or item.get("DOI") or ""))
            if doi:
                dois.append(doi)
            else:
                no_doi.append(
                    {
                        "title": item.get("title"),
                        "raw": item.get("doi") or item.get("DOI"),
                        "reason": "no DOI",
                    }
                )
        else:
            no_doi.append({"raw": item, "reason": "no DOI"})
    return _unique(dois), no_doi


def _dois_from_json(data: Any, file_path: Path) -> list[str]:
    records: Iterable[Any]
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        if isinstance(data.get("works"), list):
            records = data["works"]
        elif isinstance(data.get("dois"), list):
            records = data["dois"]
        elif isinstance(data.get("papers"), list):
            records = data["papers"]
        else:
            raise AuditError(
                f"{file_path} does not contain a works, papers, or dois list.",
                hint="Pass the JSON written by `integrity-audit works`, or a list of DOI strings.",
            )
    else:
        raise AuditError(
            f"{file_path} must be a JSON list or object.",
            hint="Pass a works file or a list of DOIs.",
        )

    dois: list[str] = []
    for item in records:
        if isinstance(item, str):
            doi = normalize_doi(item)
        elif isinstance(item, dict):
            doi = normalize_doi(str(item.get("doi") or item.get("DOI") or ""))
        else:
            doi = None
        if doi:
            dois.append(doi)
    if not dois:
        raise AuditError(
            f"no DOIs found in {file_path}",
            hint="Each work needs a doi field, or the file should list DOI strings.",
        )
    return _unique(dois)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def read_csv_rows(path: str | Path) -> tuple[list[str], list[list[str]]]:
    file_path = Path(path)
    if not file_path.exists():
        raise AuditError(
            f"file not found: {file_path}",
            hint="Pass a CSV, TSV, or XLSX spreadsheet.",
        )
    delimiter = "\t" if file_path.suffix.lower() in {".tsv", ".tab"} else ","
    with file_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle, delimiter=delimiter)
        rows = [list(row) for row in reader]
    if not rows:
        raise AuditError(f"{file_path} is empty.", hint="The spreadsheet needs a header row.")
    header = [cell.strip() or f"column_{i+1}" for i, cell in enumerate(rows[0])]
    body = [row + [""] * (len(header) - len(row)) for row in rows[1:]]
    body = [row[: len(header)] for row in body]
    return header, body
