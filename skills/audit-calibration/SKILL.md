---
name: audit-calibration
description: Evaluate an integrity screen for false alarms and missed findings using controls, seeded errors and a sample of unflagged records. Use before quoting detection rates or comparing screen versions.
license: MIT
---

# Check a screen

Use synthetic fixtures or public material cleared for this use. Keep all outputs local. Work from a frozen rule version and a dated input list. Record the unit of analysis, eligibility, seed and exclusion reasons in the case notes.

1. Split by underlying study before tuning. Reserve untouched studies for final evaluation. Keep all versions of one study together. Label reused test data as development data.
2. For each check prepare unchanged controls and copies containing one known change. Record the intended detector and location before running it. A hit elsewhere does not count as recovery. Retain a benign edge case such as a percentage computed on a valid subgroup.
3. Copy templates/calibration.csv into the case. Use a unique ID per check and test input. Record expected and observed values as flag or clear. Record unavailable results as gap. Keep the answer key separate until outputs are frozen.
4. From the repository root run python3 scripts/audit_kit.py score PATH_TO_CSV. Report recoveries over completed positive tests, false alarms over completed controls and all gaps per check. A missing denominator means unknown. Do not extrapolate these rates to real papers.
5. Separately draw a seeded random sample of eligible unflagged originals from a stable, sorted ID list. Have another reviewer assess them without seeing the screen output when possible. Record confirmed misses, unresolved cases and completed reviews. Keep targeted leads separate. Disclose any overlap with development inputs.

Return a per-check table, limitations, one reproduced failure and the next regression test if any check failed. Never treat a flag as proof of misconduct.

## Practice case

Run the scorer on examples/calibration.csv. Inspect the missed positive, benign control and missing input. The fixture tests scoring logic only.
