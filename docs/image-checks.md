# Optional image checks

Image checks stay off unless the owner turns them on. Automated matching produces mostly false alarms.

## Side-by-side pair workflow
1. Compare photo panels only: blots, gels, and microscopy.
2. Mask text, labels, scale bars, charts, and renderings.
3. Treat exact, cropped, flipped, rotated, and recolored matches as candidates only.
4. Open every candidate side by side. Record the year, PMC id or DOI, figure, and what each copy is labeled as.
5. Add a one-sentence summary of the paper's claim.
6. Read the legend. A disclosed reuse or a shared control is benign.
7. Recheck the pair blind before keeping it.
8. If more than half of the top candidates are false alarms, say so and stop scaling the check.

## False-alarm filters
Ignore:
- channel-versus-merge pairs
- insets
- overlapping matches inside one panel
- Z-stacks or time-lapse series
- disclosed reuse
- shared controls

A candidate duplication is not a finding about intent. Do not name anyone as responsible unless a public source does.
