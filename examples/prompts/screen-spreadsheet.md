# Screen a single spreadsheet

## Prompt

```
Screen this spreadsheet for duplicated rows or columns, fixed offsets or ratios, offset-and-scale copies, repeated segments, identical decimal endings, impossible values, midpoint replicates, and leftover formulas.
If this is a workbook, check every sheet, including hidden sheets, rows and columns, and compare blocks of values across sheets, especially where the same values carry different condition labels.
Look for a replicate that is exactly the average of the other two in its group, within rounding, repeated across several groups or along a whole series. Rule out a labeled mean and coarse integers.
Open the workbook with formulas visible. Flag RAND, RANDBETWEEN or RANDARRAY, and formulas that derive one supposedly independent measurement from another. Ordinary AVERAGE or STDEV formulas are benign.
Before keeping a duplicate, rule out repeated axes, index rows, shared controls, covariates reused across panels, unit conversions and values equal by definition.
Recompute every flag from the original file.
Report candidate numeric anomalies only. Do not claim intent.
If a recipe is claimed, regenerate it and compare values digit by digit.
```

## Commands

```bash
integrity-audit sheets examples/example-university/data/offset_scale.csv
integrity-audit sheets examples/example-university/data/copied_segment.csv
integrity-audit sheets examples/example-university/data/decimal_endings.csv
integrity-audit rng-recipe examples/example-university/data/rng_series.csv --generator python --seed 123 --loc 10 --scale 2 --decimals 4
integrity-audit stats examples/example-university/data/assay_points.csv --group-col group --value-col value --group-a control --group-b treated --exclude-rows 24,25 --reported-p 0.031
integrity-audit samples --stated 12 --plotted 10 --excluded 2
```

These files are fictional example data.
