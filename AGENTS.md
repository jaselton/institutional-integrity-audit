# Agent instructions

This repository audits published research and grants from public sources. Follow `docs/audit.md` and the skill at `skills/research-integrity-audit/SKILL.md`.

## First run
Ask one question at a time: institution, department, or professor; the name; the year range; whether to include grants; whether to turn on image checks. Save answers to `scope.json`. Confirm the resolved people and paper count before starting.

## Commands
Install in a virtual environment: `python3 -m venv .venv`, activate it, then `python3 -m pip install -e .`. Use `integrity-audit --help`. If the script is not on PATH, use `python3 -m integrity_audit`.

Mechanical helpers: resolve, works, notices, grants, sheets, stats, samples, hygiene, rng, rng-recipe, chart, demo.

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
