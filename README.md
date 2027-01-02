# Institutional integrity audit

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="launch-still.webp">
  <img src="launch.webp" width="100%" alt="Institutional Integrity Audit. Recheck the source record.">
</picture>


Audit the published research and grants of an institution, a department, or a single professor, and report verified data anomalies with the evidence.

This repository is a public workflow for people using Claude Code, Codex, Cursor, or a chat assistant. It combines written audit rules, a small helper CLI, templates, and a fully fictional worked example.

## [Open the browser app →](https://jaselton.github.io/institutional-integrity-audit/)

No installation required. Try the sample paper, search a public DOI or researcher, or check a private file on your device. Private file mode makes no external identifier lookups. [How it works and what it checks](docs/browser.md)

Explore **Publication history** for 12 checks inspired by [The Asturias Project](https://asturiasproject.com/methods.html). Try eight real papers, inspect conflicting notices and compare saved reports privately. [Methods, inputs and worked example](docs/history.md)

Choose **Check p-values** to compare printed statistics with reported probabilities, see results near .05 and find passages to check against the study plan. [Examples and assumptions](docs/statistical-reporting.md)

Choose **Next steps** in a completed report to inspect a check, draft a question, prepare a concern report, trace funding or request a conversation with MaRQUE Analytics. All five actions are free to use. Contacting the founder’s company about optional commercial services is voluntary. [Privacy and reporting guide](docs/browser.md#next-steps)

### [Watch the retraction check in 16 seconds](https://jaselton.github.io/institutional-integrity-audit/retraction-checks.mp4)

Both papers were retracted. For each notice, the publisher’s update in Crossref says “erratum” (a correction), while Retraction Watch says “retraction.” The check matches the notice IDs so you can see where the labels disagree.

[![Two retraction notices with conflicting publisher and Retraction Watch labels. Open the full video.](docs/retraction-checks.gif)](https://jaselton.github.io/institutional-integrity-audit/retraction-checks.mp4)

[Try it yourself](https://jaselton.github.io/institutional-integrity-audit/) with `10.1016/S0140-6736(20)31180-6`. Choose **Run checks**, then **Publication history** → **Notice classification**.

### [Watch a 19-second investigation](https://jaselton.github.io/institutional-integrity-audit/investigation.mp4)

Paste a paper’s ID (DOI), click **Run checks**, then open **Public notices**. In this example, two papers in the reference list had corrections. You can [try the same DOI](https://jaselton.github.io/institutional-integrity-audit/) with `10.1038/nature12373`.

[![Animated walkthrough showing a DOI search and two correction notices in the reference list](docs/investigation.gif)](https://jaselton.github.io/institutional-integrity-audit/investigation.mp4)

[Play with sound](https://jaselton.github.io/institutional-integrity-audit/investigation.mp4) · [Download the MP4](https://raw.githubusercontent.com/jaselton/institutional-integrity-audit/main/docs/investigation.mp4) · Loading times shortened.

## Run the installed version

Run `integrity-audit app` after installation. Paste a DOI, confirm a researcher profile or choose a PDF, Excel workbook, CSV or TSV. The local app selects checks from the available evidence, shows missing coverage and lets you save the report. Uploaded files stay local by default.

[Try the sample paper and see the checks](docs/automatic-intake.md) · [Download the fictional PDF](examples/evidence/practice-paper.pdf)

![Fictional paper screened in the local browser](docs/automatic-report.png)

## Quick start

```bash
git clone https://github.com/jaselton/institutional-integrity-audit.git
cd institutional-integrity-audit
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
integrity-audit app
```

On Windows, activate the environment with `.venv\Scripts\activate`. If `integrity-audit` is not on PATH, use `python3 -m integrity_audit`. The demo is offline and uses fictional Example University data.

Optional: `export INTEGRITY_AUDIT_MAILTO=you@example.org`

## 18 skills and six offline evidence checks

[Run the six worked examples](docs/evidence-checks.md) to compare references, reconcile notices, check search coverage, test binary summaries, compare approved panels and trace trial changes. Each check runs locally with Python’s standard library. [Method credits and upstream projects](docs/method-credits.md).

## Start a case or contribute a skill

[Try the ten-minute fictional review](docs/reusable-kit.md) or [browse the skills](#skills). From a downloaded or cloned copy, run `python3 scripts/audit_kit.py start my-first-review` to create a local case folder with scope, evidence, review and reporting templates. Python 3.10+ is enough for this step.

### Claude Code
Open the clone. Claude Code reads `CLAUDE.md` and the project skills under `.claude/skills/`. Ask it to start the research integrity audit, a grant deep dive, a research deep dive, or a records-request draft.

### Codex
Open the clone. Codex reads `AGENTS.md` and the project skills under `.agents/skills/`. Ask it to start the research integrity audit, a grant deep dive, a research deep dive, or a records-request draft.

### Cursor
Open the clone. Cursor reads `AGENTS.md` and the project skills under `.cursor/skills/` and `.agents/skills/`. Ask it to start the research integrity audit, a grant deep dive, a research deep dive, or a records-request draft.

### Chat assistant
Paste [CHAT_PROMPT.md](CHAT_PROMPT.md). If the assistant can read files, also give it this repository.

Optional [claim review worksheet](templates/claim-impact.md) and [guide to tracing the effect of a finding](docs/claim-impact.md).

Full onboarding, including sample conversations for all three scopes: [docs/getting-started.md](docs/getting-started.md).

## Skills

The same skill files live in `skills/`, `.claude/skills/`, `.cursor/skills/` and `.agents/skills/`.

| Skill | When to use it |
| --- | --- |
| [bibliography-integrity](skills/bibliography-integrity/SKILL.md) | Compare cited metadata with a candidate publication record. |
| [notice-reconciliation](skills/notice-reconciliation/SKILL.md) | Match a bibliography against a local notice ledger. |
| [search-coverage](skills/search-coverage/SKILL.md) | Check a literature search for skipped pages and duplicate IDs. |
| [binary-summary-check](skills/binary-summary-check/SKILL.md) | Check a binary mean and sample SD against the same integer count. |
| [panel-reuse-review](skills/panel-reuse-review/SKILL.md) | Compare two approved grayscale panels under rotations and reflection. |
| [trial-outcome-history](skills/trial-outcome-history/SKILL.md) | Compare two dated versions of a trial’s outcome list. |
| [claim-dependency-review](skills/claim-dependency-review/SKILL.md) | Trace which statements lose support after a correction or retraction. |
| [audit-calibration](skills/audit-calibration/SKILL.md) | Measure missed errors, false alarms and gaps with controlled examples. |
| [research-integrity-audit](skills/research-integrity-audit/SKILL.md) | Audit an institution, a department, or a professor for verified data anomalies. |
| [grant-deep-dive](skills/grant-deep-dive/SKILL.md) | Review one grant or one researcher's grant portfolio, including papers that cite each award. |
| [research-deep-dive](skills/research-deep-dive/SKILL.md) | Review one paper or one researcher's body of work, with an evidence card for each verified finding. |
| [records-request-emails](skills/records-request-emails/SKILL.md) | Turn an open research or grant audit gap into a narrow records-request email draft. |
| [integrity-quick-screen](skills/integrity-quick-screen/SKILL.md) | Run a fast public-records screen of an entity, contractor, provider, nonprofit or address. |
| [integrity-deep-investigation](skills/integrity-deep-investigation/SKILL.md) | Screen a public spending, procurement, grant, billing or disbursement table and build an evidence package. |
| [integrity-foia-memo](skills/integrity-foia-memo/SKILL.md) | Map statistical flags or public-records gaps to a targeted records request, or package an evidence memo. |
| [integrity-federal-foia](skills/integrity-federal-foia/SKILL.md) | Draft, track, review, or appeal a U.S. federal FOIA request. |
| [integrity-state-pir](skills/integrity-state-pir/SKILL.md) | Draft a request to a state or local government body under that state's public-records law. |
| [integrity-records-request](skills/integrity-records-request/SKILL.md) | Draft an informal copy request to a clerk, court, recorder, archives, library or similar office. |

The seeded-RNG screen is in [docs/rng.md](docs/rng.md). Data hygiene checks are in [docs/hygiene.md](docs/hygiene.md). House-style charts are in [docs/chart.md](docs/chart.md). Chart-trace checks are in [docs/chart-traces.md](docs/chart-traces.md).

## Grant deep dives, research deep dives, and records-request drafts

Use [grant-deep-dive](skills/grant-deep-dive/SKILL.md) for one award or one researcher's portfolio. Collect NIH, NSF and USAspending records, resolve them to core projects, map citing papers, and list the unpublished records that could fill remaining gaps.

Use [research-deep-dive](skills/research-deep-dive/SKILL.md) for one paper or one researcher's body of work. Apply the audit checks in more depth, write an evidence card for each kept finding, and name the helper CLI command when a check is mechanical.

Use [records-request-emails](skills/records-request-emails/SKILL.md) to turn one open gap into a narrow draft. Route federal, state, and informal requests to the matching integrity-* skill. Records requests are drafts only. The owner approves the exact text, recipient and any fees before anything is sent.

The integrity-* skills come from [public-integrity-investigator](https://github.com/jaselton/public-integrity-investigator). The deep investigation uses that repository's screening engine.

## Sample onboarding exchange

**Assistant:** Do you want to audit an institution, a department, or a professor?

**User:** A department.

**Assistant:** Which department, and at which institution?

**User:** Department of Coastal Ecology at Example University.

**Assistant:** How far back should I look? I suggest each person's full publication history, including work from before they joined.

**User:** 2018 through 2024. Include grants. Leave image checks off.

The assistant saves those answers to `scope.json`, shows the resolved people and paper count, and waits for confirmation before starting.

## Sample evidence card excerpt

**FICTIONAL EXAMPLE DATA**

**Headline:** The treated current series is the control series multiplied by 0.2 and shifted by −0.10 across all 12 points.

- Category: offset and scaled copy
- Impact: changes outcome
- Location: `examples/example-university/data/offset_scale.csv`
- Recipe: `treated_current_ma = control_current_ma * 0.2 - 0.10`
- Matching points: 12 of 12
- Grade: Strong

The full card is in [examples/example-university/evidence-cards/01-strong-offset-scale.md](examples/example-university/evidence-cards/01-strong-offset-scale.md).

## Sample summary chart

![Fictional Example University summary chart](examples/example-university/summary-chart.svg)

## Who it is for
- Research-integrity reviewers who want a repeatable, public-source checklist
- People running an assistant on a local clone
- Anyone who needs mechanical lookups and spreadsheet checks without handing the whole audit to a black box

The owner chooses the scope. The same checks and the same evidence bar apply to everyone in that scope.

## What it can and cannot show
It can collect public publication, notice, and grant records; flag candidate numeric anomalies; and organize evidence cards and a private report.

It cannot prove intent, assign responsibility, or show that a paper is clean. A miss is not proof. Digitized plots and chart traces taken only from a plot image are approximate. Image matching, if turned on, produces many false alarms.

## Three scopes
1. **Institution.** Resolve the institution, pull the public staff directory, and group people by department.
2. **Department.** Resolve the department and its institution, then include all staff or a named subset.
3. **Professor.** Resolve one person, using the institution when more than one public record matches.

Default years are each person's full publication history, including work from before they joined. Grants are suggested on. Image checks stay off unless the owner turns them on.

## What it checks
- Public retraction and correction notices, including Retraction Watch records in Crossref. Lookups run in batches; a failed lookup is reported as unresolved, not as a missing record
- NSF and NIH awards, plus grants acknowledged on papers
- Spreadsheet duplicates, fixed offsets and ratios, offset-and-scale copies, repeated segments, and identical decimal endings. A workbook is checked on every sheet, including identical value blocks that appear on different sheets
- Midpoint replicates, where one value in a group of three is the average of the other two, repeated across several groups or along a series
- Leftover workbook formulas, including random-number formulas and formulas that derive one supposedly independent measurement from another. Hidden sheets, rows and columns are included. Ordinary summary formulas are benign
- Impossible values, sample-count mismatches, and recomputed p-values
- External replication against a suitable public dataset, when one exists
- Seeded-RNG matches, by calling upstream [rngdetect](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector)
- Chart-trace comparison for kinetic curves, spectra, flow-cytometry histograms and survival curves, especially when a chart has no source data
- Optional image-pair review, off by default

## Data sources
- [OpenAlex](https://openalex.org/) for institutions, authors, and works
- [Crossref](https://www.crossref.org/) for update notices and Retraction Watch records
- [NSF Awards API](https://www.research.gov/common/webapi/awardapisearch-v1.htm)
- [NIH RePORTER](https://reporter.nih.gov/)
- USAspending and grant acknowledgements on papers, looked up during the audit
- Europe PMC, the PMC open-access set, or [fetchpdf](https://github.com/The-Metascience-Observatory/fetchpdf) for open full text and supplements
- PubPeer and ORI, read as public notice text

## Workflow

```mermaid
flowchart TD
  A[Choose institution, department, or professor] --> B[Save scope.json]
  B --> C[Resolve people and papers]
  C --> D[Owner confirms the list]
  D --> E[Known notices and grants]
  E --> F[Numeric checks on open data]
  F --> G{Owner asked for image checks?}
  G -->|No| H[Grade reproduced findings]
  G -->|Yes| I[Side-by-side image candidates]
  I --> H
  H --> J[Evidence cards and private report]
  J --> K{Owner approves sharing?}
  K -->|No| L[Keep the report local]
  K -->|Yes| M[Share only what the owner approved]
```

1. Answer the onboarding questions and save `scope.json`.
2. Resolve people, confirm affiliations, and build a DOI-keyed paper list.
3. Confirm the list before the audit starts.
4. Look up notices and grants.
5. Check open source data. Recompute every flag.
6. Grade kept findings and write evidence cards.
7. Write a Markdown or HTML report. Share nothing without approval.

## Output
A working folder typically contains:
- `scope.json`
- paper and grant lists
- hygiene flags and data notes
- one evidence card per kept finding
- a counts-only summary chart
- `report.md` or `report.html`

The fictional Example University example shows a filled-in version of each file, plus a fictional grant deep-dive summary and a fictional records-request email draft. See [examples/example-university](examples/example-university/).

## How findings are graded
- **Strong:** reproduced exactly, not disclosed, and feeds a main result.
- **Moderate:** reproduced, but minor or partly explained.
- **Weak:** a single statistical signal or an unresolved disclosure.
- **Drop:** benign, disclosed, or not reproduced.

Rank by grade, then by how clearly the evidence can be shown.

## Responsible use
- Public sources only. Never invent or estimate a finding.
- Describe what the data shows, such as "numeric anomaly" or "candidate duplication". Don't call it fraud or misconduct, and don't claim intent, unless an official finding says so.
- Don't name anyone as responsible unless a source does. Being a co-author is not responsibility.
- Don't collect personal details or filter people by political views or personal characteristics.
- Nothing is posted, filed or sent to authors, journals, institutions or the press without the owner's approval.
- Work in batches that save progress, and delete large temporary indexes afterward.

## Limitations
- Only public records and open data can be checked.
- Name matching can fail. Unmatched people stay unmatched.
- RNG seeds and generators outside the rngdetect index are missed.
- Rounded, mixed, or edited values can slip through.
- Sample-count and statistic checks depend on the paper stating n and providing usable values.
- Bibliographic details must be verified on Crossref or OpenAlex before reporting.

## Common commands

```bash
integrity-audit resolve author "Lumen Harbor"
integrity-audit works --author A000000000 --year-from 2018 --year-to 2024
integrity-audit notices --dois-file examples/example-university/papers.json
integrity-audit grants --pi "Lumen Harbor" --org "Example University"
integrity-audit sheets examples/example-university/data/offset_scale.csv
integrity-audit sheets path/to/workbook.xlsx
integrity-audit stats examples/example-university/data/assay_points.csv --group-col group --value-col value --group-a control --group-b treated --exclude-rows 24,25 --reported-p 0.031
integrity-audit samples --stated 12 --plotted 10 --excluded 2
integrity-audit hygiene --works examples/example-university/papers.json --year-from 2018 --year-to 2024 --source example-university-papers
integrity-audit rng-recipe examples/example-university/data/rng_series.csv --generator python --seed 123 --loc 10 --scale 2 --decimals 4
integrity-audit chart examples/example-university/chart-spec.json --out /tmp/example-university-chart.svg
```

`A000000000` is a placeholder. The Example University names and DOIs are fictional. Live `notices` on those DOIs will not find a real record. `integrity-audit notices` looks up Crossref in batches of 20 DOIs, retries a failed batch, and lists unresolved DOIs separately from records that were not found. `integrity-audit sheets` on an `.xlsx` workbook checks every worksheet unless `--sheet` names one. It reports identical row or column blocks with real cell references and nearby labels, midpoint-replicate patterns, leftover formulas, and lists empty or chart sheets that were skipped.

Copy-paste prompts: [examples/prompts](examples/prompts/), including a grant deep dive, a single-paper deep dive, and a records-request draft.

## Repository layout

```
AGENTS.md, CLAUDE.md, CHAT_PROMPT.md
skills/ and .claude|.agents|.cursor/skills/
docs/                  audit rules, onboarding, chart, RNG, hygiene
src/integrity_audit/   helper CLI
templates/             scope, evidence card, report
examples/              fictional Example University worked example
tests/                 offline tests
```

## Troubleshooting
See [docs/troubleshooting.md](docs/troubleshooting.md).

## FAQ

**Does a flag mean misconduct?**  
No. A flag is a candidate numeric anomaly or candidate duplication until it is recomputed and graded.

**Are image checks on by default?**  
No. They produce many false alarms and run only if the owner asks.

**Can I publish the report?**  
Only after the owner approves. The default is a private local report.

**Does the CLI include rngdetect?**  
No. It calls the upstream tool and credits it. The offline demo uses a recipe check instead.

**Are the example people real?**  
No. Example University and its professors are fictional.

## Related work
The integrity-* skills and the screening engine used by integrity-deep-investigation come from [public-integrity-investigator](https://github.com/jaselton/public-integrity-investigator).

This project does not copy images, text, or findings from these public projects:

- [audit.science](https://audit.science/) rechecks images, data, and calculations.
- [Blacklight: papers that report RNG data](https://blacklight.science/posts/papers-report-rng-data/) shows seeded-RNG matches with reported versus regenerated values.
- [Strange Models: reused images in cancer papers](https://strangemodels.com/cancer/) reviews reused image candidates side by side.
- [/duped/](https://rtrd.dev/duped/) presents duplicate figure pairs with a multi-stage verification.

More detail: [docs/related-work.md](docs/related-work.md).

## License
MIT. See [LICENSE](LICENSE). rngdetect remains Apache-2.0 and is not vendored here.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
