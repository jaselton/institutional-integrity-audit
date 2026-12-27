# Grant deep dive

Replace the fictional name and award number before using this on a real public record. Confirm the investigator before linking an award to a paper.

## Prompt

```
Run a grant deep dive on award HV-2019-014, or on professor Lumen Harbor's grant portfolio at Example University.
Use the grant-deep-dive skill in this repository.
Resolve the researcher with OpenAlex if this is a portfolio review.
Collect NIH and NSF awards with integrity-audit grants, then look up USAspending separately.
Map papers that cite each award. Mark center and training grants as weak links.
Award totals cover the whole grant, not one paper.
List open questions that only unpublished records could answer.
If I want a records request, draft it only. Do not send anything until I approve the exact text, recipient and fees.
```

## Commands

```bash
integrity-audit resolve author "Lumen Harbor"
integrity-audit grants --pi "Lumen Harbor" --org "Example University"
integrity-audit works --author A000000000 --year-from 2018 --year-to 2024
integrity-audit hygiene --works examples/example-university/papers.json --year-from 2018 --year-to 2024 --source example-university-papers
```

`A000000000` is a placeholder. The Example University names and award IDs are fictional. Live `grants` lookups will not find these synthetic awards. A fictional grant deep-dive summary is in `examples/example-university/grant-deep-dive-summary.md`.
