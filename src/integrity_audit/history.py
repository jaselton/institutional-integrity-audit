"""Local publication history checks. No I/O or remote lookups."""

import calendar
import itertools
import re
from collections import Counter, defaultdict
from datetime import date
from statistics import mean


def text(s):
    return " ".join(s.split()).casefold()


def day(s):
    return date.fromisoformat(s)


def after(s, months):
    d = day(s)
    y, m = divmod(d.month - 1 + months, 12)
    return date(
        d.year + y, m + 1, min(d.day, calendar.monthrange(d.year + y, m + 1)[1])
    )


def title(s):
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        re.sub(
            r"^(?:retracted|retraction(?: notice)?(?: of| for)?|withdrawn)\b[\W_]*",
            "",
            text(s),
        ),
    ).strip()


def evaluate(data):
    rows = []

    def emit(name, scope, hits, need, note, warn=True):
        rows.append(
            {
                "check": name,
                "state": "review" if hits and warn else "checked" if scope else "gap",
                "summary": f"{len(hits)} match{'es' if len(hits) != 1 else ''} · {scope} assessed"
                if scope
                else need,
                "details": {"matches": hits, "interpretation": note, "requires": need},
            }
        )

    papers = {p["doi"].lower(): p for p in data.get("papers", [])}
    if len(papers) != len(data.get("papers", [])):
        raise ValueError("Merge duplicate paper IDs first")
    (
        edits,
        quiet,
        missing,
        conflicts,
        orphan,
        trials,
        cites,
        clusters,
        authors,
        controls,
    ) = ([] for _ in range(10))
    versions = resources = linked = statuses = 0
    by_title, people, batches, grants = (defaultdict(set) for _ in range(4))
    for doi, p in papers.items():
        name = title(p.get("title", ""))
        if len(name) >= 25 and not p.get("is_notice"):
            by_title[name].add(doi)
        history = sorted(p.get("versions", []), key=lambda x: (x["source"], x["at"]))
        for a, b in itertools.pairwise(history):
            if a["at"] >= b["at"] or a["source"] != b["source"]:
                continue
            fields = set(a["fields"]) & set(b["fields"])
            versions += bool(fields)
            for k in sorted(fields):
                old, new = a["fields"][k], b["fields"][k]
                if text(old) != text(new):
                    edits.append(
                        {
                            "doi": doi,
                            "field": k,
                            "before": old,
                            "after": new,
                            "dates": [a["at"], b["at"]],
                            "source": a["source"],
                            "explanation": b.get("notice")
                            or "Check for an explanation",
                        }
                    )
        for url, observations in p.get("resources", {}).items():
            seen = False
            gone = []
            for stamp, code in sorted(observations.items()):
                if code == 200:
                    seen, gone = True, []
                elif seen and code in (404, 410):
                    gone.append(day(stamp))
            if seen and len(gone) > 1 and (gone[-1] - gone[0]).days >= 2:
                resources += 1
                missing.append(
                    {
                        "doi": doi,
                        "url": url,
                        "first": str(gone[0]),
                        "last": str(gone[-1]),
                    }
                )
            elif (
                seen
                and len(observations) > 1
                and observations[max(observations)] == 200
            ):
                resources += 1
        if p.get("is_notice"):
            continue
        flags = {k: v for k, v in p.get("indexes", {}).items() if isinstance(v, bool)}
        labeled = bool(re.match(r"^(retracted|withdrawn)\b", text(p.get("title", ""))))
        notices = defaultdict(set)
        for n in p.get("updates", []):
            key = (n.get("doi") or "").lower()
            if not key:
                continue
            notices[key].add(n["type"].lower())
            if re.match(r"^retraction\b", text(n.get("title", ""))):
                notices[key].add("retraction")
        for key, labels in notices.items():
            linked += 1
            if "retraction" in labels and labels & {
                "correction",
                "erratum",
                "corrigendum",
            }:
                conflicts.append({"doi": doi, "notice": key, "labels": sorted(labels)})
        has_link = any("retraction" in v for v in notices.values())
        if len(flags) >= 2 or (labeled and flags):
            statuses += 1
            if len(set(flags.values())) > 1 or (
                (labeled or any(flags.values())) and not has_link
            ):
                quiet.append(
                    {
                        "doi": doi,
                        "indexes": flags,
                        "title_label": labeled,
                        "linked_retraction": has_link,
                    }
                )
        for g in p.get("grants", []):
            if g.strip():
                grants[text(g)].add(doi)
        if not p.get("retracted"):
            continue
        for person in p.get("authors", []):
            if person.get("orcid"):
                people["ORCID " + person["orcid"]].add(doi)
            if person.get("name"):
                people["name " + text(person["name"]).replace(".", "")].add(doi)
        reason = p.get("reason", "")
        if re.search(
            r"\b(?:paper[ -]mill[s]?|compromised peer review|peer review manipulation)\b",
            reason,
            re.IGNORECASE,
        ):
            clusters.append({"doi": doi, "notice_language": reason})
        if p.get("venue") and p.get("retracted_on"):
            batches[p["venue"], p["retracted_on"]].add(doi)
    emit(
        "Version changes",
        versions,
        edits,
        "Compare two dated copies from the same source",
        "Whitespace and case are ignored. Check correction notices and metadata refreshes.",
    )
    emit(
        "Retraction coverage",
        statuses,
        quiet,
        "Need multiple sources or a labeled title and index",
        "Source disagreement or missing link. Index delays are possible. Crossref feeds can overlap.",
    )
    emit(
        "Disappearing records",
        resources,
        missing,
        "Need dated availability history",
        "Previously available, then 404 or 410 at least two days apart. Check migrations and archives.",
    )
    emit(
        "Notice classification",
        linked,
        conflicts,
        "Need linked notices",
        "Conflicting labels for one notice DOI. Read the notice itself.",
    )
    completed = 0
    for t in data.get("trials", []):
        if t.get("status") != "COMPLETED" or day(t["completed"]) > day(t["as_of"]):
            continue
        completed += 1
        absent = sorted(set(t.get("primary", [])) - set(t.get("reported", [])))
        if not t.get("publications") or absent:
            trials.append(
                {
                    "id": t["id"],
                    "days": (day(t["as_of"]) - day(t["completed"])).days,
                    "posted": t.get("posted"),
                    "unmatched": absent,
                    "publications": t.get("publications", []),
                }
            )
    emit(
        "Unmatched trials and outcomes",
        completed,
        trials,
        "Need completed registry records",
        "Use aligned outcome IDs. Missing matches say nothing about effect direction or suppression.",
    )
    n = 0
    for c in data.get("citations", []):
        p = papers.get(c["target"].lower(), {})
        if (
            not p.get("retracted")
            or not p.get("retracted_on")
            or p.get("replaced")
            or not c.get("published")
        ):
            continue
        n += 1
        if day(c["published"]) >= after(p["retracted_on"], 6):
            s = c.get("context", "")
            label = (
                "notice mentioned"
                if re.search(
                    r"\b(retract\w*|withdrawn|expression of concern)\b",
                    s,
                    re.IGNORECASE,
                )
                else "possible reliance"
                if re.search(
                    r"\b(based on|derived from|using|adopted|demonstrated|reported)\b",
                    s,
                    re.IGNORECASE,
                )
                else "unclassified"
            )
            cites.append(dict(c, screen=label))
    emit(
        "Citations after retraction",
        n,
        cites,
        "Need dated citations and retraction dates",
        "Six-month buffer. Read the citation context and independent evidence before inferring reliance.",
    )
    amounts = defaultdict(set)
    for a in data.get("awards", []):
        value = a["usd"]
        if type(value) not in (int, float) or not 0 <= value < 1e15:
            raise ValueError("Invalid USD amount")
        amounts[text(a["id"]), str(a["year"])].add(value)
    lines = [
        {
            "award": g,
            "papers": sorted(ids),
            "retracted": sorted(i for i in ids if papers[i].get("retracted")),
        }
        for g, ids in grants.items()
    ]
    emit(
        "Grant portfolio",
        len(grants),
        lines,
        "Need funder and award identifiers",
        "Paper acknowledgments require verification against the award. Linked amounts are not damages.",
        False,
    )
    budget = [
        {
            "id": g,
            "year": y,
            "usd": next(iter(v)) if len(v) == 1 else None,
            "conflict": len(v) > 1,
        }
        for (g, y), v in amounts.items()
        if g in grants
    ]
    rows[-1]["details"].update(
        award_years=budget,
        linked_usd=sum(b["usd"] or 0 for b in budget)
        if any(not b["conflict"] for b in budget)
        else None,
    )
    candidates = data.get("notices", [])
    for n in candidates:
        label = title(n["title"])
        matches = by_title.get(label, set())
        if not matches and len(label) > 45:
            matches = {
                i
                for part in re.finditer(" ", label[:600])
                if part.start() > 45
                for i in by_title.get(label[: part.start()], ())
            }
        for i in sorted(matches):
            if n["doi"].lower() != i and not any(
                (r.get("doi") or "").lower() == n["doi"].lower()
                for r in papers[i].get("updates", [])
            ):
                orphan.append({"candidate": i, "notice": n["doi"]})
    emit(
        "Unlinked notices",
        len(candidates) if by_title else 0,
        orphan,
        "Need notice titles and paper titles",
        "Normalized title or long title with trailing bibliographic text only. Verify the target, version and DOI manually.",
    )
    for (venue, d), ids in batches.items():
        if len(ids) >= 3:
            clusters.append({"venue": venue, "date": d, "papers": sorted(ids)})
    emit(
        "Paper mill and batch signals",
        sum(
            bool(p.get("reason") or (p.get("venue") and p.get("retracted_on")))
            for p in papers.values()
            if p.get("retracted")
        ),
        clusters,
        "Need notice reasons or dated retractions by journal",
        "Explicit wording or three same-day notices in one venue. Check negation and routine publisher batches.",
    )
    for key, ids in people.items():
        if len(ids) < 2:
            continue
        if key.startswith("name "):
            co = Counter()
            for i in ids:
                co.update(
                    {
                        text(a["name"]).replace(".", "")
                        for a in papers[i]["authors"]
                        if a.get("name")
                        and "name " + text(a["name"]).replace(".", "") != key
                    }
                )
            if max(co.values(), default=0) < 2:
                continue
        authors.append({"match": key, "papers": sorted(ids)})
    author_count = len(set().union(*people.values()))
    emit(
        "Repeat author candidates",
        author_count if author_count >= 2 else 0,
        authors,
        "Need author lists on multiple retracted works",
        "ORCID or full name plus shared coauthor. Confirm identity and role.",
    )
    pool = defaultdict(list)
    for i, p in papers.items():
        if (
            p.get("retracted") is False
            and not p.get("is_notice")
            and not p.get("replaced")
            and p.get("counts")
        ):
            pool[p.get("venue"), p.get("year")].append(i)
    for i, p in papers.items():
        if not (
            not p.get("replaced")
            and p.get("retracted")
            and p.get("retracted_on")
            and p.get("venue")
            and p.get("year")
            and p.get("counts")
        ):
            continue
        y = day(p["retracted_on"]).year
        if y <= p["year"]:
            continue
        keys = [str(y - 1), str(y + 1)]

        def delta(j, keys=keys):
            c = papers[j]["counts"]
            if all(k in c and type(c[k]) is int and c[k] >= 0 for k in keys):
                return c[keys[1]] - c[keys[0]]

        ref = {j: delta(j) for j in pool[p["venue"], p["year"]] if delta(j) is not None}
        if ref and delta(i) is not None:
            controls.append(
                {
                    "doi": i,
                    "years": keys,
                    "change": delta(i),
                    "controls": ref,
                    "difference": delta(i) - mean(ref.values()),
                }
            )
    emit(
        "Matched citation trends",
        len(controls),
        controls,
        "Need journal and year peers with annual counts",
        "Change from year before to year after retraction minus mean peer change. Descriptive only.",
        False,
    )
    counts = Counter()
    groups = defaultdict(Counter)
    seen = set()
    for r in data.get("reviews", []):
        if not r.get("reviewer") or not r.get("method") or r["reviewer"] == r["method"]:
            continue
        if not all(type(r.get(k)) is bool for k in ["flag", "reference"]):
            continue
        key = r["method"], r["id"]
        if key in seen:
            raise ValueError("One adjudication per method and ID")
        seen.add(key)
        kind = ("true" if r["flag"] == r["reference"] else "false") + (
            "_positive" if r["flag"] else "_negative"
        )
        counts[kind] += 1
        groups[r["method"]][kind] += 1

    def metrics(c):
        tp, tn, fp, fn = (
            c[k]
            for k in (
                "true_positive",
                "true_negative",
                "false_positive",
                "false_negative",
            )
        )
        return dict(
            c,
            sensitivity=tp / (tp + fn) if tp + fn else None,
            specificity=tn / (tn + fp) if tn + fp else None,
        )

    emit(
        "Independent calibration",
        len(seen),
        [dict(method=k, **metrics(v)) for k, v in groups.items()],
        "Need separate reviewer labels",
        "Require an independent reference review. Sample both flags and non-flags.",
        False,
    )
    if counts["false_positive"] or counts["false_negative"]:
        rows[-1]["state"] = "review"
    for r in rows:
        if r["state"] == "gap":
            continue
        n = len(r["details"]["matches"])
        if r["check"] == "Grant portfolio":
            r["summary"] = f"{n} distinct award identifiers · verify with funders"
        elif r["check"] == "Independent calibration":
            r["summary"] = (
                f"{len(seen)} comparisons · {counts['false_positive']} false positives · {counts['false_negative']} false negatives"
            )
        elif r["check"] == "Matched citation trends":
            r["summary"] = (
                f"{n} comparison{'s' if n != 1 else ''} with same-journal, same-year peers"
            )
    return rows


