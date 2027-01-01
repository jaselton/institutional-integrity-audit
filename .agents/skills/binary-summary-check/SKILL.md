---
name: binary-summary-check
description: Check a binary mean and sample SD against the same integer count. Use for unweighted zero-or-one observations with known sample size and printed precision.
license: MIT
---

# Check a binary mean and sample SD against the same integer count

Use public evidence. Keep work local and do not send reports automatically. Follow docs/audit.md and docs/evidence-checks.md from the repository root.

Read the table heading, footnotes and supplement. Verify that n, mean and sample standard deviation describe the same observations. Preserve trailing zeros as strings. Exclude adjusted estimates, percentages without precision conversion, survey weights, standard errors, population SDs and imputed summaries.

Test whether any count satisfies both rounding intervals. A compatible count is an example, never reconstructed patient data. The checker includes both half-unit endpoints to avoid discarding ties.

For a review flag, inspect alternate denominators, rounding conventions, missing observations and transcription errors. Recalculate directly from the original table. Record n, source locator, assumptions and whether the result remains unexplained.

## Offline exercise

Run from an installed checkout using fictional inputs.

```bash
integrity-audit review binary examples/evidence/binary.json
```

Two successes out of ten are compatible with 0.20 and 0.42. An SD of 0.30 needs review. Missing SD is a gap. Adjusted data are excluded.

## Method credit

[scrutiny](https://github.com/lhdjung/scrutiny/tree/0cbd37fe6bd71050dae2e0febb15ce649206fb63) inspired this check. The DEBIT consistency question. Independent exact arithmetic implementation. See docs/method-credits.md for provenance.
