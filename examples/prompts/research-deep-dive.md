# Single-paper deep dive

Replace the fictional DOI before using this on a real public paper. Verify bibliographic details on Crossref or OpenAlex.

## Prompt

```
Run a research deep dive on the paper with DOI 10.5555/example.university.fictional.001.
Use the research-deep-dive skill in this repository.
Read the full paper and supplements. Check public notices with integrity-audit notices.
Screen source data with integrity-audit sheets, samples, stats, and rng.
If the source data is a workbook, check every sheet, including hidden sheets, rows and columns, midpoint replicates, leftover formulas, and identical value blocks across sheets.
If a chart has no source data, compare plotted traces as described in docs/chart-traces.md.
Treat a failed notice lookup as unresolved, not as a missing record.
Recompute every flag from the original file. Write an evidence card for each kept finding.
Do not claim intent or responsibility unless a public source does.
Keep image checks off unless I ask.
If an open question needs unpublished records, draft a records request only. Do not send anything until I approve the exact text, recipient and fees.
```

## Commands

```bash
integrity-audit notices --doi 10.5555/example.university.fictional.001
integrity-audit sheets examples/example-university/data/offset_scale.csv
integrity-audit samples --stated 12 --plotted 10 --excluded 2
integrity-audit stats examples/example-university/data/assay_points.csv --group-col group --value-col value --group-a control --group-b treated --exclude-rows 24,25 --reported-p 0.031
integrity-audit rng-recipe examples/example-university/data/rng_series.csv --generator python --seed 123 --loc 10 --scale 2 --decimals 4
```

The Example University DOI is fictional. A live lookup will not find a real paper or notice for it. Use a real public DOI when you review an actual paper.
