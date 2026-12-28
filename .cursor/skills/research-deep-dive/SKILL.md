---
name: research-deep-dive
description: Use this when the owner wants a deep review of a single paper or of one researcher's body of work, with an evidence card for each verified finding.
license: MIT
---

# Research deep dive

Use this for a deep review of a single paper or of one researcher's body of work. It applies the checks in the research-integrity-audit skill (`skills/research-integrity-audit/SKILL.md`, `docs/audit.md`) in more depth to a narrow scope, and uses the seeded-RNG screen in `docs/rng.md` (`integrity-audit rng`) for the generator screen. The same rules apply: public sources only, neutral wording, no claims of intent, and nothing sent without the owner's approval.

## 1. Scope
- Record whether the review covers one paper (by DOI) or one researcher, plus the publication years for a researcher.
- For a researcher, resolve the person with ORCID or OpenAlex (`integrity-audit resolve author "Name"`), confirm the affiliation, and pull their papers (`integrity-audit works --author A000000000`), including work from before they joined their current institution. Record their author position on each paper and leave out large consortium papers.
- Skip theory and proof papers. Only data-based work can be checked.

## 2. Read the paper
- Read the full paper and all supplements, including source-data files, code and data-availability statements. Use Europe PMC, the PMC open-access set, or fetchpdf to download them.
- Verify the journal name, year and author list on Crossref or OpenAlex before reporting bibliographic details.
- Note the main claims, the stated sample sizes, the statistical tests, and any exclusions or corrections described in the text.

## 3. Known record
- Check Retraction Watch data via Crossref (`integrity-audit notices --doi DOI` or `--dois-file papers.json`), Crossref update notices, PubPeer, and ORI findings. Read each notice itself.
- Treat a rate-limit response or other lookup error as a failed lookup to retry, never as "not found." If a publisher page blocks the notice text, try an archived copy, an institutional repository or the published abstract, and record any notice you still can't read as unverified.
- Note who a notice holds responsible, whether it was later rescinded, and any public response from the authors. Keep honest-error and failed-replication notices separate from image or data problems.

## 4. Sample counts
- Compare the sample count stated in the methods, or shown in a panel such as blot lanes, with the number of points plotted in the corresponding chart or listed in the source data. Use `integrity-audit samples --stated N --plotted N --excluded N`.
- Flag unexplained differences, and note any exclusions the paper discloses.

## 5. Reported statistics
- Recompute reported statistics, including p-values, from the source data when it exists. Use the test the paper names. When the comparison is a two-group Welch t-test, use `integrity-audit stats path/to/table.csv --group-col group --value-col value --group-a control --group-b treated`.
- If only a plot is available, digitize the points and treat the result as approximate.
- Show how the result changes with and without excluded points.

## 6. Source-data checks
Check spreadsheets and tables with `integrity-audit sheets path/to/table.csv` for:
- duplicated rows or columns;
- blocks of values repeated across sheets of the same workbook, especially under different condition labels;
- columns or series that differ by a fixed offset or ratio, or by a constant offset and scale;
- a later segment copied from an earlier segment;
- identical decimal endings across supposedly independent values;
- impossible values, and reported means that can't come from the stated sample size;
- a replicate that is exactly the average of the other two in its group, within rounding, repeated across several groups or along a whole series;
- leftover formulas in cells presented as measurements, such as `RAND`, `RANDBETWEEN` or `RANDARRAY`, or a formula deriving one supposedly independent value from another.
For a workbook, run `integrity-audit sheets path/to/workbook.xlsx` so every worksheet is checked, including horizontal runs, row 1, hidden sheets, hidden rows and hidden columns, midpoint-replicate patterns, and leftover formulas. The command reports real cell references and nearby labels, and lists empty or chart sheets that were skipped. Rule out repeated axes, index rows, shared controls, covariates reused across panels, unit conversions, values that are equal by definition, a column or row that is labeled or used as a mean, low-precision integers that land on a midpoint by chance, and ordinary summary formulas such as a labeled mean or standard deviation. Recompute every flag from the original file before keeping it, and record the exact transformation that reproduces it.

## 7. Seeded-RNG screen
- Run the seeded-RNG screen in `docs/rng.md` on the source data, then tables and figures. Use `integrity-audit rng path/to/source-data --margin-bits auto`.
- Regenerate every hit and check it for a disclosed legitimate use, as that document describes. To check a claimed recipe against a table, use `integrity-audit rng-recipe`.

## 8. External comparison (optional)
- Where a suitable public dataset exists, re-run the paper's comparison and report whether the direction and significance agree.
- State caveats about differences in measurement, cohort, time period and definitions.

## 9. Image checks (optional)
Only if the owner asks, follow the image checks in `docs/image-checks.md`.

## 10. Chart-trace checks
Compare plotted traces in the paper's charts, such as kinetic curves, spectra, flow-cytometry histograms and survival curves, following `docs/chart-traces.md` and the chart-trace checks in `docs/audit.md`. Use the source data when it exists. Isolate each trace, look for shifted, stretched, flipped or recolored copies, and rule out shared controls, smooth fitted curves that look alike by nature, and reuse the legend discloses. Look at every candidate overlaid and side by side. Treat a match taken only from a plot image as approximate.

## 11. Across a researcher's papers
- Look across the researcher's papers for repeated patterns: the same anomaly in several papers, reused data or panels presented as new, or the same sample described differently in different papers.
- Note whether a pattern appears in papers where the researcher is first or last author, or only as a middle co-author. Being a co-author is not responsibility.
- Check linked grants with the grant-deep-dive skill (`skills/grant-deep-dive/SKILL.md`) if the owner wants funding context.

## 12. Grade and evidence card
Grade each kept finding as in `docs/audit.md`: strong, moderate, weak, or dropped.

Write one evidence card per kept finding:
- plain headline and category;
- DOI, and the figure, table or source-data location;
- what was found, and the exact transformation or reproduction recipe;
- a side-by-side evidence table and the number of matching points;
- impact on the paper's conclusion;
- possible benign explanations;
- verification steps performed, and notices or author responses;
- the author's position, linked grants, and the grade.

## 13. Report
- For one paper, the evidence cards and a short summary of what was checked and what couldn't be checked.
- For a researcher, a summary chart in the house style (`docs/chart.md`, `integrity-audit chart`) with counts only, the evidence cards, and coverage: papers found, papers with usable data, papers checked, sources that were unavailable, and what remains.
- List open questions that only unpublished records could answer, and use the records-request-emails skill (`skills/records-request-emails/SKILL.md`) if the owner wants a draft request.
