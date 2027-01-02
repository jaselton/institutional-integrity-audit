"""One investigation per input. The browser and CLI share this dispatcher."""
from __future__ import annotations

import csv
import hashlib
import html
import math
import re
import tempfile
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

from defusedxml.ElementTree import fromstring

from . import rng, history
from .errors import AuditError
from .grants import lookup_grants
from .http import add_query, request_json
from .hygiene import check_works
from .ids import DOI_RE, normalize_doi
from .notices import check_notices
from .significance import Screen
from .openalex import affiliation_flags, list_works, resolve_author
from .review import binary, compare_reference, trial
from .sheets import check_spreadsheet, load_table
from .stats import compare_sample_counts, recompute_from_table
from .xlsx import list_xlsx_sheets, read_xlsx_grid

EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xlsm", ".pdf"}
MAX_BYTES = 25 * 1024 * 1024


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()
                if k not in ("command", "crossref_error", "stderr", "path", "file")}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def extract_dois(text):
    for match in DOI_RE.finditer(text):
        doi = match.group().lower().rstrip(".;:")
        while doi.endswith(")") and doi.count("(") < doi.count(")"):
            doi = doi[:-1]
        if DOI_RE.fullmatch(doi):
            yield doi


def heading(s):
    return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")


def compare_citation(ref, record):
    """Preserve raw fields, isolating plausible style differences for later inspection."""
    decision = compare_reference({"cited": ref, "record": record})
    styles = []
    for field in ("title", "first_author", "venue"):
        if field not in decision["differences"]:
            continue
        a, b = ref[field], record[field]
        if field == "title":
            def comparable(value):
                value = html.unescape(re.sub("<[^>]+>", "", value))
                return " ".join(value.casefold().split()).rstrip(".").replace("’", "'")
            equivalent = comparable(a) == comparable(b)
        elif field == "first_author":
            surname = re.sub(r"^(?:[A-Z]\.?\s*){1,4}\s+", "", a.strip())
            equivalent = surname.casefold().replace("’", "'") == b.casefold().replace("’", "'")
        else:
            def words(value):
                return [w for w in re.findall(r"\w+", value.casefold())
                        if w not in {"of", "and", "the", "in"}]
            x, y = words(a), words(b)
            equivalent = len(x) == len(y) and len(x) >= 2 and all(
                v.startswith(u) for u, v in zip(x, y))
        if equivalent:
            styles.append(field)
            decision["differences"].remove(field)
    if styles:
        decision["possible_style_variants"] = styles
        if not decision["differences"]:
            decision["status"] = "gap" if decision["missing"] else "style"
    return decision


