# Evidence card

**FICTIONAL EXAMPLE DATA**

## Headline
Hours 17–24 of the stability series repeat hours 1–8 exactly.

## Identifiers
- DOI: 10.5555/example.university.fictional.003
- Journal and year: Journal of Imaginary Coastal Methods, 2021
- Figure, table, or source-data location: `copied_segment.csv`, column `efficiency_pct`
- Author position of the person in scope: last author, Ivo Pinemark
- Citation count, if recorded: 4 (synthetic)

## Category
Copied segment

## Impact on the paper's conclusion
Undermines a key figure. The later stability claim depends on the repeated segment. The earlier part of the series is not itself shown to be copied.

## What was found
Candidate duplication. Positions 17–24 match positions 1–8.

## Exact transformation or reproduction recipe
`efficiency_pct[17:24] = efficiency_pct[1:8]`

## Matching points
- Number of matching points: 8
- Total points compared: 8 in the repeated window; 24 in the full series

## Side-by-side evidence

| Hour | Reported value | Earlier hour | Earlier value | Match |
| --- | --- | --- | --- | --- |
| 17 | 96.500 | 1 | 96.500 | yes |
| 18 | 96.470 | 2 | 96.470 | yes |
| 19 | 96.280 | 3 | 96.280 | yes |

## Possible benign explanations
A plotting export could repeat a window if the instrument file was concatenated twice. The synthetic record does not say that. Grade stays Moderate because the copy is exact but the effect on the whole paper is limited to the later stability claim.

## Verification steps performed
- [x] Recomputed from the original file
- [x] Compared digit by digit or point by point
- [x] Read the paper for a disclosed or legitimate use
- [x] Checked bibliographic details on Crossref or OpenAlex
- [ ] Blind re-check, if this is an image pair
- [x] Other: reran `integrity-audit sheets examples/example-university/data/copied_segment.csv`

## Linked grants
None linked in the synthetic grant list.

## Grade
Moderate

## Grade rationale
The segment reproduces exactly and is not disclosed, but the anomaly is confined to the later part of one series.
