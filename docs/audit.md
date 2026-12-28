# Institutional integrity audit

Audit published research and grants for the scope the owner chooses: an institution, a department, or one or more professors. The owner decides the scope. Apply the same checks and the same evidence bar to everyone in it.

Save progress in the working folder. Keep a `scope.json` file, batch notes, evidence cards, and a Markdown or HTML report. Do not publish or send anything until the owner approves.

## 1. Scope
- Record whether the audit is of an institution, a department or a professor, plus the publication years (default each person's full history) and whether grants are included.
- For an institution or department, pull the staff list from the institution's own public directory and group people by department.
- Resolve each person with ORCID or OpenAlex and confirm the affiliation. Check name variants and initials. List anyone you can't match confidently as unmatched.
- Pull each person's publications for the chosen years, including work from before they joined.
- Skip theory and proof papers. Only data-based work can be checked.
- Build one paper list keyed by DOI. Record each person's author position and leave out large consortium papers.
- Run the data hygiene checks on the list: duplicates, page caps, and missing years.

## 2. Known record
For every paper, look up existing public notices: Retraction Watch data via Crossref, Crossref update notices, PubPeer, and ORI findings. Read the notice text itself. Note who the notice holds responsible, whether a notice was later rescinded, and any public response from the authors. Keep honest-error and failed-replication retractions separate from image or data problems.

Look up Crossref updates in batches of about 20 to 50 DOIs. The helper command is `integrity-audit notices --dois-file papers.json`. Treat a rate-limit response or other error as a failed lookup to retry, never as "not found," and report any DOIs still unresolved. Count papers with no DOI and DOIs registered outside Crossref separately. If a publisher page blocks the notice text, try an archived copy, an institutional repository or the published abstract. Record any notice you still can't read as unverified rather than guessing what it says.

Verify journal name and year on Crossref or OpenAlex before reporting bibliographic details.

## 3. Grants
If grants are included, collect each person's public awards from NIH RePORTER, the NSF Awards API, USAspending and the grants acknowledged on their papers. Link awards to the papers that cite them. Award totals cover the whole grant, not one paper. Mark center and training grants as weak links. For a close review of one award or one researcher's portfolio, use the grant-deep-dive skill (`skills/grant-deep-dive/SKILL.md`).

## 4. Numeric checks
Download open-access full text and supplementary data (Europe PMC, the PMC open-access set, or fetchpdf). Start with papers where the person is first or last author.
- Run the seeded-RNG screen on the source data.
- Check spreadsheets for duplicated rows or columns, columns that differ by a fixed offset or ratio, a constant offset and scale across series, a later segment copied from an earlier segment, identical decimal endings, impossible values, and reported means that can't come from the stated sample size. Use `integrity-audit sheets path/to/table.csv`. For a workbook, check every sheet rather than only the first one.
- Look for a replicate that is exactly the average of the other two in its group, within half a unit in the last decimal place. Infer that precision per column, including values stored without trailing zeros. One such group can be chance, so keep it only when the same position is consistently the midpoint, the pattern repeats across several groups, and the match rate is well above what the data's precision and spread would give by chance. Check labeled replicate blocks, unlabeled triples inside a longer numeric run, side-by-side blocks, vertical stacks, and groups of four or more. Rule out a column or row that is labeled or used as a mean, evenly spaced parameter runs, nearly identical values, values that are not on a comparable scale, and coarse low-precision integers. Large integer measurements are still checked. `integrity-audit sheets` reports this midpoint-replicate pattern with sheet names and cell references.
- Open each workbook a second time with formulas visible, including hidden sheets, rows and columns. Translate shared formulas to each cell's own references. Random-number formulas such as `RAND`, `RANDBETWEEN` or `RANDARRAY` are alerts. Other derived formulas, such as unit conversions, ratios, sums or weighted scores, are listed for review by column. Raise the severity when a formula sits in a hidden location or makes one replicate depend on another in the same measurement block. Ordinary summary formulas, such as a labeled mean or standard deviation, are benign.
- Compare blocks of values across every sheet of the same workbook, especially where the same values carry different condition labels. `integrity-audit sheets path/to/workbook.xlsx` checks every worksheet, including row 1, and reports real cell references, nearby labels, and any skipped empty or chart sheets.
- Before keeping a duplicate, rule out repeated axes, index rows, shared controls, covariates reused across panels, unit conversions and values that are equal by definition.
- Compare the sample count stated in the methods, or shown in a panel such as blot lanes, with the number of points plotted in the corresponding chart. Flag unexplained exclusions. Use `integrity-audit samples`.
- Recompute reported statistics from source data when it exists. If only a plot is available, digitize the points and treat the result as approximate. Show how the result changes with and without excluded points.
- Where a suitable public dataset exists, re-run the comparison and report whether the direction and significance agree, with caveats about differences in measurement and cohort.
- Recompute every flag from the original file before keeping it.
- For a close review of one paper or one researcher's body of work, use the research-deep-dive skill (`skills/research-deep-dive/SKILL.md`).

## 5. Image checks (optional)
Only run these if the owner asks. Automated image matching produces mostly false alarms, so treat its output as candidates.
- Compare photo panels only (blots, gels, microscopy). Mask text, labels, scale bars, charts and renderings.
- Ignore channel-versus-merge pairs, insets, overlapping matches inside one panel, and Z-stacks or time-lapse series.
- Read the figure legend. A disclosed reuse or a shared control is benign.
- Look at every candidate yourself side by side. If more than half of the top candidates are false alarms, say so and stop scaling that check.
- For a kept candidate, record the year, PMC id or DOI, figure, what each copy is labeled as, and a one-sentence summary of the paper's claim. Note possible benign explanations such as a shared control or an upload mistake. Recheck the pair blind before keeping it.

## 6. Chart-trace checks
Compare the plotted traces themselves in charts such as kinetic curves, spectra, flow-cytometry histograms and survival curves. In a broad audit, run this on papers whose charts have no source data, or when the owner asks for figure checks. Prefer the source data when it exists, since the numeric checks already cover those series. Follow `docs/chart-traces.md`.
- Isolate each trace and mask axes, tick marks, gridlines, legends and labels.
- Look for the same trace shape appearing under different conditions, including shifted, stretched, flipped or recolored copies.
- Rule out shared controls reused across panels, smooth fitted curves that look alike by nature, and reuse the legend discloses.
- Look at every candidate yourself, overlaid and side by side. Report how closely the traces line up and treat a match taken only from a plot image as approximate.

## 7. Grade
- Strong: reproduced exactly, not disclosed, and feeds a main result.
- Moderate: reproduced, but minor or partly explained.
- Weak: a single statistical signal or an unresolved disclosure.
- Drop: benign, disclosed, or not reproduced.
Rank by grade, then by how clearly the evidence can be shown.

## 8. Report
- One summary chart in the house style, with counts only.
- A breakdown by department when the scope covers more than one.
- One evidence card per kept finding: plain headline, category, impact on the paper's conclusion, DOI, figure or table or source-data location, what was found, the exact transformation or reproduction recipe, a side-by-side evidence table, the number of matching points, possible benign explanations, verification steps performed, the author's position, linked grants, and the grade.
- State coverage: people in scope, people unmatched, papers found, papers with usable data, papers checked, sources that were unavailable, and what remains.
- List open questions that only unpublished records could answer. If the owner wants to request those records, use the records-request-emails skill (`skills/records-request-emails/SKILL.md`) to draft a narrow request. Drafts only: the owner approves the exact text, recipient and any fees before anything is sent.
- Write the report as Markdown or HTML in the working folder.

## Rules
- Public sources only. Never invent or estimate a finding.
- Describe what the data shows, such as "numeric anomaly" or "candidate duplication". Don't call it fraud or misconduct, and don't claim intent, unless an official finding says so.
- Don't name anyone as responsible unless a source does. Being a co-author is not responsibility.
- Don't collect personal details or filter people by political views or personal characteristics.
- Nothing is posted, filed or sent to authors, journals, institutions or the press without the owner's approval.
- Work in batches that save progress, and delete large temporary indexes afterward.
