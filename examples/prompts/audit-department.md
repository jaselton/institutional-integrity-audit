# Audit a department

## Prompt

```
Audit the Department of Coastal Ecology at Harborview Polytechnic Institute.
Use the research-integrity-audit skill in this repository.
Pull the staff list from the institution's public directory.
Apply the same checks and the same evidence bar to everyone in scope.
Save progress in this folder. Ask me to confirm the resolved people and paper count before the audit starts.
Image checks stay off unless I turn them on.
Nothing is shared without my approval.
```

## Commands

```bash
integrity-audit resolve institution "Harborview Polytechnic Institute"
integrity-audit works --institution I000000000 --year-from 2018 --year-to 2024
integrity-audit hygiene --works papers.json --year-from 2018 --year-to 2024 --source openalex
integrity-audit demo
```

`I000000000` is a placeholder. Use the OpenAlex ID returned by `resolve institution`. The demo uses the fictional Harborview files and does not query the network.
