# What changes if a source is removed?

Use this optional [claim worksheet](../templates/claim-impact.md) alongside an [evidence card](../templates/evidence-card.md). Keep the existing [audit rules](audit.md) and finding grade. The grade describes the evidence for a discrepancy. The worksheet describes its consequences for one specific claim.

## Review one link at a time

1. Record why the item was selected. Save the public source, version, exact location and the narrow assertion in your own words. Split background, secondary results and primary conclusions into separate rows.
2. Trace the assertion to the data or passage that supports it. Verify that the cited passage actually supplies that result. A citation in the same paragraph may serve a different purpose.
3. Try the strongest plausible alternative explanation. Check the applicable denominator, rounding, analysis population or use of adjusted estimates. Record the observation that would distinguish the explanations. Drop explained anomalies under the existing rules. Leave unresolved ones open.
4. Look for support that survives removal. Two reviews of one dataset trace to one origin. Check whether the population, endpoint and comparison match. Record unknown when the relevant text is inaccessible.
5. State what remains after removing only that input. For a numerical claim, preserve the analysis method and report both estimates, uncertainty intervals, null value and decision rule. If the model cannot be reproduced, leave the numerical consequence unknown.
6. For each downstream link repeat the passage check. Stop propagation at a different claim, independent support sufficient for that claim, missing evidence or unresolved disagreement. Keep a second review separate until both decisions are recorded. Resolve disagreements with a source and rationale.

## Choose the narrowest supported description

| Observation | Report |
| --- | --- |
| Only a background reference changes | Background source lost. State which result still has direct support. |
| Other matching evidence remains | Describe the surviving evidence and any loss of precision. |
| The only documented support disappears | No support located in the material reviewed. The claim may still be true. |
| A recomputation changes a decision | Give the rule and before/after values. Record any change in direction separately. |
| Evidence is incomplete | State what would resolve the question. |

**Synthetic example.** A trial cites a laboratory paper to explain a mechanism. The trial measures its own outcome. Removing the laboratory paper leaves the mechanism without its cited support. The trial measurements remain. A review that quotes only the trial outcome inherits no demonstrated loss through this path.

**Synthetic numerical check.** A mean difference of +2 with a 95% interval of [+1, +3] becomes +1 with an interval of [−1, +3]. The interval now includes zero. The point estimate remains positive. These invented values illustrate wording only.

## Track corrections and coverage

Record the original notice and affected work separately. Preserve event dates, retrieval dates, which notice a reinstatement addresses and the issuing authority. Count syndicated copies of a notice once. Keep failed lookup, no record found, resolved notice and active notice distinct. Revisit the relevant passage after a correction.

Freeze the eligible set and rule version before calibration. Split by underlying study so versions cannot leak between development and evaluation. Use unchanged controls and known edits. Report recoveries over injected errors and false alarms over controls by check. Separately review a random sample of unflagged eligible originals, recording the seed, misses, unresolved cases and denominator. Exclude unreadable inputs from completed checks and show them as gaps. Report initial agreement before reconciliation. Keep targeted reviews separate from random samples.

Generate totals from the same dated ledger. Label the unit for each count, including unique papers, individual claims, citation paths and verified public corrections. Retain private working notes locally and follow the existing approval process for release.

## Method references

- [Ricardo Pinho’s impact rubric](https://github.com/rpinho/science/blob/90b27d5272b6d976080d103919b1e95ef5fde51d/RUBRIC.md) informed the distinction between importance and consequence. This worksheet applies it to individual claims. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [Adversarial Peer Review](https://github.com/Stunspot/adversarial-peer-review/blob/5aad403ed414eba6c077d835050338a1e245c51c/scripts/audit_case.py) records tests of alternative explanations.
- [Recant](https://github.com/OpenDKG/recant/blob/7d82b65e5e458ae8ffe29b30908529cd156a5f8d/src/verdict.ts) tracks notice history and shared sources.
