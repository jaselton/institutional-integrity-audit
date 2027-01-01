---
name: panel-reuse-review
description: Compare two approved grayscale panels under rotations and reflection. Use only after the owner opts into image review and chooses the comparison pair.
license: MIT
---

# Compare two approved grayscale panels under rotations and reflection

Use public evidence. Keep work local and do not send reports automatically. Follow docs/audit.md and docs/evidence-checks.md from the repository root.

Read docs/image-checks.md first. Use public photo panels only. Save figure IDs, captions, resolution, crop coordinates and extraction steps. Remove labels and scale bars consistently. Work with lossless grayscale pixel grids and preserve originals. Do not enable image checks for unrelated cases.

Compare all eight right-angle rotations and reflections. Check whether a shared control, reprint, alternate exposure or disclosed reuse accounts for a match. Never conclude independent origin from a negative exact comparison. Do not claim this screen detects arbitrary crops, rescaling, recoloring or compression.

For each candidate, record the transform and matching dimensions. Open originals side by side and request a second blind assessment. A disclosed control requires contextual review. Keep unresolved pairs out of verified findings.

## Offline exercise

Run from an installed checkout using fictional inputs.

```bash
integrity-audit review panels examples/evidence/panels.json --allow-images
```

A quarter-turn matches. The same pixels labeled as a shared control require a separate review. A changed pixel has no exact match. Missing input stays open.

## Method credit

[RSIIL](https://github.com/phillipecardenuto/rsiil/tree/e918fc72e19efac55d911dfb61e3beba3bdc55e8) inspired this check. Synthetic transformation controls for image comparison. See docs/method-credits.md for provenance.
