# Audit one professor

Replace the fictional name before using this on a real public record. Confirm the match before listing papers.

## Prompt

```
Audit the published research and grants of professor Lumen Harbor at Harborview Polytechnic Institute.
Use the research-integrity-audit skill in this repository.
Ask the first-run questions if scope is not already saved in scope.json.
Use public sources only. Do not invent findings.
Describe results as numeric anomalies or candidate duplications.
Do not claim intent or responsibility unless a public source does.
Keep image checks off unless I ask.
Do not post, file, or send anything without my approval.
```

## Commands

```bash
integrity-audit resolve author "Lumen Harbor"
integrity-audit works --author A000000000 --year-from 2018 --year-to 2024
integrity-audit notices --dois-file papers.json
integrity-audit grants --pi "Lumen Harbor" --org "Harborview Polytechnic Institute"
```

`A000000000` is a placeholder. Use the OpenAlex ID returned by `resolve author`.
