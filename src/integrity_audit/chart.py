"""Render a counts-only summary chart in the house style, as SVG."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from integrity_audit.errors import AuditError
from integrity_audit.io_util import read_json, write_text

WIDTH = 1080
HEIGHT = 1350
INK = "#1b1f24"
ACCENT = "#1f4e79"
MUTED = "#6b7280"
GRID = "#e5e7eb"
BG = "#ffffff"


def render_chart(spec: dict[str, Any], out_path: str | Path) -> Path:
    title = spec.get("title")
    if not title:
        raise AuditError("chart spec needs a title.", hint="The title is a headline that states the finding.")
    bars = spec.get("bars") or []
    if not bars:
        raise AuditError("chart spec needs a bars list.", hint="Use comparisons between items as horizontal bars.")
    subtitle = spec.get("subtitle") or ""
    footer = spec.get("footer") or "Source: local audit counts. Pull date unknown. Gaps: none recorded."
    calculated = bool(spec.get("calculated"))

    max_value = max(float(item.get("value") or 0) for item in bars) or 1.0
    left = 360
    right = 80
    top = 220
    bar_h = 36
    gap = 22
    plot_w = WIDTH - left - right

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
        f'<rect width="100%" height="100%" fill="{BG}"/>',
        f'<text x="64" y="88" font-family="Georgia, serif" font-size="32" font-weight="700" fill="{INK}">{escape(str(title))}</text>',
        f'<text x="64" y="132" font-family="Helvetica, Arial, sans-serif" font-size="18" fill="{INK}">{escape(str(subtitle))}</text>',
    ]
    if calculated:
        parts.append(
            f'<text x="64" y="164" font-family="Helvetica, Arial, sans-serif" font-size="16" fill="{MUTED}">calculated</text>'
        )

    for index, item in enumerate(bars):
        y = top + index * (bar_h + gap)
        value = item.get("value")
        label = str(item.get("label") or "")
        missing = value is None or item.get("missing")
        provisional = bool(item.get("provisional"))
        parts.append(
            f'<text x="64" y="{y + 24}" font-family="Helvetica, Arial, sans-serif" font-size="18" fill="{INK}">{escape(label)}</text>'
        )
        parts.append(
            f'<line x1="{left}" y1="{y + bar_h}" x2="{left + plot_w}" y2="{y + bar_h}" stroke="{GRID}" stroke-width="1"/>'
        )
        if missing:
            parts.append(
                f'<text x="{left}" y="{y + 24}" font-family="Helvetica, Arial, sans-serif" font-size="16" fill="{MUTED}">not tracked</text>'
            )
            continue
        width = max(0.0, float(value) / max_value * plot_w)
        dash = ' stroke-dasharray="8 6"' if provisional else ""
        fill = "none" if provisional else ACCENT
        parts.append(
            f'<rect x="{left}" y="{y}" width="{width:.1f}" height="{bar_h}" fill="{fill}" stroke="{ACCENT}" stroke-width="2"{dash}/>'
        )
        parts.append(
            f'<text x="{left + width + 12:.1f}" y="{y + 24}" font-family="Helvetica, Arial, sans-serif" font-size="18" fill="{INK}">{escape(_format_number(value))}</text>'
        )

    footer_y = HEIGHT - 72
    parts.append(
        f'<text x="64" y="{footer_y}" font-family="Helvetica, Arial, sans-serif" font-size="16" fill="{MUTED}">{escape(str(footer))}</text>'
    )
    parts.append("</svg>\n")
    out = Path(out_path)
    write_text(out, "\n".join(parts))
    return out


def render_chart_file(spec_path: str | Path, out_path: str | Path) -> Path:
    spec = read_json(spec_path)
    if not isinstance(spec, dict):
        raise AuditError("chart spec must be a JSON object.")
    return render_chart(spec, out_path)


def _format_number(value: Any) -> str:
    number = float(value)
    if abs(number) >= 1000:
        return f"{number:,.0f}"
    if number.is_integer():
        return str(int(number))
    return f"{number:.1f}"
