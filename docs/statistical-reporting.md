# Check p-values

Run a public DOI, PDF or spreadsheet in the [browser](https://jaselton.github.io/institutional-integrity-audit/) or installed app. Choose **Check p-values**. The CLI includes the same Statistical reporting entry in its JSON. Researcher searches alone do not retrieve the text of every publication.

This screen implements the four categories described in the [Asturias Project post](https://x.com/AsturiasProject/status/2139143079517188150). The thresholds, mathematics and prompts here are independently implemented. We could not verify their exact scoring rules. For related work see [statcheck](https://doi.org/10.3758/s13428-015-0664-2). The existing raw-data Welch tests, probability range checks and dated trial history comparisons remain separate.

## How to investigate a result

1. **Check the arithmetic.** Look for adjacent pairs such as `F(1,87) = 7.47, p = .08`. The screen uses a two-sided t, standard normal z, or Pearson r with reported degrees of freedom, or an upper-tail F or chi-square. It compares intervals based on half the last printed unit for each rounded value. A mismatch requires disjoint ranges beyond a numerical tolerance of 1e-10. A separate label shows results entirely on opposite sides of the conventional .05 reference. Compare the values with the paper's actual threshold, sidedness, corrections and model. The calculation cannot validate the data or infer what an author intended.
2. **Check near-threshold mentions.** The descriptive count uses .040 ≤ p < .050 among exact numeric equality reports. Inequalities such as p < .05 are excluded from that count. Mentions may repeat across tables, text or an abstract. These are neither independent tests nor an estimate of p-hacking.
3. **Read the wording.** Marginal significance or trend language prompts a check of the actual estimate, uncertainty and stated decision rule. A wording cue can refer to other work or a negated statement.
4. **Compare with the study plan.** Look for interim analyses, stopping decisions, exclusions, subgroup or exploratory analyses and changed primary outcomes. Check dated protocols, registration history and the full set of analyzed groups. These phrases can describe entirely appropriate procedures. Text alone cannot reveal omitted analyses. Use the trial history check when dated versions are available.

## Inputs and coverage

A CSV or Excel sheet can use the following format. Use `df` for t, r and chi-square, both `df1` and `df2` for F, and no degrees of freedom for z. Optional columns include `tail`, `tails`, `adjustment` and `correction`. Supply ordinary decimal points and explicit unadjusted statistics.

```csv
test,statistic,df,df1,df2,p_value
F,7.47,,1,87,.08
t,2.228,10,,,.05
```

The text parser supports common adjacent test and p-value notation, integer degrees of freedom up to 10,000 (500 for chi-square), and a subset of numerical formats. Unsupported typography, OCR, equations split across pages, fractional degrees of freedom and table layouts can defeat extraction. It skips recognized local adjustment or one-tailed cues. Certain document-wide method cues, including Greenhouse–Geisser and Bonferroni, withhold potential discrepancies even when the cues refer to another test. Always verify corrections manually. The scan stops at 3 million characters or 500 evidence items and withholds discrepancies if truncated. Large or incomplete documents may need separate review.

## Validation examples

A targeted sample of eight open-access psychology papers was selected for testing from Europe PMC results containing marginal significance language. The 210 supported statistics in body paragraphs agreed with independent SciPy tail calculations within 1e-9. This checks arithmetic on extracted pairs. It does not measure sensitivity, specificity, publication quality or population prevalence.

- [Wait time study](https://doi.org/10.3389/fpsyg.2022.990671) — the printed F example above gives approximately .0076 under an ordinary F test. Check the original analysis before interpreting the difference.
- [Bilingual processing](https://doi.org/10.3389/fpsyg.2022.894114) — methods describe corrections. The screen withholds nine comparisons from the discrepancy count in the XML body.
- [Language background](https://doi.org/10.3389/fpsyg.2022.923123) — 22 supported pairs in XML body text. The PDF extraction found fewer pairs.

Use the source cited in each report to confirm results. DOI coverage depends on public services. Private files stay on the device in the browser version. The feature sends no alerts or reports.
