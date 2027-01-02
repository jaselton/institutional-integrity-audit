# Use the browser edition

[Open Institutional Integrity Audit](https://jaselton.github.io/institutional-integrity-audit/) in a modern browser with JavaScript and WebAssembly. Wait for **Ready**. The first visit downloads the Python runtime, PDF reader, checks and fictional exercise from GitHub Pages. No account, installation or API key is required. Click **Try a sample paper** for the quickest tour.

## Choose the right input

- **Public DOI** sends the query to Crossref, OpenAlex and Europe PMC as applicable. The browser checks references, metadata and notices, and tries to retrieve an open article with the same DOI. Missing or inaccessible records remain gaps. Verify ambiguous matches and notice direction.
- **Public researcher** sends the name to OpenAlex. Confirm a profile using the affiliation, ORCID and listed count before screening publications. Optional award queries use NIH and NSF. Public services may block cross-origin requests, throttle requests or change their data. Large sets may exceed the ten-minute browser limit. Retry on the [installed toolkit](automatic-intake.md) if access is limited.
- **Private file** reads a PDF, CSV, TSV, XLSX or XLSM up to 25 MB into browser memory. No file, filename, DOI or extracted content goes to an API. File mode has no online lookup option. To check a public DOI, start a separate public search. The app has no analytics, file storage or upload endpoint. Loading the page still contacts GitHub Pages. Use a trusted device and browser. Your extensions and any downloaded reports are outside the app’s control.

The browser reuses the toolkit's Python spreadsheet and record checks via Pyodide. See [recognized column names](automatic-intake.md#recognized-fields). The browser PDF reader uses PDF.js to scan text and infer candidate tables from aligned columns. Verify extracted values, page locations and table boundaries. Complex layouts, scanned pages, missing fonts and encrypted files may prevent extraction. There is no OCR. Optional image matching compares exact grayscale pixels under quarter turns and reflection, excluding tiny, oversized, uniform or unsupported images. Check captions and shared controls. The external rngdetect executable requires a local installation.

## Read the report

Review rows are leads. Gaps indicate missing evidence or checks that could not finish. Checked and off refer to individual operations. Each paper can generate several rows. The counts are neither misconduct findings nor independent validations of a paper. Expand a row for evidence and underlying data. Save JSON downloads the entire report, including any private identifiers and extracted values. Print uses the current view. Clear reloads the workspace and discards the in-memory report. Close the tab after handling sensitive inputs.

## Next steps

Both the browser and the installed interactive app include five actions on completed reports. Select **Next steps** beside the filters or scroll below the checks. No account, referral or payment is required.

1. **Review the evidence.** Select a check and inspect its original data. Record a source location, a verified observation and alternative explanations. Notes stay with that check until you clear or rerun. Saving the evidence note includes the automated summary, which can contain private information.
2. **Request clarification.** Choose a recipient and generate an editable letter from the selected check and your notes. Private filenames are omitted. Add only details you can share.
3. **Prepare a concern report.** Choose the appropriate institution, journal or oversight route. Check the linked office’s scope and privacy terms yourself. Edit the draft and save it locally. Nothing is filed. Generating a fresh draft replaces edits.
4. **Follow the funding.** Review Crossref funding statements when available or enable NIH and NSF lookups before confirming a public researcher. External searches open separately without prefilled report data. Verify each match against the award and publication. Save your funding notes separately.
5. **Request a MaRQUE review.** This optional commercial introduction opens an email draft to the founder’s company. Only a fixed subject and generic message are supplied. Your email provider may save drafts. If sent, your sender identity and signature may be visible. Keep sensitive material out of email. Seek qualified counsel for legal questions.

The actions do not change the JSON or printed report. Drafts stay in memory unless downloaded or copied. External sites receive ordinary browser traffic when opened. Input changes, a new run or a reload discard unsaved work.

## Rebuild or test

From a checkout with Python 3.11 and Node 22 or newer, create and activate a virtual environment and run these commands.

```sh
python -m pip install -e . playwright
python -m playwright install chromium
npm ci --prefix web --ignore-scripts
python web/build.py
python -m http.server 8731 --bind 127.0.0.1 --directory web/dist
```

In a second terminal in the same environment run `python web/smoke.py http://127.0.0.1:8731/`. The test takes the browser offline after startup, checks synthetic files, asserts zero new requests and verifies report exports. It then reconnects for public author and DOI queries. Live data and service availability vary. To test a deployment pass its full URL ending in a slash. Set CHROME to an installed Chromium browser path if needed.

The Pages publishing source is the root of the separate gh-pages branch. Only the generated contents of web/dist belong there. Rebuild and rerun the smoke test when updating application code. The app serves its own dependencies. [Licenses and source links](https://jaselton.github.io/institutional-integrity-audit/credits.html) · [Method credits](method-credits.md)

## Country flags

In a public DOI or confirmed researcher report, choose **Country flags**. Open a country to see its papers, listed institutions and OpenAlex source links. The DOI lookup requests the target work's authorships from OpenAlex. Private files trigger no country lookup.

A review flag means at least one distinct work in that group carries an OpenAlex retraction marker. Verify the publisher notice and reason. Each work counts once per affiliated country, so country totals overlap. The incomplete count includes missing institution codes and potentially truncated author lists. Coverage is limited to returned records. These are institutional locations on publications, not individual nationality or country error rates. The same evidence thresholds apply everywhere.
