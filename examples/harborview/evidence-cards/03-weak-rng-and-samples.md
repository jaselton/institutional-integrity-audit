# Evidence card

**FICTIONAL EXAMPLE DATA**

## Headline
Twenty reported assay values match a Python random stream with seed 123, and the disclosure is unresolved.

## Identifiers
- DOI: 10.5555/harborview.fictional.004
- Journal and year: Harborview Letters, 2022
- Figure, table, or source-data location: `rng_series.csv`, column `reported_value`
- Author position of the person in scope: first author, Lumen Harbor
- Citation count, if recorded: 3 (synthetic)

## Category
Seeded RNG match

## Impact on the paper's conclusion
Minor or unclear. The match shows where the numbers can be regenerated from. The synthetic record does not say whether the values were presented as measurements.

## What was found
Values match seeded RNG output. The card does not claim intent.

## Exact transformation or reproduction recipe
```
import random
rng = random.Random(123)
values = [round(10 + 2 * rng.gauss(0, 1), 4) for _ in range(20)]
```

## Matching points
- Number of matching points: 20
- Total points compared: 20

## Side-by-side evidence

| Index | Reported value | Regenerated value | Match |
| --- | --- | --- | --- |
| 1 | 10.8085 | 10.8085 | yes |
| 2 | 10.2760 | 10.2760 | yes |
| 3 | 9.2028 | 9.2028 | yes |

## Possible benign explanations
Disclosed simulation, plot jitter, imputation, or a leftover placeholder. The synthetic paper list does not resolve which of these applies, so the grade is Weak.

## Verification steps performed
- [x] Recomputed from the original file
- [x] Compared digit by digit or point by point
- [x] Read the paper for a disclosed or legitimate use
- [x] Checked bibliographic details on Crossref or OpenAlex
- [ ] Blind re-check, if this is an image pair
- [x] Other: `integrity-audit rng-recipe examples/harborview/data/rng_series.csv --generator python --seed 123 --loc 10 --scale 2 --decimals 4`

## Linked grants
HV-2019-014, fictional methods award. Whole-award amount 240,000.

## Grade
Weak

## Grade rationale
The recipe reproduces exactly, but the disclosure is unresolved, so this stays a single unresolved signal rather than a Strong finding.

---

A second Weak candidate in the same example is the assay table `assay_points.csv`: the methods state n = 12, the chart uses 10 treated points, and the recomputed p-value is 0.442 with all points and 0.031 after dropping rows 24 and 25. That is a single statistical signal until the exclusions are explained.
