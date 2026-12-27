# Evidence card

**FICTIONAL EXAMPLE DATA**

## Headline
Three growth replicates differ by ordinary measurement noise and are not copies of one another.

## Identifiers
- DOI: 10.5555/example.university.fictional.006
- Journal and year: Example University Letters, 2024
- Figure, table, or source-data location: `benign_replicates.csv`
- Author position of the person in scope: first author, Ivo Pinemark
- Citation count, if recorded: 1 (synthetic)

## Category
Candidate duplication, not kept

## Impact on the paper's conclusion
No impact identified. The replicates are independent in this synthetic table.

## What was found
`integrity-audit sheets` returned no flags. Pairwise offsets, ratios, and decimal endings do not match.

## Exact transformation or reproduction recipe
None. No transform reproduced one column from another.

## Matching points
- Number of matching points: 0
- Total points compared: 8 rows × 3 replicate columns

## Side-by-side evidence

| Day | replicate_1 | replicate_2 | replicate_3 |
| --- | --- | --- | --- |
| 1 | 2.14 | 2.31 | 2.08 |
| 2 | 2.22 | 2.19 | 2.40 |

## Possible benign explanations
Independent biological replicates with ordinary noise. This is the expected pattern.

## Verification steps performed
- [x] Recomputed from the original file
- [x] Compared digit by digit or point by point
- [x] Read the paper for a disclosed or legitimate use
- [x] Checked bibliographic details on Crossref or OpenAlex
- [ ] Blind re-check, if this is an image pair
- [x] Other: reran `integrity-audit sheets examples/example-university/data/benign_replicates.csv`

## Linked grants
None.

## Grade
Drop

## Grade rationale
The candidate was not reproduced. Benign tables stay out of the kept-finding list.
