"""Offline demo on the fictional Harborview example data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from integrity_audit.chart import render_chart_file
from integrity_audit.errors import AuditError
from integrity_audit.hygiene import check_works, format_flags
from integrity_audit.io_util import read_json, write_json, write_text
from integrity_audit.rng import verify_recipe
from integrity_audit.sheets import check_spreadsheet
from integrity_audit.stats import compare_sample_counts, recompute_from_table


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        candidate = parent / "examples" / "harborview"
        if candidate.is_dir():
            return parent
    cwd = Path.cwd()
    if (cwd / "examples" / "harborview").is_dir():
        return cwd
    raise AuditError(
        "could not find examples/harborview.",
        hint="Run `integrity-audit demo` from a clone of this repository.",
    )


def run_demo(out_dir: str | Path | None = None) -> dict[str, Any]:
    root = repo_root()
    example = root / "examples" / "harborview"
    output = Path(out_dir) if out_dir else Path.cwd() / "audit-output" / "demo"
    output.mkdir(parents=True, exist_ok=True)

    papers = read_json(example / "papers.json")
    works = papers["works"] if isinstance(papers, dict) else papers
    hygiene = check_works(works, year_from=2018, year_to=2024, source="harborview-papers")
    write_text(output / "hygiene.txt", format_flags(hygiene))
    write_json(output / "hygiene.json", hygiene)

    sheet_results = {}
    for csv_path in sorted((example / "data").glob("*.csv")):
        result = check_spreadsheet(csv_path)
        sheet_results[csv_path.name] = result
        write_json(output / f"sheets-{csv_path.stem}.json", result)

    stats = recompute_from_table(
        example / "data" / "assay_points.csv",
        group_col="group",
        value_col="value",
        group_a="control",
        group_b="treated",
        exclude_rows=[24, 25],
        reported_p=0.031,
    )
    write_json(output / "stats.json", stats)

    samples = compare_sample_counts(stated=12, plotted=10, excluded=2, exclusion_explained=False)
    write_json(output / "samples.json", samples)

    rng_values = _read_numeric_column(example / "data" / "rng_series.csv", "reported_value")
    recipe = verify_recipe(
        rng_values,
        generator="python",
        seed=123,
        loc=10.0,
        scale=2.0,
        decimals=4,
    )
    write_json(output / "rng-recipe.json", recipe)

    chart_path = render_chart_file(example / "chart-spec.json", output / "summary-chart.svg")

    summary = {
        "label": "FICTIONAL EXAMPLE DATA — Harborview Polytechnic Institute",
        "output_dir": str(output),
        "hygiene_alerts": len([f for f in hygiene["flags"] if f.get("alert")]),
        "sheet_flags": {name: result["flag_count"] for name, result in sheet_results.items()},
        "stats_p_all": stats["all_points"]["p_value"],
        "stats_p_after_exclusions": stats["after_exclusions"]["p_value"],
        "sample_count_flag": samples["flag"],
        "rng_recipe_matches": recipe["matching_points"],
        "chart": str(chart_path),
        "note": "This demo uses only synthetic files shipped in examples/harborview. It does not call the network.",
    }
    write_json(output / "demo-summary.json", summary)
    print(json.dumps(summary, indent=2))
    return summary


def _read_numeric_column(path: Path, column: str) -> list[float]:
    from integrity_audit.sheets import load_table

    header, rows = load_table(path)
    if column not in header:
        raise AuditError(f"column {column!r} not found in {path}")
    index = header.index(column)
    values = []
    for row in rows:
        values.append(float(row[index]))
    return values
