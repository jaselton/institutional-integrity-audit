# Data hygiene checks

Run these on every pull. Put the results in a flags file and a "Data notes" footer.

## Staleness
- If a source's newest record is older than twice its normal cadence, flag it.
- Check the age of file-based sources the same way.

## Gaps
- Check every expected period has rows. Leave missing periods blank, not zero, unless zero is confirmed.
- Row counts exactly at a limit (100, 200, 500, 1000) usually mean missed data. Follow cursors until they're empty.
- Flag partial history when a source starts after the window start.

## Duplicates
- Dedupe by stable id first, across pages and sources.
- Flag same-key repeats for review rather than dropping them silently.
- For documents with updates, keep one record per document, using the latest version.

## Sanity
- Check that values are in range and that the sum of segments equals the total.
- Count pending or provisional rows and footnote them.

## Output format
`[source] check: result (threshold) -> action`
List alerts first. Number only the items that need a human decision.

```bash
integrity-audit hygiene --works examples/example-university/papers.json --year-from 2018 --year-to 2024 --source example-university-papers
```