def record(doi, cr, med, oa, stamp):
    """Combine only exact-DOI matches. Absence of an update is feed coverage, not a verdict."""

    def same(r):
        return (r.get("DOI") or r.get("doi") or "").lower().removeprefix(
            "https://doi.org/"
        ) == doi.lower()

    cr, med, oa = [r if same(r) else {} for r in (cr, med, oa)]
    types = (med.get("pubTypeList") or {}).get("pubType", [])
    name = (cr.get("title") or [med.get("title") or oa.get("title") or ""])[0]
    notice = "Retraction of Publication" in types or bool(
        re.match(r"^retraction\b", text(name))
    )
    updates = []
    for u in cr.get("updated-by") or []:
        stamp_parts = ((u.get("updated") or {}).get("date-parts") or [[]])[0]
        try:
            dt = str(date(*stamp_parts))
        except (ValueError, TypeError):
            dt = None
        updates.append(
            {
                "doi": u.get("DOI"),
                "type": u.get("type") or "unknown",
                "source": u.get("source"),
                "date": dt,
            }
        )
    flags = {}
    if cr:
        for source in ("publisher", "retraction-watch"):
            flags[source] = any(
                u["source"] == source and u["type"] == "retraction" for u in updates
            )
    if med.get("source") == "MED" and types:
        flags["PubMed"] = "Retracted Publication" in types
    if type(oa.get("is_retracted")) is bool:
        flags["OpenAlex"] = oa["is_retracted"]
    dates = {u["date"] for u in updates if u["type"] == "retraction" and u["date"]}
    published = ((cr.get("published") or {}).get("date-parts") or [[None]])[0]
    result = {
        "doi": doi.lower(),
        "title": name,
        "indexes": flags,
        "updates": updates,
        "is_notice": notice,
        "retracted": (any(flags.values()) if flags else None) if not notice else None,
        "retracted_on": next(iter(dates)) if len(dates) == 1 and not notice else None,
        "year": published[0],
        "venue": (cr.get("container-title") or [""])[0],
        "counts": {
            str(y["year"]): y["cited_by_count"] for y in oa.get("counts_by_year", [])
        },
        "authors": [
            {"name": (a["given"] + " " + a["family"]), "orcid": a.get("ORCID")}
            for a in cr.get("author") or []
            if a.get("given") and a.get("family")
        ],
        "grants": [
            f["name"] + " / " + str(g)
            for f in cr.get("funder") or []
            if f.get("name")
            for g in f.get("award") or []
        ],
    }
    if not result["grants"]:
        result["grants"] = [
            g["agency"] + " / " + g["grantId"]
            for g in (med.get("grantsList") or {}).get("grant", [])
            if g.get("agency") and g.get("grantId")
        ]
    if cr:
        fields = {
            "title": name,
            "authors": ", ".join(a["name"] for a in result["authors"]),
        }
        if cr.get("abstract"):
            fields["abstract"] = cr["abstract"]
        result["versions"] = [{"at": stamp, "source": "Crossref", "fields": fields}]
    return result


def attach(audit, evidence):
    audit.report["history"] = evidence
    audit.entries.extend(evaluate(evidence))


def combine(files):
    """Combine exported reports by DOI. Preserve observation histories."""
    import json

    out = {
        k: [] for k in ("papers", "citations", "reviews", "awards", "trials", "notices")
    }
    index = {}
    for item in files:
        item = item.get("history", item)
        if not set(out).intersection(item):
            raise ValueError("Missing record arrays")
        for key, dest in out.items():
            if key != "papers":
                dest.extend(item.get(key, []))
        for p in item.get("papers", []):
            doi = p["doi"].lower()
            old = index.get(doi, {})
            merged = {**old, **p}
            merged["versions"] = sorted(
                old.get("versions", []) + p.get("versions", []), key=lambda x: x["at"]
            )
            merged["resources"] = {
                k: dict(v) for k, v in old.get("resources", {}).items()
            }
            for k, v in p.get("resources", {}).items():
                merged["resources"].setdefault(k, {}).update(v)
            index[doi] = merged
    out["papers"] = list(index.values())
    for key in ("citations", "notices", "trials", "reviews", "awards"):
        out[key] = list(
            {json.dumps(item, sort_keys=True): item for item in out[key]}.values()
        )
    return out
