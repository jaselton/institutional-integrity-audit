---
name: grant-deep-dive
description: Use this when the owner wants a deep review of one grant or of one researcher's grant portfolio, including the papers that cite each award and the records that could fill remaining gaps.
license: MIT
---

# Grant deep dive

Use this for a deep review of one grant or of one researcher's grant portfolio. It builds on the grants step of the research-integrity-audit skill (`skills/research-integrity-audit/SKILL.md`, `docs/audit.md`) and uses the same rules: public sources only, neutral wording, no claims of intent, and nothing sent without the owner's approval.

## 1. Scope
- Record whether the review covers one award (by award number) or one researcher's portfolio, plus the fiscal years (default the full award history).
- For a portfolio, resolve the researcher with ORCID or OpenAlex (`integrity-audit resolve author "Name"`), confirm the affiliation, and check name variants and initials.
- Save progress in the working folder: the award list, the paper-to-award links, and notes on each check.

## 2. Collect awards
- **NIH RePORTER**: search by project number or by PI name and organization. For PI-name lookups, use `integrity-audit grants --pi "Name" --org "Organization" --source nih`. Record the full project number, core project number, activity code, fiscal year, award amount, project start and end dates, organization, PI names, and the abstract or public health relevance text.
- **NSF Awards API**: search by award ID or PI name. For PI-name lookups, use `integrity-audit grants --pi "Name" --org "Organization" --source nsf`. Record the award ID, title, start and expiration dates, obligated and estimated total amounts, institution, PI and co-PIs, and the abstract. Check that the institution filter actually narrowed the results.
- **USAspending**: search prime awards by award ID, recipient or PI keywords, for agencies that NIH RePORTER and NSF don't cover (for example DOD, DOE, NASA, USDA, CDC) and as a cross-check. Pull the award's transaction history and its subawards, including subrecipient name, amount, date and description. The helper CLI does not query USAspending; look that source up separately.
- Also collect award numbers acknowledged on the researcher's papers, including awards from earlier institutions.
- Run the data hygiene checks in `docs/hygiene.md` on the award list: duplicates across sources, page caps, and missing years. For the paper list, use `integrity-audit hygiene --works papers.json`.

## 3. Resolve to core projects
- Group NIH records by core project number, so that application type, support year and suffix (for example 5R01..., -04, S1) don't split one project into several.
- Treat NSF continuing-grant amendments and supplements as part of the same award ID. Link USAspending modifications to the same prime award.
- Keep subawards separate from prime awards, and don't add a subaward to the prime total twice.

## 4. Sum by fiscal year
- Sum obligations by core project and fiscal year, and show the total per project and per year.
- Note where sources disagree on an amount, and which source you used.
- Award totals cover the whole grant, not one paper, one year of one person's work, or one aim. A portfolio total is the sum of whole awards the researcher led or shared, not money they personally received.

## 5. Map papers to awards
- For each paper, collect cited grants from the Europe PMC `grantsList`, Crossref funder metadata, and the acknowledgments and funding statement in the full text.
- Normalize each cited grant ID to its core project number and link it to the award record. Europe PMC `grantsList` is incomplete, so check the acknowledgments by hand when a link matters.
- List papers that cite an award but fall outside its project dates, and awards with no citing papers found. Both are leads to check, not findings.

## 6. Weak links
- Mark center, infrastructure and training grants (P30, S10, T32, UL1 and similar) as weak links. Papers cite them broadly for shared facilities, cores or training support, so the link to a specific research aim is weak.
- Report weak links separately from direct research awards.

## 7. Compare aims with citing papers
- Read the award's stated aims from the abstract or project description.
- For each citing paper, note its topic and whether it falls within those aims.
- Record papers whose topic is clearly outside the stated aims as a question to check, with the aim text and the paper's title side by side. Topic drift across years, shared cores and broad aims are common benign explanations.

## 8. Overlap, changes and oversight
- **Overlapping awards**: compare abstracts and aims across the researcher's awards, and across awards to the same group. Flag pairs with near-identical aims and overlapping dates, and quote the matching text. Related awards can legitimately share aims, for example a parent award and its supplement.
- **Modifications**: list supplements, no-cost extensions, changes of PI or institution, and large changes in annual funding, with dates and sources.
- **Terminations**: check for early end dates, termination notices, or public agency announcements. Record the stated reason if one is public, and don't infer one if it isn't.
- **Oversight**: search the funding agency's Office of Inspector General for audit reports, semiannual reports and enforcement actions that name the award, the recipient or the researcher. Also check ORI findings and agency suspension or debarment notices. Read the source text and quote what it says.

## 9. Recipient exclusions
- Check the recipient institution, and any subrecipient, in SAM.gov exclusions. Record the search date and whether a match is the same entity.
- An exclusion is relevant only if it was active during the award period. Report the dates of both.

## 10. What public award data can and can't show
- Public award data shows structure: who received an award, when, how much was obligated, which subawards were reported, and which papers cite it.
- It does not show how the money was spent. Invoices, payees, budget categories, effort and expenditures are not in these datasets, and subaward reporting is often incomplete.
- Describe gaps as gaps. Don't treat a missing record as a problem.

## 11. Report
- A table of awards: core project number, agency, activity code, fiscal years, total, recipient, PI role, weak-link flag, and number of citing papers.
- Funding by fiscal year, as a chart in the house style (`docs/chart.md`) if useful. Render it with `integrity-audit chart spec.json --out chart.svg`.
- A paper-to-award table with the source of each link.
- One evidence card per kept lead: the award, what was found, how it was reproduced, the source URLs, possible benign explanations, and the grade (strong, moderate, weak, or dropped).
- State coverage: sources checked, awards found, papers linked, and what remains.

## 12. Records that could fill the gaps
List the open questions and the records that could answer them, such as the award file, progress reports, budget and expenditure records, payment records, subaward agreements, and conflict-of-interest disclosures. Use the records-request-emails skill (`skills/records-request-emails/SKILL.md`) to turn each gap into a narrow draft. Drafts only: the owner approves the exact text, recipient and any fees before anything is sent.
