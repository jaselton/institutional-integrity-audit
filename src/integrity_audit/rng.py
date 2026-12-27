"""Call the upstream rngdetect tool. This package does not copy that detector."""

from __future__ import annotations

import hashlib
import json
import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

from integrity_audit.errors import AuditError

RNGDETECT_URL = "https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector"
FETCHPDF_URL = "https://github.com/The-Metascience-Observatory/fetchpdf"


def rngdetect_path() -> str | None:
    return shutil.which("rngdetect")


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def screen(
    target: str | Path,
    *,
    out_dir: str | Path | None = None,
    margin_bits: str = "auto",
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    binary = rngdetect_path()
    if not binary:
        raise AuditError(
            "rngdetect is not installed.",
            hint=(
                f"Install the upstream tool from {RNGDETECT_URL} "
                "(Apache-2.0). This repository calls rngdetect; it does not vendor it. "
                f"fetchpdf ({FETCHPDF_URL}) can download papers and supplements."
            ),
            exit_code=2,
        )
    path = Path(target)
    if not path.exists():
        raise AuditError(f"file not found: {path}", hint="Pass a spreadsheet, figure, or paper folder.")
    command = [binary, "screen", str(path), "--margin-bits", str(margin_bits)]
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        command.extend(["--out", str(out_dir)])
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise AuditError(
            f"rngdetect timed out after {timeout_seconds}s.",
            hint="Cap the time per paper and screen source-data spreadsheets first.",
            exit_code=1,
        ) from exc
    result = {
        "tool": "rngdetect",
        "upstream": RNGDETECT_URL,
        "license": "Apache-2.0",
        "command": command,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "input_sha256": file_sha256(path) if path.is_file() else None,
        "note": (
            "A hit means values match seeded RNG output. Report it as "
            "'values match seeded RNG output and are not disclosed as simulated' only after "
            "rngdetect verify and a check for disclosed simulation, plot jitter, imputation, "
            "power analysis, randomized allocation, or bootstrap/permutation tests. "
            "A match shows where the numbers came from, not intent. A miss is not proof the data is clean."
        ),
    }
    if completed.returncode != 0:
        raise AuditError(
            f"rngdetect exited with status {completed.returncode}.",
            hint=(completed.stderr or completed.stdout or "See rngdetect --help.")[:400],
            exit_code=1,
        )
    return result


def verify_recipe(
    values: list[float],
    *,
    generator: str,
    seed: int,
    loc: float = 0.0,
    scale: float = 1.0,
    decimals: int | None = None,
) -> dict[str, Any]:
    generated = _generate(generator, seed, len(values), loc=loc, scale=scale, decimals=decimals)
    matches = []
    for index, (reported, regen) in enumerate(zip(values, generated), start=1):
        matches.append(
            {
                "index": index,
                "reported": reported,
                "regenerated": regen,
                "match": _same(reported, regen, decimals),
            }
        )
    matched = sum(1 for row in matches if row["match"])
    return {
        "generator": generator,
        "seed": seed,
        "loc": loc,
        "scale": scale,
        "decimals": decimals,
        "n": len(values),
        "matching_points": matched,
        "all_match": matched == len(values) and len(values) > 0,
        "recipe": _recipe_text(generator, seed, loc, scale, decimals, len(values)),
        "table": matches,
        "note": (
            "This recipe check regenerates a claimed stream. It does not replace rngdetect. "
            "Use rngdetect to screen unknown files, then verify every hit digit by digit."
        ),
    }


def _generate(
    generator: str,
    seed: int,
    n: int,
    *,
    loc: float,
    scale: float,
    decimals: int | None,
) -> list[float]:
    name = generator.strip().lower()
    values: list[float]
    if name in {"python", "python_random", "random"}:
        rng = random.Random(seed)
        values = [loc + scale * rng.gauss(0.0, 1.0) for _ in range(n)]
    elif name in {"python_uniform", "random_uniform"}:
        rng = random.Random(seed)
        values = [loc + scale * rng.random() for _ in range(n)]
    elif name in {"numpy", "numpy_legacy", "np"}:
        try:
            import numpy as np  # type: ignore
        except ImportError as exc:
            raise AuditError(
                "NumPy is not installed, so this recipe cannot be regenerated here.",
                hint="Install numpy, or use rngdetect verify on the original screen result.",
            ) from exc
        rng = np.random.RandomState(seed)
        values = [float(loc + scale * rng.normal()) for _ in range(n)]
    else:
        raise AuditError(
            f"unsupported recipe generator: {generator}",
            hint="Supported here: python, python_uniform, numpy. For other generators use rngdetect verify.",
        )
    if decimals is not None:
        values = [round(value, decimals) for value in values]
    return values


def _same(left: float, right: float, decimals: int | None) -> bool:
    if decimals is not None:
        return round(left, decimals) == round(right, decimals)
    return abs(left - right) <= 1e-12


def _recipe_text(
    generator: str,
    seed: int,
    loc: float,
    scale: float,
    decimals: int | None,
    n: int,
) -> str:
    core = f"{generator} seed {seed}; loc={loc}; scale={scale}; n={n}"
    if decimals is not None:
        return core + f"; round to {decimals} decimals"
    return core
