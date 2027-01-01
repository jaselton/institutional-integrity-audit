# Start your own review

Use a fresh copy of this repository for your team. Python 3.10 or newer runs the starter offline. From the repository root run these commands.

```bash
python3 scripts/audit_kit.py check
python3 scripts/audit_kit.py start practice-01
python3 scripts/audit_kit.py score examples/calibration.csv
```

On Windows you can substitute `py -3` for `python3`. Use a different case ID on the next run. The starter refuses to replace an existing folder. Everything created by start lives under `audit-output/practice-01/`. Git ignores that directory. Anyone who can read the folder or a synced copy can still see it. Keep it out of public releases and shared archives.

## Try a fictional review in ten minutes

1. Open scope.json. Leave confirmation off while practicing. For a real audit follow [onboarding](getting-started.md) and confirm scope first.
2. Imagine a laboratory result has been withdrawn. A trial used it to explain why a drug might work. The trial measured patients independently. A review quotes only the patient result.
3. Copy claim-impact.md into reviews/ for each link. The mechanism lost a source. The patient result retains its own evidence. The review inherits no demonstrated loss along this route. If the trial passage is missing, leave the dependency unresolved.
4. Check the [sample CSV](../examples/calibration.csv). The duplicate-column check finds one of two seeded errors and flags zero of one completed control. One input is unreadable. The percentage check flags a benign control. Its ability to recover errors is unknown because it has no positive test. The scorer summarizes decisions you supply. It does not run detectors.
5. In notes.md record why the case was selected and what would change the assessment. Use sources/ for public originals, evidence/ for one copy of evidence-card.md per verified finding, and report.md for coverage, results and limits. Keep synthetic exercises separate from real findings.

## Choose a skill

| Start with | Ask your assistant |
| --- | --- |
| A department | Use research-integrity-audit to define the scope and pause for confirmation. |
| A paper or award | Use research-deep-dive or grant-deep-dive to trace the original record. |
| A correction or retraction | Use claim-dependency-review to explain what still stands. |
| A new screening method | Use audit-calibration to measure what it misses and what it flags incorrectly. |
| A missing record | Use records-request-emails to draft a narrow request for review. |

Use the [full catalog](../README.md#skills) for spending screens and records requests. Without an assistant, open the appropriate SKILL.md as a checklist.

## Contribute a reusable skill

Keep the original in skills/. Start from [the contribution template](../templates/skill.md). Give it a unique lowercase directory name matching the name field. Include the source, reuse terms, selection criteria, exact inputs and outputs, one positive example, one benign lookalike and one unavailable-input case. Use fictional examples. Inspect third-party instructions, dependencies and permissions before adoption. Link to restricted materials instead of copying them.

Run `python3 scripts/audit_kit.py sync` to fill missing editor copies. It refuses to replace changed files or delete extras. Review any differences manually, reconcile the intended changes, then run `python3 scripts/audit_kit.py check`. This checks names, description headers and matching files. Review scientific validity separately.

Add the skill to README.md, AGENTS.md and CLAUDE.md. Add a regression test for any mechanical check. Run `python3 -m unittest discover -s tests` after installation. Inspect the proposed file list before sharing. Exclude case folders, credentials, identifiable examples and unpublished material.
