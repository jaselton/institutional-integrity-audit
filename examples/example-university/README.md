# Example University worked example

**FICTIONAL EXAMPLE DATA.** Example University, the Department of Coastal Ecology, Lumen Harbor, Nessa Quill, Ivo Pinemark, and every DOI, grant, table, card, chart, grant deep-dive summary, and records-request draft here are invented for this repository. No records request was sent.

## What the example shows
1. A confirmed department scope in `scope.json`.
2. A synthetic paper list and grant list.
3. Source-data tables with planted patterns:
   - `data/offset_scale.csv`: treated series = control × 0.2 − 0.10
   - `data/copied_segment.csv`: hours 17–24 copy hours 1–8
   - `data/decimal_endings.csv`: identical decimal endings shifted by 100
   - `data/rng_series.csv`: values from Python `random.seed(123)`
   - `data/assay_points.csv`: two omitted treated points change a recomputed p-value
   - `data/benign_replicates.csv`: ordinary independent replicates that the CLI does not flag
4. Evidence cards for Strong, Moderate, Weak, and Drop, including a separate card for the sample-count and p-value example.
5. A sample report and summary chart.
6. A fictional grant deep-dive summary in `grant-deep-dive-summary.md`.
7. A fictional records-request email draft in `records-request-draft.md`, marked DRAFT - NOT SENT.

## Run

```bash
integrity-audit demo --out audit-output/demo
integrity-audit sheets examples/example-university/data/offset_scale.csv
integrity-audit stats examples/example-university/data/assay_points.csv --group-col group --value-col value --group-a control --group-b treated --exclude-rows 24,25 --reported-p 0.031
```

The demo is offline. Live `resolve`, `works`, `notices`, and `grants` commands need the network and will not find these fictional DOIs.
