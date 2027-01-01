"""Offline case setup, skill distribution and synthetic screen scoring."""
import argparse
import csv
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIRRORS = (".agents", ".claude", ".cursor")


def start(root, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name):
        raise ValueError("Use a short lowercase case ID with digits, underscores or dashes.")
    base = root / "audit-output"
    if base.is_symlink():
        raise ValueError("Choose a checkout without a linked output folder.")
    case = base / name
    case.mkdir(mode=0o700, parents=True, exist_ok=False)
    for folder in ("sources", "evidence", "reviews"):
        (case / folder).mkdir()
    for filename in ("scope.json", "evidence-card.md", "claim-impact.md",
                     "calibration.csv", "report.md"):
        shutil.copyfile(root / "templates" / filename, case / filename)
    (case / "notes.md").write_text(
        "# Case notes\n\nConfirm scope before collecting records.\n\n"
        "## Sources and retrieval dates\n\n## Versions and exclusions\n\n"
        "## Unresolved questions\n\n## Next check\n", encoding="utf-8")
    return case


def inventory(folder):
    if folder.is_symlink():
        raise ValueError(f"Linked folder {folder}")
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Linked skill file or folder {path}")
        if path.is_file() and path.name != ".DS_Store" and "__pycache__" not in path.parts:
            files[path.relative_to(folder)] = path.read_bytes()
    return files


def check(root, sync=False):
    source = inventory(root / "skills")
    if not source:
        raise ValueError("Missing skills")
    for name in {p.parts[0] for p in source}:
        text = source.get(Path(name, "SKILL.md"), b"").decode()
        header = text.split("---", 2)
        if (len(header) != 3 or header[0] or f"name: {name}" not in header[1].splitlines()
                or not re.search(r"^description: +\S", header[1], re.M)):
            raise ValueError(f"Invalid skill header for {name}")
    errors = []
    for tool in MIRRORS:
        folder = root / tool / "skills"
        if folder.parent.is_symlink():
            raise ValueError(f"Linked editor folder {tool}")
        actual = inventory(folder)
        for key in sorted(source.keys() | actual.keys()):
            if source.get(key) == actual.get(key):
                continue
            target = folder / key
            if sync and key in source and key not in actual:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(source[key])
            else:
                errors.append(str(target.relative_to(root)))
    if errors:
        raise ValueError("Review differing or missing files\n" + "\n".join(errors))
    return len({p.parts[0] for p in source})


def score(path):
    counts, seen = {}, set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, []) != ["check", "id", "expected", "observed"]:
            raise ValueError("Use templates/calibration.csv headers")
        for number, row in enumerate(rows, 2):
            if len(row) != 4:
                raise ValueError(f"Invalid row {number}")
            check_id, item, expected, observed = (x.strip() for x in row)
            key = check_id, item
            if (not all(key) or key in seen or expected not in ("flag", "clear")
                    or observed not in ("flag", "clear", "gap")):
                raise ValueError(f"Invalid or duplicate row {number}")
            seen.add(key)
            c = counts.setdefault(check_id, [0, 0, 0, 0, 0])
            if observed == "gap":
                c[4] += 1
                continue
            offset = 0 if expected == "flag" else 2
            c[offset] += int(observed == "flag")
            c[offset + 1] += 1
    if not counts:
        raise ValueError("No observations")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("start").add_argument("case")
    commands.add_parser("score").add_argument("file", type=Path)
    commands.add_parser("check")
    commands.add_parser("sync")
    try:
        if (args := parser.parse_args()).action == "start":
            print(start(ROOT, args.case))
        elif args.action == "score":
            print("Check | Recovered | False alarms | Gaps")
            for name, (tp, positives, fp, controls, gaps) in score(args.file).items():
                recovery = f"{tp}/{positives}" if positives else "unknown"
                alarms = f"{fp}/{controls}" if controls else "unknown"
                print(f"{name} | {recovery} | {alarms} | {gaps}")
        else:
            print(check(ROOT, args.action == "sync"), "skills match across all editors")
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
