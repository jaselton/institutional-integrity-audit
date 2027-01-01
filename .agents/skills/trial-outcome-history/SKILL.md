---
name: trial-outcome-history
description: Compare two dated versions of a trial’s outcome list. Use to investigate changed outcome wording, timing, priority or missing endpoints.
license: MIT
---

# Compare two dated versions of a trial’s outcome list

Use public evidence. Keep work local and do not send reports automatically. Follow docs/audit.md and docs/evidence-checks.md from the repository root.

Save public version links, posted dates, trial ID and the original endpoint lists. Confirm the same trial and version order. Assign stable keys by examining each endpoint, unit and population. Never match solely by row order. Withhold ambiguous pairs pending adjudication.

Compare primary, secondary and other roles alongside measurement wording and time frames. Inspect additions and removals for splits or renaming. Check enrollment, completion, analysis plan and amendment dates separately. Review whether the change was disclosed and explained.

Return a dated table of before and after values, remaining uncertainty and links. A changed label alone cannot demonstrate selective reporting. Compare publication claims separately against the appropriate prespecified version.

## Offline exercise

Run from an installed checkout using fictional inputs.

```bash
integrity-audit review trials examples/evidence/trials.json
```

An unchanged pair stays unchanged. A promotion and time change appear independently. A wording edit affects only the measure. A missing version stays open.

## Method credit

[Clinical Trial Change Monitor](https://github.com/trajanovd/clinical-trial-change-monitor/tree/efe9761a2092e9eed409f43cbaff26ca66362b78) inspired this check. The idea of a registry change timeline. Independent design without upstream code or data. See docs/method-credits.md for provenance.
