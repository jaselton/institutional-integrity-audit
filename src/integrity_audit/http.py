"""Small HTTP client with retries, polite User-Agent, and readable errors."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from integrity_audit.errors import AuditError

DEFAULT_TIMEOUT = 30
MAX_RETRIES = 5
USER_AGENT_BASE = "integrity-audit/0.1 (https://github.com/jaselton/institutional-integrity-audit)"


def contact_email(explicit: str | None = None) -> str | None:
    value = (explicit or os.environ.get("INTEGRITY_AUDIT_MAILTO") or "").strip()
    return value or None


def user_agent(mailto: str | None = None) -> str:
    email = contact_email(mailto)
    if email:
        return f"{USER_AGENT_BASE}; mailto:{email}"
    return USER_AGENT_BASE


def progress(message: str, quiet: bool = False) -> None:
    if not quiet:
        print(message, file=sys.stderr, flush=True)


def _retry_after(headers: Any, attempt: int) -> float:
    raw = None
    if headers is not None:
        raw = headers.get("Retry-After")
    if raw:
        try:
            return min(float(raw), 60.0)
        except ValueError:
            pass
    return min(float(2**attempt), 30.0)


def request_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    mailto: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    extra_headers: dict[str, str] | None = None,
) -> Any:
    headers = {
        "User-Agent": user_agent(mailto),
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)

    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                body = response.read()
                if not body:
                    return None
                return json.loads(body.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in {429, 500, 502, 503, 504} and attempt < MAX_RETRIES - 1:
                progress(f"{_host(url)} returned HTTP {exc.code}; retrying...", quiet=False)
                time.sleep(_retry_after(exc.headers, attempt))
                continue
            detail = _http_detail(exc)
            raise AuditError(
                f"HTTP {exc.code} from { _host(url) }: {detail}",
                hint=_http_hint(exc.code, url),
                exit_code=1,
            ) from exc
        except urllib.error.URLError as exc:
            last_error = exc
            if attempt < MAX_RETRIES - 1:
                time.sleep(_retry_after(None, attempt))
                continue
            raise AuditError(
                f"Could not reach {_host(url)}: {exc.reason}",
                hint="Check the network connection and try again.",
                exit_code=1,
            ) from exc
        except json.JSONDecodeError as exc:
            raise AuditError(
                f"{_host(url)} returned a response that is not JSON.",
                hint="Retry later; the public API may be returning an error page.",
                exit_code=1,
            ) from exc
    raise AuditError(
        f"Request failed after retries: {last_error}",
        hint="Wait a minute and retry. Public APIs rate-limit heavy use.",
        exit_code=1,
    )


def add_query(url: str, params: dict[str, Any]) -> str:
    parsed = urllib.parse.urlparse(url)
    current = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    for key, value in params.items():
        if value is None or value == "":
            continue
        current[key] = str(value)
    query = urllib.parse.urlencode(current, doseq=True, safe=":|,*")
    return urllib.parse.urlunparse(parsed._replace(query=query))


def _host(url: str) -> str:
    return urllib.parse.urlparse(url).netloc or url


def _http_detail(exc: urllib.error.HTTPError) -> str:
    try:
        body = exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        body = ""
    if not body:
        return exc.reason or "request failed"
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        return body[:240]
    if isinstance(parsed, dict):
        for key in ("message", "error", "detail", "reason"):
            if parsed.get(key):
                return str(parsed[key])[:240]
    return body[:240]


def _http_hint(status: int, url: str) -> str:
    host = _host(url)
    if status == 429:
        return (
            "The API rate-limited this client. Set INTEGRITY_AUDIT_MAILTO to a contact "
            "email, wait, and retry. For OpenAlex, OPENALEX_API_KEY also raises the budget."
        )
    if status == 401 and "openalex.org" in host:
        return (
            "OpenAlex asked for credentials to continue paging. Set OPENALEX_API_KEY, "
            "or narrow the year range so the list stays within 10,000 works."
        )
    if status == 404:
        return "The identifier was not found. Check the DOI, OpenAlex ID, or award number."
    if status == 403:
        return "The API refused the request. Check OPENALEX_API_KEY if you set one."
    return "Retry later. If it keeps failing, the public API may be down for maintenance."
