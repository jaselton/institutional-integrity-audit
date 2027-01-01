# Related work

This project is an independent set of audit instructions and helper tools. It does not copy images, text, or findings from the projects below. The links are here so a reader can see public examples of careful evidence presentation.

- [audit.science](https://audit.science/) rechecks images, data, and calculations, and presents each finding with a plain-language headline, the figure or source-data location, the transformation, and an impact label.
- [Blacklight: papers that report RNG data](https://blacklight.science/posts/papers-report-rng-data/) shows seeded-RNG matches as a side-by-side table of reported versus regenerated values, with a short reproduction recipe, and excludes legitimate uses such as simulations and plot jitter.
- [Strange Models: reused images in cancer papers](https://strangemodels.com/cancer/) describes a side-by-side review of reused image candidates, including cropped, flipped, rotated, and recolored matches, and notes benign explanations such as shared controls or upload mistakes.
- [/duped/](https://rtrd.dev/duped/) presents duplicate figure pairs with year, PMC id, figure, labels, a one-sentence claim summary, and a multi-stage verification that includes a blind re-check.

The seeded-RNG screen in this repository calls [rngdetect](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector) from the Metascience Observatory (Apache-2.0). Paper and supplement download can use [fetchpdf](https://github.com/The-Metascience-Observatory/fetchpdf).

Public bibliographic and grant data come from [OpenAlex](https://openalex.org/), [Crossref](https://www.crossref.org/), the [NSF Awards API](https://www.research.gov/common/webapi/awardapisearch-v1.htm), and [NIH RePORTER](https://reporter.nih.gov/).

See [method credits](method-credits.md) for the six offline evidence checks, including pinned upstream revisions and license links.
