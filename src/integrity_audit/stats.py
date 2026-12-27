"""Recompute simple statistics and compare sample counts."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from integrity_audit.errors import AuditError
from integrity_audit.sheets import load_table


def welch_t_test(group_a: list[float], group_b: list[float]) -> dict[str, Any]:
    if len(group_a) < 2 or len(group_b) < 2:
        raise AuditError(
            "each group needs at least two numeric values.",
            hint="Check the column names and any excluded rows.",
        )
    mean_a = _mean(group_a)
    mean_b = _mean(group_b)
    var_a = _variance(group_a, mean_a)
    var_b = _variance(group_b, mean_b)
    n_a = len(group_a)
    n_b = len(group_b)
    se2 = var_a / n_a + var_b / n_b
    if se2 <= 0:
        raise AuditError(
            "both groups have zero variance, so a t-test is undefined.",
            hint="Inspect the source values before recomputing a p-value.",
        )
    t_stat = (mean_a - mean_b) / math.sqrt(se2)
    df_num = se2**2
    df_den = (var_a / n_a) ** 2 / (n_a - 1) + (var_b / n_b) ** 2 / (n_b - 1)
    df = df_num / df_den
    p_value = _student_t_sf_two_sided(abs(t_stat), df)
    return {
        "test": "Welch two-sample t-test, two-sided",
        "n_a": n_a,
        "n_b": n_b,
        "mean_a": mean_a,
        "mean_b": mean_b,
        "t": t_stat,
        "df": df,
        "p_value": p_value,
    }


def recompute_from_table(
    path: str | Path,
    *,
    group_col: str,
    value_col: str,
    group_a: str,
    group_b: str,
    exclude_rows: list[int] | None = None,
    reported_p: float | None = None,
    sheet: str | None = None,
) -> dict[str, Any]:
    header, rows = load_table(path, sheet=sheet)
    if group_col not in header or value_col not in header:
        raise AuditError(
            f"columns not found: {group_col!r}, {value_col!r}",
            hint=f"Available columns: {', '.join(header)}",
        )
    g_idx = header.index(group_col)
    v_idx = header.index(value_col)
    excluded = set(exclude_rows or [])

    def collect(skip: set[int]) -> tuple[list[float], list[float], list[int]]:
        left: list[float] = []
        right: list[float] = []
        used_rows: list[int] = []
        for offset, row in enumerate(rows):
            excel_row = offset + 2
            if excel_row in skip:
                continue
            raw = row[v_idx].strip()
            if not raw:
                continue
            try:
                value = float(raw.replace(",", ""))
            except ValueError as exc:
                raise AuditError(
                    f"row {excel_row} value {raw!r} is not numeric.",
                    hint="Fix the source table or exclude the row.",
                ) from exc
            label = row[g_idx].strip()
            if label == group_a:
                left.append(value)
                used_rows.append(excel_row)
            elif label == group_b:
                right.append(value)
                used_rows.append(excel_row)
        return left, right, used_rows

    all_a, all_b, _ = collect(set())
    kept_a, kept_b, _ = collect(excluded)
    full = welch_t_test(all_a, all_b)
    reduced = welch_t_test(kept_a, kept_b) if excluded else full
    result = {
        "file": str(path),
        "group_col": group_col,
        "value_col": value_col,
        "group_a": group_a,
        "group_b": group_b,
        "excluded_rows": sorted(excluded),
        "all_points": full,
        "after_exclusions": reduced,
        "reported_p": reported_p,
        "note": (
            "This helper recomputes a Welch t-test from the table you provide. "
            "If the values were digitized from a plot, treat the p-value as approximate. "
            "A changed p-value is a numeric anomaly, not a finding about intent."
        ),
    }
    if reported_p is not None:
        result["reported_matches_all_points"] = abs(full["p_value"] - reported_p) < 5e-3
        result["reported_matches_after_exclusions"] = abs(reduced["p_value"] - reported_p) < 5e-3
    return result


def compare_sample_counts(
    *,
    stated: int,
    plotted: int,
    excluded: int = 0,
    exclusion_explained: bool = False,
) -> dict[str, Any]:
    if stated < 0 or plotted < 0 or excluded < 0:
        raise AuditError("sample counts cannot be negative.")
    missing = stated - plotted
    explained = exclusion_explained and excluded == missing and missing >= 0
    flag = missing != 0 and not explained
    return {
        "stated": stated,
        "plotted": plotted,
        "excluded": excluded,
        "exclusion_explained": exclusion_explained,
        "unexplained_difference": 0 if explained else missing,
        "flag": flag,
        "wording": "numeric anomaly" if flag else "counts agree or the exclusion is explained",
        "note": (
            "Compare the sample count in the methods or in a blot/lane count with the points "
            "shown in the corresponding chart. Flag unexplained exclusions."
        ),
    }


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _variance(values: list[float], mean: float) -> float:
    return sum((value - mean) ** 2 for value in values) / (len(values) - 1)


def _student_t_sf_two_sided(t_abs: float, df: float) -> float:
    # Two-sided survival from the regularized incomplete beta.
    x = df / (df + t_abs * t_abs)
    return _betainc(df / 2.0, 0.5, x)


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln_beta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(a * math.log(x) + b * math.log(1 - x) - ln_beta) / a
    # Continued fraction (Lentz) for I_x(a,b)
    if x > (a + 1) / (a + b + 2):
        return 1.0 - _betainc(b, a, 1 - x)
    return front * _betacf(a, b, x)


def _betacf(a: float, b: float, x: float, max_iter: int = 200, eps: float = 3e-14) -> float:
    am = 1.0
    bm = 1.0
    az = 1.0
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    bz = 1.0 - qab * x / qap
    previous = az
    for m in range(1, max_iter + 1):
        em = float(m)
        tem = em + em
        d = em * (b - em) * x / ((qam + tem) * (a + tem))
        ap = az + d * am
        bp = bz + d * bm
        d = -(a + em) * (qab + em) * x / ((a + tem) * (qap + tem))
        app = ap + d * az
        bpp = bp + d * bz
        if bpp == 0:
            bpp = 1e-30
        am = ap / bpp
        bm = bp / bpp
        az = app / bpp
        bz = 1.0
        if m > 1 and abs(az - previous) < eps * abs(az):
            return az
        previous = az
    return az
