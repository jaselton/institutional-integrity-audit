# Publication history

[Run the browser app](https://jaselton.github.io/institutional-integrity-audit/) and expand **Publication history** to try eight public papers. Inspired by [The Asturias Project](https://asturiasproject.com/methods.html#retraction-tracker) and its [Built on Sand study](https://asturiasproject.com/methods.html#built-on-sand). These are our own screening rules. The example uses selected public bibliographic facts and identifiers. Source terms apply.

## Reproduce a review

1. Search a public DOI or confirm an author profile. Choose **Publication history** in the report to isolate 12 checks. Expand any row to inspect evidence. A gap means the required material was unavailable. A checked row only covers the inputs shown.
2. **Save JSON** after each visit. To compare, open **Private file** and select those reports together, oldest first. The browser combines DOI records and compares dated versions by source. Later paper fields take precedence. Use the same scope, review the joined evidence, and keep the originals. Do not mix partial reference records with complete profiles. The same resource has one observation per UTC date. No background crawling, tracking, automatic storage or file uploads.
3. For other evidence, start from [the example JSON](../examples/history.json). Supply only relevant arrays. Dates use YYYY-MM-DD and timestamps use consistent UTC ISO format. Select the JSON files together in Private file. Keep total size under 25 MB. Use unique DOI and award keys. Use one adjudicated record per review and one current record per trial. Private PDFs and spreadsheets retain their existing checks. They cannot establish historical observations by themselves.
4. The installed engine accepts the same records.

```python
import json
from pathlib import Path
from integrity_audit.history import combine, evaluate

records = combine([json.loads(Path("examples/history.json").read_text())])
print(json.dumps(evaluate(records), indent=2))
```

## Inputs and interpretation

| Screen | Evidence and limits |
| --- | --- |
| Version changes | DOI reports save Crossref title, authors and available abstract. For suitable open Europe PMC articles, selected results, findings, discussion and conclusion sections have SHA-256 fingerprints. Use papers[].versions with at, source and fields (string map). Compare consecutive same-source fields after case and whitespace normalization. A hash change requires reading both texts. Add notice to the newer version for an explanation. |
| Retraction coverage | DOI queries check publisher and Retraction Watch updates via Crossref, MED publication types via Europe PMC and OpenAlex flags when available. False means no flag in that returned feed. Missing means unavailable. Feeds can overlap. A title label or a disagreement merits checking the journal. No finding of concealment. |
| Disappearing records | The browser saves a DOI's Crossref endpoint status when available. For publisher pages, PDFs or datasets supply papers[].resources as a map of URL to date to numeric HTTP status. A prior 200 and two subsequent 404/410 dates at least two days apart without recovery qualify. A block or timeout alone never qualifies. Check mirrors and journal migrations. |
| Notice classification | Group updates by notice DOI. Review conflicting retraction and correction labels, including supplied notice titles. Verify which article the notice actually addresses. |
| Unmatched trials | Supply trials from a defined completed cohort, with completion date, search cutoff, posted result status, publications and comparable primary and reported outcome IDs. Missing matches can reflect publication delay, incomplete searches or changed terminology. No effect direction is inferred. |
| Citations after retraction | Compare first publication against an unambiguous retraction date plus six calendar months. Set replaced true for replacements. DOI reports check retracted references and, where available, first linked JATS paragraph (up to 1,500 characters). Date conflicts remain unresolved. Add citations with target, citing, published and optional context for a wider review. Wording hints are not judgments of endorsement or dependence. |
| Grant portfolio | Crossref acknowledgments and fallback MED grants for DOI searches. Author scans use available Crossref metadata. Supply verified awards with matching id, year and usd. Count each award-year once across papers, excluding conflicting amounts. Verify against award records. This total is neither attributable cost nor damages. |
| Unlinked notices | Supply notices with doi and title. Compare normalized paper titles at least 25 characters long and long matches followed by bibliographic text against missing DOI links. Verify candidate versions. |
| Paper mill and batch signals | Supply notice wording in paper.reason for explicit paper mill or compromised review language. Also group at least three retractions in one venue on one date. Check negations, administrative batches and later reversals. |
| Repeat authors | On retracted papers, match ORCID or full name ignoring periods plus at least one shared coauthor. Confirm with affiliations and source documents before attributing any role. |
| Matched citation trends | Combine papers with matching venue and publication year and counts keyed by year. Compare the change in yearly citations from the year before retraction to the year after versus mean peer change. Exclude replacements, same-year retractions and missing counts. Verify complete years, controls, discipline and article type before drawing conclusions. |
| Independent calibration | Supply reviews with unique method and id, separate reviewer, boolean flag and reference. Inspect errors, sensitivity and specificity by method. Undefined rates are null. Blind reviewers to flags, sample positive and negative cases, resolve disagreements independently. A separate label alone cannot guarantee independence. |

## Real-record check

The [example](../examples/history.json) uses selected Crossref, PubMed via Europe PMC and OpenAlex fields. It omits most authors and awards. Repeat observations of one Crossref title minutes apart agree. One day of availability cannot establish disappearance.

- [Lancet paper](https://doi.org/10.1016/S0140-6736(20)31180-6) and [notice](https://doi.org/10.1016/S0140-6736(20)31324-6) show different update labels for one DOI. The linked [NEJM notice](https://doi.org/10.1056/NEJMc2021225) and Lancet notice are negative controls for unlinked matching.
- [PMC12397397](https://pmc.ncbi.nlm.nih.gov/articles/PMC12397397/#CR12) cites [the earlier NEJM paper](https://doi.org/10.1056/NEJMoa2007621). The date screen places it after the buffer. The example leaves reliance unclassified.
- [NCT04280705](https://clinicaltrials.gov/study/NCT04280705) has a matching recovery outcome and [linked publication](https://pubmed.ncbi.nlm.nih.gov/32445440/). The example includes two acknowledged award identifiers without dollar estimates.
- [SCIPIO](https://doi.org/10.1016/S0140-6736(11)61590-0) had 135 then 38 OpenAlex citations in 2018 and 2020. [Peer one](https://doi.org/10.1016/S0140-6736(11)61215-4) had 73 then 58 and [peer two](https://doi.org/10.1016/S0140-6736(11)60698-3) had 33 then 38. The relative change is −92 citations. Two peers cannot establish causation. The replaced PREDIMED article is excluded.
- Five Crossref labels are compared with PubMed. This is an index agreement exercise. It does not measure independent human validation or general accuracy. Controlled tests exercise missing links, unavailable resources, trial omissions, coordinated batches, changes and reviewer errors without presenting invented events as real findings.
