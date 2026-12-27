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

Verify journal name and year on Crossref or OpenAlex before reporting bibliographic details.

## 3. Grants
If grants are included, collect each person's public awards from NIH RePORTER, the NSF Awards API, USAspending and the grants acknowledged on their papers. Link awards to the papers that cite them. Award totals cover the whole grant, not one paper. Mark center and training grants as weak links.

## 4. Numeric checks
Download open-access full text and supplementary data (Europe PMC, the PMC open-access set, or fetchpdf). Start with papers where the person is first or last author.
- Run the seeded-RNG screen on the source data.
- Check spreadsheets for duplicated rows or columns, columns that differ by a fixed offset or ratio, a constant offset and scale across series, a later segment copied from an earlier segment, identical decimal endings, impossible values, and reported means that can't come from the stated sample size.
- Compare the sample count stated in the methods, or shown in a panel such as blot lanes, with the number of points plotted in the corresponding chart. Flag unexplained exclusions.
- Recompute reported statistics from source data when it exists. If only a plot is available, digitize the points and treat the result as approximate. Show how the result changes with and without excluded points.
- Where a suitable public dataset exists, re-run the comparison and report whether the direction and significance agree, with caveats about differences in measurement and cohort.
- Recompute every flag from the original file before keeping it.

## 5. Image checks (optional)
Only run these if the owner asks. Automated image matching produces mostly false alarms, so treat its output as candidates.
- Compare photo panels only (blots, gels, microscopy). Mask text, labels, scale bars, charts and renderings.
- Ignore channel-versus-merge pairs, insets, overlapping matches inside one panel, and Z-stacks or time-lapse series.
- Read the figure legend. A disclosed reuse or a shared control is benign.
- Look at every candidate yourself side by side. If more than half of the top candidates are false alarms, say so and stop scaling that check.
- For a kept candidate, record the year, PMC id or DOI, figure, what each copy is labeled as, and a one-sentence summary of the paper's claim. Note possible benign explanations such as a shared control or an upload mistake. Recheck the pair blind before keeping it.

## 6. Grade
- Strong: reproduced exactly, not disclosed, and feeds a main result.
- Moderate: reproduced, but minor or partly explained.
- Weak: a single statistical signal or an unresolved disclosure.
- Drop: benign, disclosed, or not reproduced.
Rank by grade, then by how clearly the evidence can be shown.

## 7. Report
- One summary chart in the house style, with counts only.
- A breakdown by department when the scope covers more than one.
- One evidence card per kept finding: plain headline, category, impact on the paper's conclusion, DOI, figure or table or source-data location, what was found, the exact transformation or reproduction recipe, a side-by-side evidence table, the number of matching points, possible benign explanations, verification steps performed, the author's position, linked grants, and the grade.
- State coverage: people in scope, papers found, papers with usable data, papers checked, and what remains.
- Write the report as Markdown or HTML in the working folder.

## Rules
- Public sources only. Never invent or estimate a finding.
- Describe what the data shows, such as "numeric anomaly" or "candidate duplication". Don't call it fraud or misconduct, and don't claim intent, unless an official finding says so.
- Don't name anyone as responsible unless a source does. Being a co-author is not responsibility.
- Don't collect personal details or filter people by political views or personal characteristics.
- Nothing is posted, filed or sent to authors, journals, institutions or the press without the owner's approval.
- Work in batches that save progress, and delete large temporary indexes afterward.
