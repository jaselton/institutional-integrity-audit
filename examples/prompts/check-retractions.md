# Check for retractions and corrections

## Prompt

```
Check these DOIs for public retraction and correction notices.
Use OpenAlex is_retracted and Crossref updates, including Retraction Watch records.
Read the notice text itself. Record who the notice holds responsible, whether a notice was later rescinded, and any public author response.
Keep honest-error and failed-replication retractions separate from image or data problems.
A missing flag is not proof that no notice exists.
Treat a rate-limit response or other lookup error as a failed lookup to retry, never as "not found."
Report any DOIs still unresolved. Count papers with no DOI and DOIs registered outside Crossref separately.
If a publisher page blocks the notice text, try an archived copy, an institutional repository or the published abstract, and record any notice still unreadable as unverified.
```

## Commands

```bash
integrity-audit notices --doi 10.5555/example.university.fictional.001
integrity-audit notices --dois-file examples/example-university/papers.json
```

The Example University DOIs are fictional. A live lookup will not find a real notice for them. Use a real public DOI when you are checking an actual paper, and still read the notice.
