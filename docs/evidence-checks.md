# Run six evidence checks

Install the checkout with `python3 -m pip install -e .` in a virtual environment. Run commands at the repository root. All inputs below are synthetic. No remote lookups, external models, databases or image tools run. Keep real records in the ignored audit-output directory. A local folder can still be shared by your sync service.

Each example doubles as an input template. Copy it and replace the fictional rows with reviewed data. These commands take normalized JSON. Prepare bibliographies, registry snapshots and image crops separately. The checks cannot extract or verify original source material. Each input needs a nonempty rows array with a unique string id per row. Keep a separate key to the original passage or file. Output goes to standard output with totals, counts by status and per-row details. Redirect to a new file to save the report. Never overwrite your input.

A successful command can include review flags and gaps. Invalid input or missing image opt-in exits with an error. Record the input version and the command alongside results. Resolve flags manually before transferring them to [evidence cards](../templates/evidence-card.md).

### [bibliography-integrity](../skills/bibliography-integrity/SKILL.md)

Compare cited metadata with a candidate publication record. [Example input](../examples/evidence/references.json)

```bash
integrity-audit review references examples/evidence/references.json
```

One matching pair aligns. A different year needs review. A missing candidate stays open.

### [notice-reconciliation](../skills/notice-reconciliation/SKILL.md)

Match a bibliography against a local notice ledger. [Example input](../examples/evidence/notices.json)

```bash
integrity-audit review notices examples/evidence/notices.json
```

The target and notice receive distinct roles. Conflicting IDs require review. An absent ID stays open.

### [search-coverage](../skills/search-coverage/SKILL.md)

Check a literature search for skipped pages and duplicate IDs. [Example input](../examples/evidence/coverage.json)

```bash
integrity-audit review coverage examples/evidence/coverage.json
```

A complete chain reconciles. A repeated ID and an unfinished cursor remain gaps. Missing provenance stays open.

### [binary-summary-check](../skills/binary-summary-check/SKILL.md)

Check a binary mean and sample SD against the same integer count. [Example input](../examples/evidence/binary.json)

```bash
integrity-audit review binary examples/evidence/binary.json
```

Two successes out of ten are compatible with 0.20 and 0.42. An SD of 0.30 needs review. Missing SD is a gap. Adjusted data are excluded.

### [panel-reuse-review](../skills/panel-reuse-review/SKILL.md)

Compare two approved grayscale panels under rotations and reflection. [Example input](../examples/evidence/panels.json)

```bash
integrity-audit review panels examples/evidence/panels.json --allow-images
```

A quarter-turn matches. The same pixels labeled as a shared control require a separate review. A changed pixel has no exact match. Missing input stays open.

### [trial-outcome-history](../skills/trial-outcome-history/SKILL.md)

Compare two dated versions of a trial’s outcome list. [Example input](../examples/evidence/trials.json)

```bash
integrity-audit review trials examples/evidence/trials.json
```

An unchanged pair stays unchanged. A promotion and time change appear independently. A wording edit affects only the measure. A missing version stays open.

## Field guide

| Command | Required preparation | Reading a result |
| --- | --- | --- |
| references | Put cited and record objects on each row. Use strings for title, first_author, venue, year and identifiers doi or pmid. Normalize name style and journal abbreviations first. | Compares case and whitespace normalized fields and at least one shared identifier. Unpaired IDs are listed. A different year can be a version difference. Alignment only concerns compared fields. |
| notices | Add an events array at the document root. Give each event a stable event ID, source, kind, target object and optional notice object. Use doi and/or pmid fields for each object and reference row. Omit unknown IDs. | Repeated identical events count once per row. Different identifier hit sets trigger conflict. This reports matching history, never current status. Read the issuer and check reinstatements. A missing match is limited to the supplied index. |
| coverage | Supply source, query, retrieved, expected distinct count and ordered pages. Use start for the first cursor. Each page needs cursor, next, Boolean ok and string ids. Only a confirmed end has null next. | A failed page, duplicate, cursor break or count mismatch leaves a gap. A reconciled search can still miss relevant studies. |
| binary | Use model unweighted-binary-sample only for unweighted 0/1 observations, integer n of at least two, mean and sample sd as printed decimal strings between zero and one, up to 12 decimal places. | For k successes the mean is k/n and sample variance is k(n−k)/(n(n−1)). The checker tests both rounding intervals using exact fractions and includes both boundaries. Example counts demonstrate feasibility only. |
| panels | With approval, supply a and b as rectangular arrays of 8-bit grayscale integers. Set shared_control to true for a documented control. | Exact equality after clockwise quarter turns and optional horizontal reflection. Uniform grids are gaps. A pixel difference can hide a real match. Inspect originals and have a second reviewer assess the pair. |
| trials | Provide before and after objects with the same trial ID, increasing ISO calendar dates and outcomes arrays. Give every outcome a human-matched key, role (primary, secondary or other), measure and time_frame. | A changed key appears as removal and addition. Incomplete or repeated keys leave a gap. Only compare complete snapshots. Verify wording, dates and amendment history before drawing conclusions. |

## Check the checks

Run `python3 -m unittest tests.test_evidence -v` for focused regression tests. They exercise all six commands and compare binary results to direct enumeration. These tests assess implementation behavior on controlled examples. Sensitivity and specificity on real investigations remain unknown. Use [audit calibration](../skills/audit-calibration/SKILL.md) before reporting accuracy.

[Method credits](method-credits.md) · [Full skill catalog](../README.md#skills)
