"""Normalize DOIs and OpenAlex identifiers."""

from __future__ import annotations

import re

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.IGNORECASE)
OPENALEX_RE = re.compile(r"^[AIWS]\d+$", re.IGNORECASE)


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.IGNORECASE)
    text = text.strip().rstrip(".")
    match = DOI_RE.search(text)
    if not match:
        return None
    return match.group(0).lower()


def short_openalex_id(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    text = text.rsplit("/", 1)[-1]
    if OPENALEX_RE.match(text):
        return text.upper() if text[0].isalpha() else text
    return None


def openalex_url(entity_id: str) -> str:
    short = short_openalex_id(entity_id) or entity_id
    return f"https://openalex.org/{short}"
