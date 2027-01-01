---
name: notice-reconciliation
description: Match a bibliography against a local notice ledger. Use for corrections, retractions, expressions of concern or a reference to the notice itself.
license: MIT
---

# Match a bibliography against a local notice ledger

Use public evidence. Keep work local and do not send reports automatically. Follow docs/audit.md and docs/evidence-checks.md from the repository root.

Freeze a dated export with documented reuse rights. Record its scope, version, source and missing fields. Put one authoritative event per event ID in events. Distinguish target identifiers from notice identifiers. Preserve separate events even when they affect the same work.

Match only explicitly identified DOIs and PMIDs. Verify the source database before interpreting an accession as a PMID. Follow up conflicts by checking both records. Compare notice text, affected version, subsequent corrections and reinstatements. An export comment can disagree with its data.

Report matched events, lookup failures and missing identifiers separately. A local miss leaves external status unknown. Never convert an event into a misconduct finding. Use claim-dependency-review to examine the specific claim after confirming the notice.

## Offline exercise

Run from an installed checkout using fictional inputs.

```bash
integrity-audit review notices examples/evidence/notices.json
```

The target and notice receive distinct roles. Conflicting IDs require review. An absent ID stays open.

## Method credit

[RWCheck](https://github.com/khan-lab/rwcheck/tree/259d0b9b950fb98d45298ae4274593a00eff1b53) inspired this check. Local batch matching and multiple identifier types. See docs/method-credits.md for provenance.
