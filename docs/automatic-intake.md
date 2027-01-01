# Investigate a record or file

Install from the [quick start](../README.md#quick-start), then run `integrity-audit app`. The app opens in a browser on the same computer. If the browser does not open, copy the local address printed in the terminal. Stop it with Ctrl+C. The app runs one request at a time and stops a browser request after ten minutes. Use the CLI for longer runs.

## Try a fictional example

Select **Upload a file**, choose [practice-paper.pdf](../examples/evidence/practice-paper.pdf) and run checks. Open the probability and sample count rows. The test paper deliberately prints a probability above one and reports 20 observations with 17 plotted. With image comparison enabled, the two synthetic panels match under a quarter turn. The caption explains why. A real case needs the same context check.

![Example local report with the fictional PDF](automatic-report.png)

Use the filters to see leads, missing evidence, completed checks or disabled options. Expand any row to inspect the result. Counts represent report entries. Several can describe one paper. Print the current view or save the complete JSON report. The latter can contain input filenames, publication IDs, extracted values and details of findings. Keep it private until reviewed.

## What runs

- **DOI** — Crossref metadata, deposited references and funding metadata, DOI and field comparisons, record hygiene, notice direction and OpenAlex/Crossref status. Missing or incomplete references stay visible. A unique open Europe PMC copy with matching DOI enables paragraph and rectangular table checks. Merged tables and uncertain matches stay unresolved. Figures and supplements require separate inputs. Field differences can arise from editions, initials and journal abbreviations.
- **Researcher** — Review up to 15 OpenAlex matches. Compare the profile ID, ORCID, affiliation and listed count before selecting one. The toolkit checks distinct publication coverage against the index total, duplicates, year gaps and notices for indexed DOIs. The existing works helper stops at 10,000 records or earlier on service limits. These are publication metadata screens. Supply individual papers to examine their contents. Optional NIH and NSF searches are name matches requiring independent confirmation. A name match cannot tie a particular award to a study.
- **PDF** — Extract readable text and ruled tables page by page using pdfplumber. Scan DOI candidates and explicit out-of-range p-values. Each extracted table goes through spreadsheet screening. Images are off by default. On approval, PDFium and Pillow compare exact grayscale pixels under rotations and reflections. Uniform images, sides under 32 pixels and images over eight million pixels are excluded. Inspect logos and disclosed shared controls. No OCR, arbitrary crop detection or inference of causal dependence.
- **CSV, TSV, XLSX or XLSM** — Run existing sheet checks on the file, including duplicate or transformed series, impossible values, midpoint patterns, workbook formulas and cross-sheet comparisons. No macros are executed. Additional checks use the field rules below. CSV and TSV must use UTF-8. Legacy XLS is unsupported. Uploads are limited to 25 MB. Workbook limits are 100 MB expanded and two million rectangular grid cells per worksheet. For large or unfamiliar files start in an isolated environment.
- **Optional RNG** — The existing rngdetect adapter runs on supplied spreadsheets and extracted tables when installed. Inspect results against disclosures of simulation, imputation and randomization. An absent tool is a gap.

## Recognized fields

The general numeric checks need no special field names. These additional rules apply when matching columns exist. Case, spaces and punctuation in headings are normalized. Check the extracted header, table alignment, missing values and precision against the original. A spreadsheet can lose trailing zeros in storage.

| Fields | Additional check |
| --- | --- |
| group and value, measurement or score | Exploratory Welch test for exactly two groups without obvious pairing columns. Confirm independence and exclusions before interpreting. |
| stated, plotted | Count mismatch. Optional excluded and exclusion_explained fields allow a documented reconciliation. |
| n, binary_mean, sd or n, mean, sd with model set to unweighted-binary-sample | Binary consistency with the supplied precision. An ordinary mean is insufficient to infer a binary outcome. |
| doi with optional title, first_author, year, venue or journal | Bibliography hygiene. Online mode adds public record comparisons and notices. |
| trial, date, key, measure, role, time_frame | Compare consecutive dated lists by stable endpoint key. Check dates, completeness and endpoint matching independently. |

If the required fields are absent, the app cannot infer these analyses. The [specialized evidence commands](evidence-checks.md) still handle prepared inputs, including search logs and local notice ledgers. Human review remains necessary for paper selection, claim dependence, record requests and final conclusions.

## Privacy and reproducibility

Public searches send the query and relevant public identifiers to [OpenAlex](https://help.openalex.org/api/authentication/), [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) and, for article retrieval, [Europe PMC](https://europepmc.org/RestfulWebService). Optional grant searches use NIH and NSF. Service availability and index contents change. Set OPENALEX_API_KEY in your shell if needed. Keep credentials out of reports.

The browser communicates with a server bound to 127.0.0.1. Do not expose it on a public interface. File mode uses temporary local storage and deletes the working copy on completion. Online file lookup sends extracted DOI candidates, which can reveal the subject matter. Leave it disabled for confidential records. No upload is sent to a model. Do not install untrusted executables on the search path. Reports include a timestamp and a file SHA-256 when applicable. Save the input version and report together.

## Command line

```bash
integrity-audit investigate "10.1371/journal.pmed.1000097"
integrity-audit investigate "Example Researcher"
integrity-audit investigate --file examples/evidence/practice-paper.pdf --allow-images
integrity-audit investigate --file examples/example-university/data/offset_scale.csv
```

After inspecting a name search, repeat with `--author-id` followed by the selected OpenAlex ID. Add `--grants` to include award searches. Use `--online` only to allow file DOI lookups. Standard output is JSON. A completed report can contain gaps and reviews. Run `python -m unittest tests.test_intake` after installation to reproduce the offline checks.
