# Chart-trace checks

Compare plotted traces in charts such as kinetic curves, spectra, flow-cytometry histograms and survival curves. Prefer the source data when it exists, since the numeric checks already cover those series. In a broad audit, run this on papers whose charts have no source data, or when the owner asks for figure checks.

This check is documented guidance. The helper CLI does not compare plot images.

## Workflow
1. Isolate each trace and mask axes, tick marks, gridlines, legends and labels.
2. Look for the same trace shape appearing under different conditions, including shifted, stretched, flipped or recolored copies.
3. Rule out shared controls reused across panels, smooth fitted curves that look alike by nature, and reuse the legend discloses.
4. Look at every candidate yourself, overlaid and side by side.
5. Report how closely the traces line up. Treat a match taken only from a plot image as approximate.
6. Recompute the comparison from the source data when a later file provides the plotted values.

## Safeguards
- A shared control plotted in more than one panel is benign when the legend or methods disclose it.
- Smooth fitted curves, calibration lines and instrument baselines can look alike without being copied traces.
- Axis rescaling, a reversed time axis, or a recolored series can hide a copy. Overlay the candidates after aligning the axes.
- Digitized traces are approximate. Do not treat a visual match as an exact numeric duplication unless the source data confirm it.

A candidate duplication is not a finding about intent. Do not name anyone as responsible unless a public source does.
