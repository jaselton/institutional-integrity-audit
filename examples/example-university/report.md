# Integrity audit report

**FICTIONAL EXAMPLE DATA.** This report describes a synthetic Example University exercise. It is not a real audit.

Private working report. Nothing in this file is posted, filed, or sent without the owner's approval.

## Headline
Four fictional papers keep a numeric anomaly after review; one candidate is dropped as benign.

## Scope
- Kind: department
- Institution: Example University
- Department: Department of Coastal Ecology
- Years: 2018–2024
- Grants included: yes
- Image checks: off

## Coverage

| Item | Count |
| --- | --- |
| People in scope | 3 |
| People unmatched | 0 |
| Papers found | 7 unique DOIs |
| Papers with usable data | 6 |
| Papers checked | 6 |
| Sources unavailable | 0 in this offline fictional example |
| What remains | Image checks were not run. The theory note has no measurements. |

## Summary chart
See `summary-chart.svg`. Counts only.

## Breakdown by department
Only one department is in this example.

## Known public notices
The synthetic DOIs are not in Crossref or OpenAlex. In a real audit, read each notice text and keep honest-error retractions separate from image or data problems.

## Grants
- HV-2019-014 linked to two fictional papers. Whole-award amount 240,000.
- HV-TRAIN-003 is a training-center award and is a weak link.

## Kept findings
1. Strong: offset and scaled copy in `offset_scale.csv`
2. Moderate: copied segment in `copied_segment.csv`
3. Weak: seeded RNG match in `rng_series.csv` with unresolved disclosure
4. Weak: unexplained sample exclusions that change a recomputed p-value in `assay_points.csv`

## Dropped candidates
- `benign_replicates.csv`: independent replicates, no CLI flags

## Data notes
1. [example-university-papers] duplicates: 1 DOI(s) repeat (one record per DOI) -> flag same-key repeats for review rather than dropping them silently
2. [example-university-papers] missing_years: 1 work(s) have no publication year (year present) -> look up the year from Crossref or OpenAlex before filtering
3. [example-university-papers] gaps: no rows for year(s) 2018 (every expected year has rows or a confirmed zero) -> leave missing periods blank, not zero, unless zero is confirmed
4. [example-university-papers] partial_history: source starts in 2019, after window start 2018 (coverage from the window start) -> flag partial history

## Definitions and gaps
- Kept finding: a candidate that was recomputed and graded Strong, Moderate, or Weak.
- 2018 is blank, not zero.
- Image checks were not tracked.

## Limitations
- Public sources only.
- A miss is not proof that the data are clean.
- Digitized plot values are approximate.
- Image checks, if run, produce many false alarms.

## Refreshed
- Time: 2026-12-27 22:30
- Time zone: UTC
