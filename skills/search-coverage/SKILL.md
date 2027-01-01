---
name: search-coverage
description: Check a literature search for skipped pages and duplicate IDs. Use before stating how many records a query covered or claiming an exhaustive review.
license: MIT
---

# Check a literature search for skipped pages and duplicate IDs

Use public evidence. Keep work local and do not send reports automatically. Follow docs/audit.md and docs/evidence-checks.md from the repository root.

Save the database name, exact public query and filters, retrieval time, expected distinct record count and one stable ID per result. Choose a single ID namespace. Keep secrets out of logs. Replace opaque cursor tokens with consistent local labels.

Use start on the first page and null only for a confirmed final continuation. Log rejected pages as failed. Review the query log for a changed date window, database drift, rate limits and repeated pages. Do not fill missing pages with empty successful responses.

Report completed coverage for this query separately from substantive screening. Document exclusions, missing sources and alternate search terms. Have a reviewer challenge the strongest claim the search would support and describe a plausible missed source. A reconciled page count cannot establish search quality.

## Offline exercise

Run from an installed checkout using fictional inputs.

```bash
integrity-audit review coverage examples/evidence/coverage.json
```

A complete chain reconciles. A repeated ID and an unfinished cursor remain gaps. Missing provenance stays open.

## Method credit

[K-Dense scientific agent skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/cf1d86a151032053f89089b79f24642240b754cb) inspired this check. Search reproducibility, critical appraisal and bounded review language. See docs/method-credits.md for provenance.
