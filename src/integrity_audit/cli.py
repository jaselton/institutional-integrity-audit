"""Command-line interface for the integrity-audit helper."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from integrity_audit import __version__
from integrity_audit.chart import render_chart_file
from integrity_audit.demo import run_demo
from integrity_audit.errors import AuditError
from integrity_audit.grants import lookup_grants
from integrity_audit.hygiene import check_works, format_flags
from integrity_audit.io_util import load_notice_inputs, read_json, write_json, write_text
from integrity_audit.notices import check_notices
from integrity_audit.openalex import list_works, resolve_author, resolve_institution
from integrity_audit.review import CHECKS, review
from integrity_audit.rng import screen, verify_recipe
from integrity_audit.sheets import check_spreadsheet, load_table
from integrity_audit.stats import compare_sample_counts, recompute_from_table


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except AuditError as exc:
        print(exc.format(), file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="integrity-audit",
        description=(
            "Mechanical helpers for a public-source research-integrity audit. "
            "The CLI does not grade findings or publish results."
        ),
        epilog=(
            "Examples:\n"
            "  integrity-audit demo\n"
            "  integrity-audit sheets examples/example-university/data/offset_scale.csv\n"
            "  integrity-audit notices --dois-file examples/example-university/papers.json\n"
            "Set INTEGRITY_AUDIT_MAILTO to a contact email for polite API pools."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"integrity-audit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Run the offline fictional Example University demo.")
    demo.add_argument("--out", default=None, help="Directory for demo output (default: ./audit-output/demo).")
    demo.add_argument("--json", action="store_true", help="Print the machine-readable JSON summary.")
    demo.set_defaults(func=cmd_demo)

    resolve = sub.add_parser("resolve", help="Resolve an institution or author in OpenAlex.")
    resolve_sub = resolve.add_subparsers(dest="kind", required=True)
    inst = resolve_sub.add_parser("institution", help="Search OpenAlex institutions by name.")
    inst.add_argument("name")
    _add_common_network(inst)
    inst.add_argument("--limit", type=int, default=5)
    inst.set_defaults(func=cmd_resolve_institution)
    author = resolve_sub.add_parser("author", help="Search OpenAlex authors by name.")
    author.add_argument("name")
    author.add_argument("--institution", help="OpenAlex institution ID, such as I123.")
    _add_common_network(author)
    author.add_argument("--limit", type=int, default=5)
    author.set_defaults(func=cmd_resolve_author)

    works = sub.add_parser("works", help="List OpenAlex works for an author or institution.")
    group = works.add_mutually_exclusive_group(required=True)
    group.add_argument("--author", help="OpenAlex author ID, such as A123.")
    group.add_argument("--institution", help="OpenAlex institution ID, such as I123.")
    works.add_argument("--year-from", type=int)
    works.add_argument("--year-to", type=int)
    works.add_argument("--max-works", type=int)
    _add_common_network(works)
    works.set_defaults(func=cmd_works)

    notices = sub.add_parser("notices", help="Check DOIs for retractions and corrections.")
    notices.add_argument("--doi", action="append", default=[], help="DOI to check. Repeatable.")
    notices.add_argument("--dois-file", help="JSON works file, JSON DOI list, or one DOI per line.")
    _add_common_network(notices)
    notices.set_defaults(func=cmd_notices)

    grants = sub.add_parser("grants", help="Look up NSF and NIH awards by investigator name.")
    grants.add_argument("--pi", required=True, help="Investigator name.")
    grants.add_argument("--org", help="Optional organization name to narrow the search.")
    grants.add_argument("--source", choices=["nsf", "nih", "both"], default="both")
    grants.add_argument("--max-records", type=int, default=200)
    _add_common_network(grants)
    grants.set_defaults(func=cmd_grants)

    sheets = sub.add_parser(
        "sheets",
        help=(
            "Check a spreadsheet for numeric anomalies, including midpoint replicates "
            "and leftover formulas. Workbooks are checked on every sheet unless --sheet is set."
        ),
    )
    sheets.add_argument("path")
    sheets.add_argument("--sheet", help="Check only this worksheet in an .xlsx file. Default: every sheet.")
    sheets.add_argument("--out", help="Write JSON to this path instead of stdout.")
    sheets.set_defaults(func=cmd_sheets)

    stats = sub.add_parser("stats", help="Recompute a Welch t-test from a table.")
    stats.add_argument("path")
    stats.add_argument("--group-col", required=True)
    stats.add_argument("--value-col", required=True)
    stats.add_argument("--group-a", required=True)
    stats.add_argument("--group-b", required=True)
    stats.add_argument("--exclude-rows", default="", help="Comma-separated spreadsheet row numbers to drop.")
    stats.add_argument("--reported-p", type=float)
    stats.add_argument("--sheet")
    stats.add_argument("--out")
    stats.set_defaults(func=cmd_stats)

    samples = sub.add_parser("samples", help="Compare a stated sample count with plotted points.")
    samples.add_argument("--stated", type=int, required=True)
    samples.add_argument("--plotted", type=int, required=True)
    samples.add_argument("--excluded", type=int, default=0)
    samples.add_argument("--exclusion-explained", action="store_true")
    samples.add_argument("--out")
    samples.set_defaults(func=cmd_samples)

    hygiene = sub.add_parser("hygiene", help="Run data-hygiene checks on a works list.")
    hygiene.add_argument("--works", required=True, help="JSON works file.")
    hygiene.add_argument("--year-from", type=int)
    hygiene.add_argument("--year-to", type=int)
    hygiene.add_argument("--source", default="works")
    hygiene.add_argument("--out", help="Write the text flags file here.")
    hygiene.set_defaults(func=cmd_hygiene)

    rng = sub.add_parser("rng", help="Screen a file or folder with upstream rngdetect.")
    rng.add_argument("path")
    rng.add_argument("--out", help="rngdetect output directory.")
    rng.add_argument("--margin-bits", default="auto")
    rng.add_argument("--timeout", type=int, default=600)
    rng.set_defaults(func=cmd_rng)

    recipe = sub.add_parser("rng-recipe", help="Regenerate a documented RNG recipe and compare values.")
    recipe.add_argument("path", help="CSV with a reported_value column, or a JSON list of numbers.")
    recipe.add_argument("--generator", default="python")
    recipe.add_argument("--seed", type=int, required=True)
    recipe.add_argument("--loc", type=float, default=0.0)
    recipe.add_argument("--scale", type=float, default=1.0)
    recipe.add_argument("--decimals", type=int)
    recipe.add_argument("--column", default="reported_value")
    recipe.add_argument("--out")
    recipe.set_defaults(func=cmd_rng_recipe)

    chart = sub.add_parser("chart", help="Render a counts-only summary chart as SVG.")
    chart.add_argument("spec", help="JSON chart spec.")
    chart.add_argument("--out", required=True, help="Output SVG path.")
    chart.set_defaults(func=cmd_chart)

    local = sub.add_parser("review", help="Run one offline evidence check on a JSON file.")
    local.add_argument("check", choices=sorted(CHECKS))
    local.add_argument("file")
    local.add_argument("--allow-images", action="store_true", help="Enable panel comparison.")
    local.set_defaults(func=cmd_review)
    auto = sub.add_parser("investigate", help="Screen a DOI, researcher or local paper/data file.")
    auto.add_argument("query", nargs="?", default="", help="DOI or published name")
    auto.add_argument("--file", help="Local PDF, XLSX, XLSM, CSV or TSV")
    auto.add_argument("--author-id", help="Select an OpenAlex profile returned by a name search")
    auto.add_argument("--online", action="store_true", help="Send file DOI candidates to public indexes")
    auto.add_argument("--grants", action="store_true", help="Include NIH and NSF name searches")
    auto.add_argument("--allow-images", action="store_true", help="Compare embedded PDF images")
    auto.set_defaults(func=cmd_investigate)
    app = sub.add_parser("app", help="Open the local investigation page.")
    app.add_argument("--no-browser", action="store_true")
    app.set_defaults(func=cmd_app)
    return parser


def cmd_app(args: argparse.Namespace) -> int:
    from .local_app import serve
    serve(not args.no_browser)
    return 0


def cmd_investigate(args: argparse.Namespace) -> int:
    from .intake import investigate
    report = investigate(args.query, path=args.file, author_id=args.author_id, grants=args.grants,
                         images=args.allow_images, online=args.online)
    write_json(None, report)
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    try:
        data = read_json(args.file)
    except (OSError, UnicodeError) as exc:
        raise AuditError(f"Cannot read input file: {exc}") from exc
    write_json(None, review(args.check, data, images=args.allow_images))
    return 0


def _add_common_network(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--mailto", help="Contact email for OpenAlex/Crossref polite pools.")
    parser.add_argument("--out", help="Write JSON to this path instead of stdout.")
    parser.add_argument("--quiet", action="store_true", help="Hide progress messages.")


def cmd_demo(args: argparse.Namespace) -> int:
    run_demo(args.out, as_json=args.json)
    return 0


def cmd_resolve_institution(args: argparse.Namespace) -> int:
    result = resolve_institution(args.name, mailto=args.mailto, limit=args.limit)
    write_json(args.out, result)
    return 0


def cmd_resolve_author(args: argparse.Namespace) -> int:
    result = resolve_author(
        args.name,
        institution_id=args.institution,
        mailto=args.mailto,
        limit=args.limit,
    )
    write_json(args.out, result)
    return 0


def cmd_works(args: argparse.Namespace) -> int:
    result = list_works(
        author_id=args.author,
        institution_id=args.institution,
        year_from=args.year_from,
        year_to=args.year_to,
        mailto=args.mailto,
        max_works=args.max_works,
        quiet=args.quiet,
    )
    write_json(args.out, result)
    return 0


def cmd_notices(args: argparse.Namespace) -> int:
    dois = list(args.doi)
    no_doi: list = []
    if args.dois_file:
        loaded = load_notice_inputs(args.dois_file)
        dois.extend(loaded["dois"])
        no_doi.extend(loaded["no_doi"])
    if not dois and not no_doi:
        raise AuditError(
            "notices needs --doi or --dois-file.",
            hint="Pass a DOI, or the papers JSON from the audit folder.",
        )
    result = check_notices(dois, mailto=args.mailto, quiet=args.quiet, no_doi=no_doi)
    write_json(args.out, result)
    if result.get("unresolved_dois"):
        print(
            "Unresolved DOI lookups (failed, not missing): "
            + ", ".join(result["unresolved_dois"]),
            file=sys.stderr,
        )
    return 0


def cmd_grants(args: argparse.Namespace) -> int:
    sources = ("nsf", "nih") if args.source == "both" else (args.source,)
    result = lookup_grants(
        args.pi,
        organization=args.org,
        sources=sources,
        mailto=args.mailto,
        quiet=args.quiet,
        max_records=args.max_records,
    )
    write_json(args.out, result)
    return 0


def cmd_sheets(args: argparse.Namespace) -> int:
    write_json(args.out, check_spreadsheet(args.path, sheet=args.sheet))
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    exclude = [int(part) for part in args.exclude_rows.split(",") if part.strip()]
    result = recompute_from_table(
        args.path,
        group_col=args.group_col,
        value_col=args.value_col,
        group_a=args.group_a,
        group_b=args.group_b,
        exclude_rows=exclude,
        reported_p=args.reported_p,
        sheet=args.sheet,
    )
    write_json(args.out, result)
    return 0


def cmd_samples(args: argparse.Namespace) -> int:
    result = compare_sample_counts(
        stated=args.stated,
        plotted=args.plotted,
        excluded=args.excluded,
        exclusion_explained=args.exclusion_explained,
    )
    write_json(args.out, result)
    return 0


def cmd_hygiene(args: argparse.Namespace) -> int:
    data = read_json(args.works)
    works = data["works"] if isinstance(data, dict) and "works" in data else data
    if not isinstance(works, list):
        raise AuditError("works file must be a list or an object with a works list.")
    result = check_works(
        works,
        year_from=args.year_from,
        year_to=args.year_to,
        source=args.source,
    )
    text = format_flags(result)
    if args.out:
        write_text(args.out, text)
        write_json(str(args.out) + ".json" if not str(args.out).endswith(".json") else args.out, result)
    else:
        print(text, end="")
    return 0


def cmd_rng(args: argparse.Namespace) -> int:
    result = screen(
        args.path,
        out_dir=args.out,
        margin_bits=args.margin_bits,
        timeout_seconds=args.timeout,
    )
    print(json.dumps({k: v for k, v in result.items() if k not in {"stdout", "stderr"}}, indent=2))
    if result.get("stdout"):
        print(result["stdout"], end="")
    return 0


def cmd_rng_recipe(args: argparse.Namespace) -> int:
    values = _load_recipe_values(args.path, args.column)
    result = verify_recipe(
        values,
        generator=args.generator,
        seed=args.seed,
        loc=args.loc,
        scale=args.scale,
        decimals=args.decimals,
    )
    write_json(args.out, result)
    return 0


def cmd_chart(args: argparse.Namespace) -> int:
    path = render_chart_file(args.spec, args.out)
    print(path)
    return 0


def _load_recipe_values(path: str, column: str) -> list[float]:
    if path.endswith(".json"):
        data = read_json(path)
        if isinstance(data, list):
            return [float(item) for item in data]
        raise AuditError("JSON recipe input must be a list of numbers.")
    header, rows = load_table(path)
    if column not in header:
        raise AuditError(
            f"column {column!r} not found.",
            hint=f"Available columns: {', '.join(header)}",
        )
    index = header.index(column)
    return [float(row[index]) for row in rows]


if __name__ == "__main__":
    raise SystemExit(main())
