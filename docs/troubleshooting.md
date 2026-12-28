# Troubleshooting

## `integrity-audit: command not found`
Activate the virtual environment first: `source .venv/bin/activate`. Then run `python3 -m integrity_audit --help` if the script is still not on PATH.

## HTTP 429 or a daily budget error
Set `INTEGRITY_AUDIT_MAILTO` to a contact email and retry. For OpenAlex, a free `OPENALEX_API_KEY` raises the budget. Wait if the API asked you to back off.

## OpenAlex asks for a key while paging
Unauthenticated paging stops at 10,000 works. Narrow the year range, or set `OPENALEX_API_KEY`.

## A name matches several people
Do not pick the first hit. Confirm ORCID or affiliation. If you cannot match the person confidently, list them as unmatched.

## `rngdetect is not installed`
Install the upstream tool from https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector. This repository does not vendor it. The offline demo uses `integrity-audit rng-recipe` and does not need rngdetect.

## Spreadsheet flags on a benign file
Recompute the flag from the original file. Column names such as `replicate_1` are measurements, not sample counts. Drop a candidate that is benign, disclosed, or not reproduced. A labeled mean column, ordinary `AVERAGE` or `STDEV` formulas, and coarse integers that land on a midpoint by chance are not kept as findings.

## Notices command finds nothing for a fictional DOI
The Example University DOIs are synthetic. Live Crossref and OpenAlex lookups will not find them. Use the command on real public DOIs when you run an actual audit, and still read the notice text.

## Notices reports unresolved DOIs
A rate-limit or other lookup error is a failed lookup, not a missing record. The JSON lists those DOIs under `unresolved_dois` and `lookup_failed`. Retry them. Papers with no DOI are counted under `no_doi`. DOIs that Crossref does not hold are counted under `not_in_crossref`, and those registered with another agency are counted under `outside_crossref`. Agency lookups are cached by DOI prefix. A 404 from the agency endpoint is not retried. If the agency lookup fails, `agency_lookup_failed` is set.

## Workbook checks only one sheet
`integrity-audit sheets workbook.xlsx` checks every worksheet, including horizontal runs, row 1, hidden sheets, hidden rows and hidden columns. It reports identical value blocks with real cell references and nearby labels, midpoint-replicate patterns, and leftover formulas. Empty sheets and chart sheets are skipped and listed. Pass `--sheet Name` only when you want one worksheet.

## Demo cannot find `examples/example-university`
Run the demo from a clone of this repository, or pass `--out` after installing the package from that clone.
