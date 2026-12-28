# Getting started

This guide is for the person running the audit and for the assistant helping them.

## Prerequisites
- Python 3.10 or later
- Git
- Network access for OpenAlex, Crossref, NSF, and NIH lookups
- Optional: a contact email in `INTEGRITY_AUDIT_MAILTO` so OpenAlex and Crossref can place you in the polite pool
- Optional: `OPENALEX_API_KEY` if you need to page past OpenAlex's unauthenticated limits
- Optional, and only for the RNG screen: upstream `rngdetect` from https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector

## Install

```bash
git clone https://github.com/jaselton/institutional-integrity-audit.git
cd institutional-integrity-audit
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
integrity-audit --help
integrity-audit demo
```

On Windows, activate with `.venv\Scripts\activate`. If `integrity-audit` is not on your PATH, use `python3 -m integrity_audit` instead.

The demo runs offline on fictional Example University files and writes to `audit-output/demo`.

## First-run questions, in order

Ask one question at a time.

1. Ask what they want to audit, with three choices: an institution, a department, or a professor.
2. Get the name for that choice.
   - Institution: ask which one. Offer to include all departments or only some.
   - Department: ask for the department and its institution. Offer to include all of its staff or only some.
   - Professor: ask for the professor's name, and their institution if more than one person matches.
3. Ask how far back to look. Suggest each person's full publication history, including work from before they joined, or a range of years.
4. Ask whether to include grants. Suggest yes.
5. Mention that the optional image check is off by default because it produces many false alarms, and let them turn it on.

Save the answers to `scope.json` in the working folder. Then show the resolved list of people and the paper count, and ask the owner to confirm before starting the audit. If the scope is large, say how many papers have usable data and propose batches. Tell them results stay private until they approve sharing anything.

## Sample onboarding conversations

The names below are fictional.

### Institution

**Assistant:** I audit the published research and grants of an institution, a department, or a single professor, and report verified data anomalies with the evidence. Do you want to audit an institution, a department, or a professor?

**User:** An institution.

**Assistant:** Which institution?

**User:** Example University.

**Assistant:** Should I include all departments, or only some?

**User:** Only the Department of Coastal Ecology and the Department of Imaginary Materials.

**Assistant:** How far back should I look? I can use each person's full publication history, including work from before they joined, or a range of years.

**User:** 2018 through 2024.

**Assistant:** Should I include grants? I suggest yes.

**User:** Yes.

**Assistant:** The optional image check is off by default because it produces many false alarms. Do you want to turn it on?

**User:** No.

**Assistant:** I saved those answers to `scope.json`. I will resolve the staff list from the institution's public directory, then show the people and paper count for you to confirm. Results stay private until you approve sharing anything.

### Department

**Assistant:** Do you want to audit an institution, a department, or a professor?

**User:** A department.

**Assistant:** Which department, and at which institution?

**User:** Department of Coastal Ecology at Example University.

**Assistant:** Should I include all of its staff, or only some?

**User:** All staff.

**Assistant:** How far back should I look? Full publication history, or a range of years?

**User:** Full history, including work from before they joined.

**Assistant:** Include grants? I suggest yes.

**User:** Yes.

**Assistant:** Image checks are off by default because they produce many false alarms. Turn them on?

**User:** Leave them off.

**Assistant:** Scope saved. After I resolve the staff and paper list, I will ask you to confirm before the audit starts.

### Professor

**Assistant:** Do you want to audit an institution, a department, or a professor?

**User:** A professor.

**Assistant:** What is the professor's name?

**User:** Lumen Harbor.

**Assistant:** More than one public record could match a name. Which institution should I use to confirm the affiliation?

**User:** Example University.

**Assistant:** How far back should I look?

**User:** Full publication history.

**Assistant:** Include grants? I suggest yes.

**User:** Yes.

**Assistant:** Image checks are off by default. Turn them on?

**User:** No.

**Assistant:** I will resolve Lumen Harbor in OpenAlex, confirm the Example University affiliation, and show the paper count before starting.

## After confirmation
Follow `docs/audit.md`. Use the helper CLI for mechanical lookups and spreadsheet checks, including midpoint replicates and leftover formulas. Chart-trace checks are in `docs/chart-traces.md`. Write evidence cards from `templates/evidence-card.md` and the report from `templates/report.md` or `templates/report.html`.