class Audit:
    def __init__(self):
        self.entries = []
        self.report = {"created": datetime.now(timezone.utc).isoformat(), "checks": self.entries}
        self.refs = []
        self.identifiers = {}
        self.outcomes = {}
        self.screen = Screen()
        self.oa, self.med, self.catalog, self.contexts = {}, {}, {}, {}
        self.body_fields = {}

    def add(self, name, summary, details=None, state="checked"):
        self.entries.append(dict(check=name, summary=summary, state=state, details=details))

    def gap(self, name, why):
        self.add(name, why, state="gap")

    def attempt(self, name, fn):
        try:
            return fn()
        except Exception as exc:
            # Remote exceptions and parser messages can include credentials or file text.
            self.gap(name, f"Could not complete this check ({type(exc).__name__}). Check the source or retry.")
            return None

    def finish(self):
        if not any(e["check"] == "Statistical reporting" for e in self.entries):
            self.screen.emit(self)
        self.report["counts"] = dict(Counter(e["state"] for e in self.entries))
        self.report["limits"] = ("Screening only. Read the source and test alternative explanations. "
                                 "A notice or numeric flag does not establish misconduct or loss of a conclusion.")
        return clean(self.report)

    def scan_text(self, text, location):
        self.screen.scan(text, location)
        for doi in set(extract_dois(text)):
            self.identifiers.setdefault(doi, []).append(location)
        hits = [m.group() for m in re.finditer(r"(?i)\bp\s*[=<≤>]\s*-?(?:\d*\.)?\d+(?:e[+-]?\d+)?", text)
                if not 0 <= float(re.search(r"-?(?:\d*\.)?\d+(?:e[+-]?\d+)?", m.group(), re.I).group()) <= 1]
        if hits:
            self.add("Probability range", location + " · verify extracted values", hits, "review")

    def notices(self, dois):
        if not dois:
            return
        metadata = {}

        def fetch(url, **kwargs):
            data = request_json(url, **kwargs)
            if url.startswith("https://api.crossref.org/works?"):
                for item in data.get("message", {}).get("items", []):
                    metadata[normalize_doi(item.get("DOI"))] = item
            return data

        result = self.attempt("Public notices", lambda: check_notices(list(dois), quiet=True, fetch=fetch))
        if result is None:
            return
        papers = result["papers"]
        self.catalog.update(metadata)
        alerts = [p for p in papers if p["updates"] or p["is_retracted"]]
        self.add("Public notices", f"{len(alerts)} of {len(papers)} identifiers have flags or updates",
                 alerts, "review" if alerts else "checked")
        unresolved = [p["doi"] for p in papers if p["crossref_status"] != "found"
                      or p["openalex_status"] != "found"]
        self.add("Index coverage", f"{len(unresolved)} incomplete across Crossref and OpenAlex",
                 papers, "gap" if unresolved else "checked")
        targets = {doi: item["update-to"] for doi, item in metadata.items() if item.get("update-to")}
        if targets:
            self.add("Notice direction", "These records describe updates to other works", targets, "review")
        pairs = []
        for ref in self.refs:
            item = metadata.get(ref.get("doi")) or {}
            record = {"doi": item.get("DOI"), "title": (item.get("title") or [None])[0],
                      "first_author": (item.get("author") or [{}])[0].get("family"),
                      "year": str(((item.get("published") or {}).get("date-parts") or [[""]])[0][0]),
                      "venue": (item.get("container-title") or [None])[0]}
            decision = compare_citation(ref, record)
            pairs.append(dict(cited=ref, candidate=record, **decision))
        if pairs:
            counts = Counter(p["status"] for p in pairs)
            self.add("Reference comparison", f"{counts['review']} field mismatches · {counts['gap']} incomplete pairs",
                     pairs, "review" if counts["review"] else "gap" if counts["gap"] else "checked")

    def countries(self, works):
        groups = {}
        seen = set()
        incomplete = []
        for work in works:
            key = work.get("id") or work.get("doi")
            if not key or key in seen:
                continue
            seen.add(key)
            countries = work.get("institutions_by_country") or {}
            if work.get("affiliation_gap") or not countries:
                incomplete.append(key)
            for code, names in countries.items():
                group = groups.setdefault(code, {"papers": [], "retractions": 0})
                flag = work.get("is_retracted") is True
                group["retractions"] += int(flag)
                group["papers"].append(dict(id=key, doi=work.get("doi"), institutions=names,
                                            retracted=flag))
        flagged = [code for code, group in groups.items() if group["retractions"]]
        summary = f"Countries {len(groups)} · Distinct works {len(seen)} · Incomplete {len(incomplete)}"
        if flagged:
            summary += " · Check retraction records for " + ", ".join(sorted(flagged))
        self.add("Country flags", summary,
                 {"groups": groups, "incomplete": incomplete, "source": "OpenAlex work affiliations"},
                 "review" if flagged else "gap" if incomplete or not groups else "checked")

    def paper_countries(self, doi):
        url = add_query("https://api.openalex.org/works", {
            "filter": "doi:" + doi, "select": "id,doi,authorships,is_retracted,counts_by_year"})
        matches = [w for w in request_json(url)["results"] if normalize_doi(w.get("doi")) == doi]
        if len(matches) != 1:
            self.gap("Country flags", "No unique OpenAlex work match. Verify the paper’s affiliations.")
            return
        w = matches[0]
        self.oa = w
        self.countries([dict(id=w.get("id"), doi=doi, is_retracted=w.get("is_retracted"),
                             **affiliation_flags(w))])

    def paper(self, doi):
        self.report["subject"] = doi
        self.report["kind"] = "DOI"
        url = "https://api.crossref.org/works/" + quote(doi, safe="")
        paper = self.attempt("Crossref record", lambda: request_json(url)["message"]) or {}
        if paper:
            title = (paper.get("title") or [doi])[0]
            self.report["subject"] = title
            self.add("Publication", doi, {k: paper.get(k) for k in
                     ("DOI", "title", "published", "container-title", "funder", "relation", "update-to")})
            self.scan_text(paper.get("abstract") or "", "Crossref abstract")
            for i, ref in enumerate(paper.get("reference") or [], 1):
                identifier = normalize_doi(ref.get("DOI") or ref.get("unstructured"))
                self.refs.append(dict(id=i, doi=identifier, title=ref.get("article-title"),
                                      year=str(ref.get("year") or ""), venue=ref.get("journal-title"),
                                      first_author=ref.get("author")))
            self.bibliography(paper.get("reference-count"))
        self.attempt("Country flags", lambda: self.paper_countries(doi))
        self.attempt("Open full text", lambda: self.open_article(doi))
        self.notices(list(dict.fromkeys([doi] + [r["doi"] for r in self.refs if r["doi"]]
                                         + sorted(self.identifiers))))
        self.versions()
        self.attempt("Publication history", lambda: self.history(doi,paper))

    def history(self, doi=None, paper=None):
        stamp = self.report["created"]
        docs, citations, notices = [], [], []
        if doi:
            docs.append(history.record(doi, paper or self.catalog.get(doi,{}), self.med, self.oa, stamp))
        if doi and self.body_fields:
            docs[0].setdefault("versions",[]).append(dict(at=stamp,source="Europe PMC section hashes",fields=self.body_fields))
        published = self.med.get("firstPublicationDate")
        for key,item in self.catalog.items():
            if not key or key == doi:
                continue
            rec = history.record(key,item,{},{},stamp)
            if rec["is_notice"]:
                notices.append(dict(doi=key,title=rec["title"]))
            if doi and not rec["retracted"]:
                continue
            docs.append(rec)
            if doi and key in {r["doi"] for r in self.refs}:
                citations.append(dict(target=key,citing=doi,published=published,context=self.contexts.get(key,"")))
        history.attach(self,dict(papers=docs,citations=citations,notices=notices))

    def open_article(self, doi):
        base = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
        search = add_query(base + "search", {"query": f'DOI:"{doi}"', "format": "json", "resultType": "core"})
        records = request_json(search)["resultList"]["result"]
        exact = [r for r in records if r.get("source")=="MED" and (r.get("doi") or "").lower()==doi]
        if len(exact)==1:
            self.med=exact[0]
        ids = {r["pmcid"] for r in records if (r.get("doi") or "").casefold() == doi
               and r.get("isOpenAccess") == "Y" and re.fullmatch(r"PMC[0-9]+", r.get("pmcid") or "")}
        if len(ids) != 1:
            self.gap("Open full text", "No unique open Europe PMC copy. Add a PDF for text and table checks.")
            return
        url = base + ids.pop() + "/fullTextXML"
        for attempt in range(2):
            try:
                with urlopen(url, timeout=25) as response:
                    raw = response.read(MAX_BYTES+1)
                break
            except TimeoutError:
                if attempt:
                    raise
        if len(raw) > MAX_BYTES:
            raise AuditError("Full text exceeds size limit.")
        root = fromstring(raw)
        source = root.findtext("./front/article-meta/article-id[@pub-id-type='doi']") or ""
        if source.strip().lower() != doi or root.find("./body") is None:
            self.gap("Open full text", "Article identity or body could not be confirmed.")
            return
        body = root.find("./body")
        refs = {r.get("id"):normalize_doi(r.findtext(".//pub-id[@pub-id-type='doi']") or "")
                for r in root.findall(".//ref") if r.get("id")}
        for i, paragraph in enumerate(body.iter("p"), 1):
            for x in paragraph.findall(".//xref[@ref-type='bibr']"):
                for rid in x.get("rid","").split():
                    if refs.get(rid):
                        self.contexts.setdefault(refs[rid],"".join(paragraph.itertext())[:1500])
            self.scan_text("".join(paragraph.itertext()), f"Article paragraph {i}")
        for sec in body.findall(".//sec"):
            label = (sec.findtext("title") or "").strip().lower()
            if label in ("results","discussion","conclusions","conclusion","findings"):
                content = " ".join("".join(p.itertext()) for p in sec.iter("p"))
                if content:
                    self.body_fields[label] = hashlib.sha256(" ".join(content.split()).encode()).hexdigest()
        tables = list(body.iter("table"))
        done = 0
        with tempfile.TemporaryDirectory() as tmp:
            for i, table in enumerate(tables, 1):
                label = f"Article table {i}"
                if any(c.get("colspan", "1") != "1" or c.get("rowspan", "1") != "1"
                       for c in table.iter()):
                    self.gap(label, "Spanning cells need manual alignment.")
                    continue
                grid = [[" ".join("".join(c.itertext()).split()) for c in tr
                         if c.tag in ("td", "th")] for tr in table.iter("tr")]
                if len(grid) < 2 or not grid[0] or len({len(row) for row in grid}) != 1:
                    self.gap(label, "Irregular table structure.")
                    continue
                path = Path(tmp) / f"article-{i}.csv"
                with path.open("w", encoding="utf-8", newline="") as f:
                    csv.writer(f).writerows(grid)
                self.attempt(label, lambda: self.spreadsheet(path, label))
                done += 1
        self.add("Open full text", f"Europe PMC · {done} of {len(tables)} tables routed",
                 {"source": url, "sha256": hashlib.sha256(raw).hexdigest(),
                  "scope": "Body paragraphs and rectangular XML tables. Figures and supplements excluded."})

    def bibliography(self, expected=None):
        works = [dict(doi=r.get("doi"), publication_year=r.get("year")) for r in self.refs]
        missing = sum(not r["doi"] for r in works)
        self.add("Bibliography", f"{len(works)} rows · {missing} without a DOI",
                 {"expected": expected, "rows": self.refs},
                 "gap" if missing or not works or expected not in (None, len(works)) else "checked")
        if works:
            self.hygiene(works)

    def hygiene(self, works):
        data = check_works(works)
        self.add("Record hygiene", f"{len(data['flags'])} data quality flags", data,
                 "review" if data["flags"] else "checked")

    def author(self, name, author_id, grants):
        self.report.update(kind="Researcher", subject=name)
        result = self.attempt("Author search", lambda: resolve_author(name, limit=15))
        if result is None:
            return
        matches = result["results"]
        selected = next((r for r in matches if author_id and r["id"] == author_id), None)
        if not selected:
            self.report["candidates"] = matches
            self.gap("Confirm identity", "Choose the correct OpenAlex profile and publication count."
                     if matches else "No candidate found. Try the published form of the name.")
            return
        self.add("Confirmed profile", selected["display_name"], selected)
        result = self.attempt("Publications", lambda: list_works(author_id=author_id, quiet=True))
        if result:
            works = result["works"]
            total = result["openalex_count"]
            distinct = len({w["id"] for w in works if w.get("id")})
            self.add("Publication coverage", f"{distinct} distinct records · {total} expected", works,
                     "checked" if distinct == total == len(works) and works else "gap")
            self.countries(works)
            self.hygiene(works)
            self.notices([w["doi"] for w in works if w.get("doi")])
            self.attempt("Publication history", self.history)
            missing = [w for w in works if not w.get("doi")]
            if missing:
                self.add("Missing DOI", f"{len(missing)} works need manual lookup", missing, "gap")
            self.gap("Source material", "Portfolio metadata cannot establish what a paper concluded. Add a PDF or data file.")
        if grants:
            for source in ("nih", "nsf"):
                awards = self.attempt(source.upper(), lambda: lookup_grants(
                    selected["display_name"], sources=(source,), quiet=True))
                if awards is not None:
                    self.add(source.upper(), "Name search only. Verify award identity and affiliation.", awards, "review")

    def table(self, path, sheet, label):
        header, rows = load_table(path, sheet)
        keys = [heading(h) for h in header]
        for i, row in enumerate(rows, 1):
            for cell in row:
                self.scan_text(cell, f"{label} · record {i}")
        if len(set(keys)) != len(keys):
            self.gap(label, "Ambiguous column headers. Only general table checks ran.")
            return
        fields = set(keys)
        records = [dict(zip(keys, [v.strip() for v in r])) for r in rows]
        for i, record in enumerate(records, 1):
            p = next((record[k] for k in ("p", "p_value", "pvalue") if record.get(k)), "")
            if not p or not re.fullmatch(r"[<>=≤≥]{0,2}\s*[.0-9Ee+-]+", p):
                continue
            test = record.get("test", "").lower()
            value = record.get("statistic", "")
            df = record.get("df", "")
            if test == "f":
                df = record.get("df1", "") + "," + record.get("df2", "")
            prefix = ""
            if test in ("t", "r", "f", "z", "chi-square", "χ²") and value:
                prefix = test + ("(" + df + ")" if test != "z" else "") + "=" + value + ", "
            condition = " ".join(record.get(k, "") for k in ("tail", "tails", "adjustment", "correction"))
            if condition.strip() and condition.strip().lower() not in ("two-sided", "two-tailed", "2", "none"):
                condition = "adjusted"
            self.screen.scan(condition+" "+prefix+"p"+("" if p[0] in "<>=≤≥" else "=")+p,
                             f"{label} · record {i}")
        if "group" in fields and fields & {"value", "measurement", "score"}:
            groups = sorted({r.get("group") for r in records if r.get("group")})
            if len(groups) == 2 and not fields & {"paired", "subject_id", "pair_id", "participant_id"}:
                for col in sorted(fields & {"value", "measurement", "score"}):
                    values = self.attempt("Welch comparison", lambda: recompute_from_table(
                        path, group_col=header[keys.index("group")], value_col=header[keys.index(col)],
                        group_a=groups[0], group_b=groups[1], sheet=sheet))
                    if values:
                        self.add("Welch comparison", f"{label} · {col} · assumes independent groups", values)
            else:
                self.gap("Welch comparison", "Two independent groups could not be inferred.")
        for i, row in enumerate(records, 1):
            where = f"{label} · record {i}"
            if "doi" in fields:
                self.refs.append(dict(id=where, doi=normalize_doi(row.get("doi")),
                                      title=row.get("title"), first_author=row.get("first_author"),
                                      year=row.get("year"), venue=row.get("venue") or row.get("journal")))
            if {"stated", "plotted"} <= fields:
                result = self.attempt("Sample counts", lambda: compare_sample_counts(
                    stated=int(row["stated"]), plotted=int(row["plotted"]), excluded=int(row.get("excluded") or 0),
                    exclusion_explained=row.get("exclusion_explained", "").lower() in ("true", "yes")))
                if result:
                    self.add("Sample counts", where, result, "review" if result.get("flag") else "checked")
            if "n" in fields and ({"mean", "sd"} <= fields or "binary_mean" in fields):
                if row.get("model") == "unweighted-binary-sample" or "binary_mean" in fields:
                    result = self.attempt("Binary summary", lambda: binary(dict(
                        n=int(row["n"]), mean=row.get("binary_mean", row.get("mean")), sd=row.get("sd"),
                        model="unweighted-binary-sample")))
                    if result:
                        self.add("Binary summary", where, result,
                                 "checked" if result["status"] == "compatible" else result["status"])
                elif i == 1:
                    self.gap("Binary summary", f"{label} · no explicit unweighted binary model")
            if {"trial", "date", "key", "measure", "role", "time_frame"} <= fields:
                if not row.get("trial") or not row.get("date"):
                    self.gap("Trial version", where + " · missing trial or date")
                else:
                    self.outcomes.setdefault(row["trial"], {}).setdefault(row["date"], []).append(row)

    def spreadsheet(self, path, label):
        workbook = path.suffix.lower() in {".xlsx", ".xlsm"}
        if workbook:
            with zipfile.ZipFile(path) as z:
                if sum(e.file_size for e in z.infolist()) > 100*1024*1024:
                    raise AuditError("Workbook exceeds the 100 MB expanded size limit.")
            sheets = list_xlsx_sheets(path)
            for name in sheets:
                grid = read_xlsx_grid(path, name)
                if grid["max_row"] * grid["max_col"] > 2_000_000:
                    raise AuditError("Sheet exceeds the two million cell grid limit.")
        else:
            sheets = [None]
        result = self.attempt(label, lambda: check_spreadsheet(path))
        if result:
            flags = result["flags"]
            self.add("Spreadsheet checks", f"{label} · {len(flags)} flags", result,
                     "review" if flags else "checked")
            if result.get("sheets_skipped") or result.get("cross_sheet_flags_omitted"):
                self.gap("Workbook coverage", "Review skipped sheets and omitted matches in the details.")
        for sheet in sheets:
            self.attempt(sheet or label, lambda: self.table(path, sheet, sheet or label))
        if rng.rngdetect_path():
            with tempfile.TemporaryDirectory() as out:
                result = self.attempt("Seeded RNG", lambda: rng.screen(path, out_dir=out, timeout_seconds=60))
                if result:
                    self.add("Seeded RNG", label + " · inspect detector output", result,
                             "gap" if result["returncode"] else "review")
        elif not any(e["check"] == "Seeded RNG" for e in self.entries):
            self.gap("Seeded RNG", "Optional rngdetect executable is not installed.")

    def images(self, path):
        import pypdfium2 as pdf
        from PIL import Image

        signatures, pairs = {}, []
        count = skipped = 0
        with pdf.PdfDocument(str(path)) as document:
            for number in range(len(document)):
                page = document[number]
                for i, obj in enumerate(page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE]), 1):
                    width, height = obj.get_px_size()
                    if min(width, height) < 32 or width*height > 8_000_000:
                        skipped += 1
                        continue
                    image = obj.get_bitmap().to_pil().convert("L")
                    if image.getextrema()[0] == image.getextrema()[1]:
                        skipped += 1
                        continue
                    count += 1
                    label = f"Page {number+1}, image {i}"
                    key = (image.size, hashlib.sha256(image.tobytes()).digest())
                    if key in signatures:
                        pairs.append([*signatures[key], label])
                        continue
                    for angle in range(0, 360, 90):
                        for mirror in (False, True):
                            v = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror else image
                            signatures.setdefault((v.size, hashlib.sha256(v.tobytes()).digest()),
                                                  (label, angle, mirror))
                        image = image.transpose(Image.Transpose.ROTATE_270)
                page.close()
        self.add("Embedded images", f"{count} compared · {len(pairs)} candidates · {skipped} excluded",
                 {"pairs": pairs, "order": "First image, clockwise degrees, mirror, later image",
                  "limits": "Exact grayscale only. Inspect shared controls, repeated logos and original captions."},
                 "review" if pairs else "gap" if not count or skipped else "checked")

    def pdf(self, path, images):
        import pdfplumber

        empty, tables, pages = [], 0, 0
        with pdfplumber.open(path) as document, tempfile.TemporaryDirectory() as tmp:
            for pages, page in enumerate(document.pages, 1):
                label = f"Page {pages}"
                text = self.attempt(label, page.extract_text)
                if not text or not text.strip():
                    empty.append(pages)
                else:
                    self.scan_text(text, label)
                for i, grid in enumerate(self.attempt(label + " tables", page.extract_tables) or [], 1):
                    if len(grid) < 2:
                        self.gap(label, "Table has no readable data rows.")
                        continue
                    tables += 1
                    table = Path(tmp) / f"table-{tables}.csv"
                    with table.open("w", newline="", encoding="utf-8") as stream:
                        csv.writer(stream).writerows(grid)
                    key = f"{label}, table {i}"
                    self.attempt(key, lambda: self.spreadsheet(table, key))
                page.close()
        self.add("PDF extraction", f"{pages} pages · {tables} detected tables · {len(empty)} without text",
                 {"unread_pages": empty, "limits": "No OCR. Verify table layout, decimals and identifiers against the PDF."},
                 "gap" if empty or not pages else "checked")
        if not tables:
            self.gap("Table checks", "No ruled tables extracted. Add the source spreadsheet if available.")
        if images:
            self.attempt("Image extraction", lambda: self.images(path))
        else:
            self.add("Image matching", "Off by default. Enable for approved public panels.", state="off")

    def versions(self):
        for key, versions in self.outcomes.items():
            records = [dict(trial=key, date=d, outcomes=versions[d]) for d in sorted(versions)]
            if len(records) < 2:
                self.gap(key, "Only one trial version found.")
            for before, after in zip(records, records[1:]):
                result = trial(dict(before=before, after=after))
                self.add("Trial history", f"{key} · {before['date']} to {after['date']}", result,
                         "checked" if result["status"] == "unchanged" else result["status"])

    def file(self, path, online, images):
        suffix = path.suffix.lower()
        if suffix not in EXTENSIONS or not path.is_file():
            raise AuditError("Choose a PDF, CSV, TSV, XLSX or XLSM file.")
        if not 0 < path.stat().st_size <= MAX_BYTES:
            raise AuditError("File must contain data and be at most 25 MB.")
        self.report.update(subject=path.name, kind=suffix[1:].upper(), sha256=rng.file_sha256(path))
        if suffix == ".pdf":
            self.attempt("PDF reader", lambda: self.pdf(path, images))
        else:
            self.attempt("Spreadsheet reader", lambda: self.spreadsheet(path, path.name))
        if self.refs:
            self.bibliography()
        self.versions()
        self.add("DOI candidates", f"{len(self.identifiers)} distinct identifiers", self.identifiers)
        if self.identifiers:
            if online:
                self.notices(sorted(self.identifiers))
            else:
                self.add("Public lookups", "Off. No identifiers were sent.", state="off")


def investigate(query="", *, path=None, online=False, author_id=None, grants=False, images=False):
    audit = Audit()
    if path is not None:
        if query:
            raise AuditError("Use one file or one public query.")
        audit.file(Path(path), online, images)
    else:
        value = query.strip()
        raw = re.sub(r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)", "", value, flags=re.I)
        if DOI_RE.fullmatch(raw):
            audit.paper(raw.lower())
        elif (len(value) > 120 or len(value) < 2 or not any(c.isalpha() for c in value)
              or any(c in value for c in "/\\@:\n\r") or value.startswith("10.")
              or Path(value).suffix.lower() in EXTENSIONS):
            raise AuditError("Enter one DOI or published researcher name. Use the file picker for documents.")
        else:
            audit.author(value, author_id, grants)
    return audit.finish()
