# Troubleshooting

## `integrity-audit: command not found`
The package installed a script outside your PATH. Run `python3 -m integrity_audit --help`, or add the install location to PATH. A user install often lands in `~/.local/bin`.

## HTTP 429 or a daily budget error
Set `INTEGRITY_AUDIT_MAILTO` to a contact email and retry. For OpenAlex, a free `OPENALEX_API_KEY` raises the budget. Wait if the API asked you to back off.

## OpenAlex asks for a key while paging
Unauthenticated paging stops at 10,000 works. Narrow the year range, or set `OPENALEX_API_KEY`.

## A name matches several people
Do not pick the first hit. Confirm ORCID or affiliation. If you cannot match the person confidently, list them as unmatched.

## `rngdetect is not installed`
Install the upstream tool from https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector. This repository does not vendor it. The offline demo uses `integrity-audit rng-recipe` and does not need rngdetect.

## Spreadsheet flags on a benign file
Recompute the flag from the original file. Column names such as `replicate_1` are measurements, not sample counts. Drop a candidate that is benign, disclosed, or not reproduced.

## Notices command finds nothing for a fictional DOI
The Harborview DOIs are synthetic. Live Crossref and OpenAlex lookups will not find them. Use the command on real public DOIs when you run an actual audit, and still read the notice text.

## Demo cannot find `examples/harborview`
Run the demo from a clone of this repository, or pass `--out` after installing the package from that clone.
