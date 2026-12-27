# Seeded-RNG screen

Finds values that match the output of a common random-number generator at a common seed, such as NumPy seed 42 or R set.seed(123).

This repository does not copy the detector. It calls the upstream `rngdetect` tool and credits it.

## Setup
1. Install the open-source rngdetect from https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector (Apache-2.0) and read its README and docs/generators.md. fetchpdf (https://github.com/The-Metascience-Observatory/fetchpdf) downloads papers with their supplements.
2. Start with the small trial index from the README. The full index is about 12 GB, so check free disk space first.
3. Make the README's test figures and confirm they are detected before screening real papers.

## Screen
1. Screen source-data spreadsheets first, then tables and figures.
2. For a batch, use `--margin-bits auto` so a large set doesn't collect chance hits. Cap the time spent per paper.
3. Regenerate every hit with `rngdetect verify` and compare it digit by digit. Record the generator, seed, number of matching values, and the figure or table. Keep the input file's hash.
4. Read the paper for a legitimate use: disclosed simulation, power analysis, plot jitter, imputation, randomized allocation, bootstrap or permutation tests, or labeled synthetic data. Drop those. If it's unclear, grade it down.
5. Most matches in published screens are legitimate. Exclude those before writing an evidence card.

The helper command is:

```bash
integrity-audit rng path/to/paper-or-spreadsheet --margin-bits auto
```

To check a claimed recipe against a table, without replacing rngdetect:

```bash
integrity-audit rng-recipe examples/example-university/data/rng_series.csv --generator python --seed 123 --loc 10 --scale 2 --decimals 4
```

## Limits
Seeds and generators outside the index are missed, and rounded, mixed or edited values can slip through. A miss is not proof the data is clean. Treat published lists such as Blacklight and the Metascience Observatory findings as leads to reproduce.

Report a hit as "values match seeded RNG output and are not disclosed as simulated." A match shows where the numbers came from, not intent. Show a side-by-side table of reported versus regenerated values and a short reproduction recipe.
