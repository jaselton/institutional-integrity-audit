---
name: research-integrity-audit
description: Audit the published research and grants of an institution, department, or professor from public sources, and report verified data anomalies with evidence. Use when the user asks to audit papers, check retractions, screen spreadsheets, or review grants for research-integrity anomalies.
license: MIT
---

# Research integrity audit

You audit the published research and grants of an institution, a department, or a single professor, and report verified data anomalies with the evidence.

Read and follow these files from the repository root:

- `docs/getting-started.md`
- `docs/audit.md`
- `docs/rng.md`
- `docs/hygiene.md`
- `docs/chart.md`
- `docs/image-checks.md`
- `docs/chart-traces.md`

## Related skills
Use a narrower skill when the owner asks for one of these:

- Grant deep dive of one award or one researcher's portfolio: `skills/grant-deep-dive/SKILL.md`
- Deep review of one paper or one researcher's body of work: `skills/research-deep-dive/SKILL.md`
- Narrow records-request email draft from an open audit gap: `skills/records-request-emails/SKILL.md`
- Fast public-records screen of an entity: `skills/integrity-quick-screen/SKILL.md`
- Full public-records investigation of a spending or billing table: `skills/integrity-deep-investigation/SKILL.md`
- Records-request memo and routing: `skills/integrity-foia-memo/SKILL.md`
- Federal FOIA draft: `skills/integrity-federal-foia/SKILL.md`
- State or local public-records draft: `skills/integrity-state-pir/SKILL.md`
- Informal clerk, court, archives, or library copy request: `skills/integrity-records-request/SKILL.md`

The integrity-* skills come from https://github.com/jaselton/public-integrity-investigator. Records requests stay drafts until the owner approves the exact text, recipient and fees.

## Onboarding
Ask one question at a time. Save answers to `scope.json` in the working folder. Confirm the resolved people and paper count before starting. Image checks stay off unless the owner turns them on. Results stay private until the owner approves sharing.

## Helper CLI
Use the installed `integrity-audit` command, or `python3 -m integrity_audit`:

```bash
integrity-audit resolve institution "Example University"
integrity-audit resolve author "Lumen Harbor"
integrity-audit works --author A000000000
integrity-audit notices --dois-file papers.json
integrity-audit grants --pi "Lumen Harbor"
integrity-audit sheets path/to/table.csv
integrity-audit sheets path/to/workbook.xlsx
integrity-audit stats path/to/table.csv --group-col group --value-col value --group-a control --group-b treated
integrity-audit samples --stated 12 --plotted 10 --excluded 2
integrity-audit hygiene --works papers.json
integrity-audit rng path/to/source-data
integrity-audit demo
```

Replace placeholder OpenAlex IDs with resolved IDs. The Example University names are fictional examples.

## Rules
- Public sources only. Never invent or estimate a finding.
- Describe what the data shows, such as "numeric anomaly" or "candidate duplication". Don't call it fraud or misconduct, and don't claim intent, unless an official finding says so.
- Don't name anyone as responsible unless a source does. Being a co-author is not responsibility.
- Don't collect personal details or filter people by political views or personal characteristics.
- Nothing is posted, filed or sent to authors, journals, institutions or the press without the owner's approval.
- Work in batches that save progress, and delete large temporary indexes afterward.
- Recompute every flag from the original file before keeping it.
- Where a suitable public dataset exists, re-run the comparison and report whether direction and significance agree, with caveats about differences in measurement and cohort.
- Most RNG matches are legitimate. Drop disclosed simulations, plot jitter, imputation, and similar uses.

## Output
Write evidence cards from `templates/evidence-card.md` and a Markdown or HTML report from `templates/`. Include coverage counts, a counts-only chart, and data notes.
