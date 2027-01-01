---
name: claim-dependency-review
description: Trace a disputed, corrected or retracted result through a citation chain. Use when asked which later claims lose support or whether the conclusion changes.
license: MIT
---

# Trace a claim

Start with one source, one later assertion and the relevant versions. Use public sources. Keep review notes local. Read docs/claim-impact.md in the repository and copy templates/claim-impact.md once per assertion.

1. Check the notice, its direction, date, scope and subsequent updates. Identify the specific figure, data or statement affected. Record uncertainty if access fails.
2. Read the citing passage with its markers and bibliography. Match the population, comparison, measurement and endpoint. Identify the role of the reference, such as background, method, input data or evidence for a result. Split claims with different roles.
3. Try to disprove dependence. Trace alternative citations to their original datasets. Check whether the later authors measured the outcome themselves. Mark unavailable passages unknown. Track visited work-version and claim pairs to stop loops.
4. Remove the affected input in a copy. Recompute only when the original model and inputs can be reproduced. Record direction, uncertainty and decision separately. An unsupported assertion can still be true.
5. Continue only along a documented reliance on that same result. Stop where support survives or the link is unresolved. Record reviewer disagreement and what would resolve it.

Return a table with one row per link, including claim, source locator, surviving evidence, consequence, uncertainty and next check. Count unique papers separately from paths. End with a plain-language sentence explaining what changed and what survived. Do not infer intent or contact anyone.

## Practice case

A trial cites a withdrawn laboratory paper to motivate a treatment. Its own randomized comparison measures the outcome. A guideline cites only that outcome. The rationale loses a reference. The patient comparison survives and propagation stops before the guideline.
