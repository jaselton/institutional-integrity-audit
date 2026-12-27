# Chart house style

## Canvas
- About 1080 px wide. Use portrait (1080×1350) or near-square (1080×1080). With matplotlib: `figsize=(10.8, 13.5), dpi=100`. The helper `integrity-audit chart` writes an SVG at 1080×1350.
- White background, one accent color plus dark ink. Don't use red/yellow/green status coloring.

## Text
- The title is a headline that states the finding, not a label. 28 pt or larger, bold.
- Subtitle: the period, units and definitions, 16 pt or larger.
- Every label, tick and annotation is 16 pt or larger. Panel titles are about 20 pt.
- Set `plt.rcParams["text.parse_math"] = False` so `$` amounts render literally.

## Chart choice
- Trends over time: line charts.
- Comparisons between items: horizontal bars, sorted.
- Use small multiples instead of one crowded plot.
- Never use pie or donut charts, 3D, or dual y-axes.

## Labeling
- Label lines and bars directly. No legends.
- Format numbers for reading ($3.4K, 1,250). Remove top and right spines and use light y gridlines only.

## Honesty
- Mark any computed figure as "calculated" in the label or footer.
- Draw missing, partial or provisional data dashed with hollow markers, and footnote why.
- Don't plot untracked periods as zero. Leave them blank and annotate.
- Start bar axes at zero.

## Footer
- Always add a source footer: the source for each series, the pull date and known gaps, 16 pt muted gray.

## Check before sending
- Open the PNG or SVG and look at it. Check for overlapping text, clipped footers, unreadable ticks, and a headline that matches the data.

## Report page
Put the headline finding at the top of the Markdown or HTML report, then a short summary table, the chart, and a "Definitions and gaps" section. Show the refreshed time with its time zone. Show only counts for sensitive findings.
