# Evidence card

**FICTIONAL EXAMPLE DATA**

## Headline
The assay methods state n = 12, the plotted comparison uses 10 treated points, and dropping the two omitted points changes the recomputed p-value from 0.442 to 0.031.

## Identifiers
- DOI: 10.5555/example.university.fictional.005
- Journal and year: Journal of Imaginary Coastal Methods, 2023
- Figure, table, or source-data location: `assay_points.csv`; fictional Figure 2
- Author position of the person in scope: last author, Nessa Quill
- Citation count, if recorded: 5 (synthetic)

## Category
Sample-count mismatch and recomputed statistic

## Impact on the paper's conclusion
Changes outcome if the reported p-value of 0.031 depends on the unexplained exclusions. With all 12 treated points, the same Welch test is not below 0.05.

## What was found
Numeric anomaly. The methods state 12 samples per group. The source table has 12 control values and 12 treated values, but the reported comparison matches the analysis that drops treated rows 24 and 25. Those exclusions are not explained in the synthetic record.

## Exact transformation or reproduction recipe
```
integrity-audit samples --stated 12 --plotted 10 --excluded 2
integrity-audit stats examples/example-university/data/assay_points.csv --group-col group --value-col value --group-a control --group-b treated --exclude-rows 24,25 --reported-p 0.031
```

## Matching points
- Number of matching points: 2 omitted treated values
- Total points compared: 24 source values; 22 after the exclusions

## Side-by-side evidence

| Analysis | Control n | Treated n | Recomputed p-value | Matches reported 0.031 |
| --- | --- | --- | --- | --- |
| All source points | 12 | 12 | 0.442 | no |
| After dropping rows 24 and 25 | 12 | 10 | 0.031 | yes |

## Possible benign explanations
The two omitted points could be pre-specified exclusions, failed assays, or outliers removed by a stated rule. The synthetic record does not give that explanation.

## Verification steps performed
- [x] Recomputed from the original file
- [x] Compared digit by digit or point by point
- [x] Read the paper for a disclosed or legitimate use
- [x] Checked bibliographic details on Crossref or OpenAlex
- [ ] Blind re-check, if this is an image pair
- [x] Other: compared the result with and without the excluded rows

## Linked grants
None linked in the synthetic grant list.

## Grade
Weak

## Grade rationale
This is a single statistical signal until the exclusions are explained. It is not a finding about intent.
