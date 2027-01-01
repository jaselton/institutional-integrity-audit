# Agent instructions

This repository audits published research and grants from public sources. Follow `docs/audit.md` and the skill at `skills/research-integrity-audit/SKILL.md`. The same skills also live under `.agents/skills/`, `.claude/skills/` and `.cursor/skills/`.

## Skills

| Skill | When to use it |
| --- | --- |
| `bibliography-integrity` | Compare cited metadata with a candidate publication record. |
| `notice-reconciliation` | Match a bibliography against a local notice ledger. |
| `search-coverage` | Check a literature search for skipped pages and duplicate IDs. |
| `binary-summary-check` | Check a binary mean and sample SD against the same integer count. |
| `panel-reuse-review` | Compare two approved grayscale panels under rotations and reflection. |
| `trial-outcome-history` | Compare two dated versions of a trial’s outcome list. |
| `claim-dependency-review` | Trace which statements lose support after a correction or retraction. |
| `audit-calibration` | Measure missed errors, false alarms and gaps with controlled examples. |
| `research-integrity-audit` | Audit an institution, a department, or a professor. |
| `grant-deep-dive` | Review one grant or one researcher's grant portfolio. |
| `research-deep-dive` | Review one paper or one researcher's body of work. |
| `records-request-emails` | Draft a narrow records-request email from an open audit gap. |
| `integrity-quick-screen` | Run a fast public-records screen of an entity. |
| `integrity-deep-investigation` | Screen a public spending or billing table with the engine from https://github.com/jaselton/public-integrity-investigator. |
| `integrity-foia-memo` | Map flags or gaps to a targeted records request, or package an evidence memo. |
| `integrity-federal-foia` | Draft a U.S. federal FOIA request. |
| `integrity-state-pir` | Draft a state or local public-records request. |
| `integrity-records-request` | Draft an informal clerk, court, archives, or library copy request. |

## Grant deep dives, research deep dives, and records-request drafts
For one award or one researcher's portfolio, follow `skills/grant-deep-dive/SKILL.md`. For one paper or one researcher's body of work, follow `skills/research-deep-dive/SKILL.md`. To turn an open gap into a draft email, follow `skills/records-request-emails/SKILL.md`. Records requests are drafts only. The owner approves the exact text, recipient and any fees before anything is sent. The integrity-* skills come from https://github.com/jaselton/public-integrity-investigator.

## First run
Ask one question at a time: institution, department, or professor; the name; the year range; whether to include grants; whether to turn on image checks. Save answers to `scope.json`. Confirm the resolved people and paper count before starting.

## Commands
Install in a virtual environment: `python3 -m venv .venv`, activate it, then `python3 -m pip install -e .`. Use `integrity-audit --help`. If the script is not on PATH, use `python3 -m integrity_audit`.

Mechanical helpers: resolve, works, notices, grants, sheets, stats, samples, hygiene, rng, rng-recipe, chart, demo. `sheets` also reports midpoint-replicate patterns and leftover workbook formulas. Chart-trace comparison is documented guidance in `docs/chart-traces.md`.

## Rules
- Public sources only. Never invent or estimate a finding.
- Use neutral wording: "numeric anomaly" or "candidate duplication".
- Do not claim intent or responsibility unless a public source does.
- Do not collect personal details or filter people by political views or personal characteristics.
- Image checks stay off by default.
- Nothing is posted, filed, or sent without the owner's approval.
- Write local files: `scope.json`, evidence cards, and a Markdown or HTML report.

## Tests
`python3 -m unittest discover -s tests -v`

## Automatic intake

For a DOI, published researcher name, PDF or spreadsheet, see docs/automatic-intake.md. Run `integrity-audit app` or `integrity-audit investigate` from an installed checkout. Confirm author identity and count before portfolio review. Keep file lookup, grant searches and image checks off unless the owner enables them. Explain coverage gaps before interpreting results.
