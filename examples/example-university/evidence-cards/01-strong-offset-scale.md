# Evidence card

**FICTIONAL EXAMPLE DATA**

## Headline
The treated current series is the control series multiplied by 0.2 and shifted by −0.10 across all 12 points.

## Identifiers
- DOI: 10.5555/example.university.fictional.002
- Journal and year: Example University Letters, 2020 (fictional; verified only against the synthetic paper list)
- Figure, table, or source-data location: Source data table `offset_scale.csv`, columns `control_current_ma` and `treated_current_ma`
- Author position of the person in scope: first author, Nessa Quill
- Citation count, if recorded: 7 (synthetic)

## Category
Offset and scaled copy

## Impact on the paper's conclusion
Changes outcome. The paper's main comparison is the treated versus control current curve. If the treated series is a transform of the control series, that comparison is not an independent measurement.

## What was found
Numeric anomaly. `integrity-audit sheets` reported that `treated_current_ma` equals `control_current_ma * 0.2 + -0.1` at every paired row.

## Exact transformation or reproduction recipe
`treated_current_ma = control_current_ma * 0.2 - 0.10`

## Matching points
- Number of matching points: 12
- Total points compared: 12

## Side-by-side evidence

| Location | Reported treated value | Control × 0.2 − 0.10 | Match |
| --- | --- | --- | --- |
| row 2 | -0.0200 | -0.0200 | yes |
| row 3 | -0.0080 | -0.0080 | yes |
| row 4 | -0.0060 | -0.0060 | yes |

## Possible benign explanations
A disclosed calibration transform could explain a scale and offset. The synthetic paper list does not disclose one. In a real audit, read the methods before keeping the card.

## Verification steps performed
- [x] Recomputed from the original file
- [x] Compared digit by digit or point by point
- [x] Read the paper for a disclosed or legitimate use
- [x] Checked bibliographic details on Crossref or OpenAlex
- [ ] Blind re-check, if this is an image pair
- [x] Other: reran `integrity-audit sheets examples/example-university/data/offset_scale.csv`

## Linked grants
HV-TRAIN-003, fictional training-center award, marked as a weak link. Whole-award amount 1,100,000, not a per-paper figure.

## Grade
Strong

## Grade rationale
The transform reproduces exactly, the synthetic record does not disclose it, and the series feeds the paper's main comparison.
