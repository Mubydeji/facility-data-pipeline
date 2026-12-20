"""Check that each raw file has exactly the columns the pipeline expects.

A file with a renamed, missing or extra column is stopped here, with a message that names the
file and the column, before any model runs. Exit code 1 means the contract is broken.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

CONTRACT = Path(__file__).resolve().parent.parent / "contracts" / "raw_files.json"


def check(raw: Path) -> list[str]:
    problems = []
    for name, expected in json.loads(CONTRACT.read_text(encoding="utf-8")).items():
        path = raw / f"{name}.csv"
        if not path.exists():
            problems.append(f"{name}.csv: file is missing")
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle), [])
        problems += [f"{name}.csv: missing column {col}" for col in expected if col not in header]
        problems += [f"{name}.csv: unexpected column {col}" for col in header if col not in expected]
        if not problems and header != expected:
            problems.append(f"{name}.csv: columns are in a different order")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    args = parser.parse_args()
    problems = check(args.raw)
    for line in problems:
        print(f"CONTRACT BROKEN: {line}")
    if problems:
        sys.exit(1)
    print("Raw file contract: OK")


if __name__ == "__main__":
    main()
