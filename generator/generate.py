"""Seeded generator for made-up facility data.

Nothing here comes from a real facility, place, form or figure. Facilities are plain codes
(F0001 to F0150) in six made-up areas (LGA_A to LGA_F). The generator plants known errors in
the data and writes a count of each one to _planted_errors.json, so the pipeline can be
checked against what was planted.

Run: python -m generator.generate --out data/raw
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20251231
N_FACILITIES = 150
LGAS = ["LGA_A", "LGA_B", "LGA_C", "LGA_D", "LGA_E", "LGA_F"]
FACILITY_TYPES = {
    "Health post": 1,
    "Dispensary": 2,
    "Primary health centre": 4,
    "Comprehensive health centre": 8,
}
OWNERSHIP = ["Public", "Faith-based", "Private"]
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]
SNAPSHOT_DATE = date(2026, 3, 1)

# commodity: (monthly use at size 1, units in one box)
COMMODITIES = {
    "AL": (120, 24),
    "RDT": (100, 25),
    "OXYTOCIN": (20, 10),
    "ORS": (60, 20),
    "ZINC": (60, 10),
}
DATA_ELEMENTS = ["malaria_tests", "malaria_positive", "ors_zinc_treatments", "deliveries"]

RATES = {
    "register_duplicate": 0.04,
    "stock_duplicate": 0.02,
    "stock_late": 0.15,
    "stock_missing_closing": 0.015,
    "stock_missing_issued": 0.01,
    "stock_box_unit": 0.02,
    "stock_reconcile_break": 0.015,
    "id_format_noise": 0.02,
    "orphan": 0.01,
    "survey_visit": 0.25,
    "survey_repeat_visit": 0.04,
    "survey_missing": 0.01,
    "survey_big_deviation": 0.05,
    "indicator_duplicate": 0.01,
    "indicator_blank": 0.03,
    "indicator_na": 0.01,
    "indicator_positive_above_tests": 0.01,
}

STOCK_COLUMNS = [
    "report_id",
    "facility_id",
    "report_month",
    "commodity",
    "unit",
    "opening_balance",
    "received",
    "issued",
    "closing_balance",
    "submitted_date",
]
SURVEY_COLUMNS = [
    "submission_id",
    "facility_id",
    "visit_date",
    "enumerator_code",
    "commodity",
    "observed_count",
]
INDICATOR_COLUMNS = ["org_unit", "period", "data_element", "value", "last_updated"]
REGISTER_COLUMNS = [
    "facility_id",
    "facility_name",
    "lga_code",
    "facility_type",
    "ownership",
    "registered_date",
    "updated_date",
]


def month_start(month: str) -> date:
    return date(int(month[:4]), int(month[5:7]), 1)


def month_end(month: str) -> date:
    first = month_start(month)
    nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def facility_code(n: int) -> str:
    return f"F{n:04d}"


def noisy_id(rng: random.Random, facility_id: str) -> tuple[str, bool]:
    """Return the id, sometimes with a wrong format (case, missing zeros, spaces)."""
    if rng.random() >= RATES["id_format_noise"]:
        return facility_id, False
    n = int(facility_id[1:])
    return rng.choice([facility_id.lower(), f"F{n}", f" {facility_id} ", f"{facility_id.lower()} "]), True


def blank(value: object) -> object:
    return "" if value is None else value


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: blank(row.get(c)) for c in columns})


def build_register(rng: random.Random) -> tuple[list[dict], list[dict], dict]:
    facilities = []
    for n in range(1, N_FACILITIES + 1):
        facilities.append(
            {
                "facility_id": facility_code(n),
                "facility_name": f"Facility {n:04d}",
                "lga_code": rng.choice(LGAS),
                "facility_type": rng.choice(list(FACILITY_TYPES)),
                "ownership": rng.choice(OWNERSHIP),
                "registered_date": (date(2015, 1, 1) + timedelta(days=rng.randint(0, 3600))).isoformat(),
                "updated_date": (date(2025, 1, 1) + timedelta(days=rng.randint(0, 150))).isoformat(),
            }
        )
    rows = list(facilities)
    duplicates = 0
    for fac in facilities:
        if rng.random() < RATES["register_duplicate"]:
            stale = dict(fac)
            others = [t for t in FACILITY_TYPES if t != fac["facility_type"]]
            stale["facility_type"] = rng.choice(others)
            stale["updated_date"] = (date.fromisoformat(fac["updated_date"]) - timedelta(days=100)).isoformat()
            rows.append(stale)
            duplicates += 1
    return facilities, rows, {"register_duplicate_rows": duplicates}


def build_stock(rng: random.Random, facilities: list[dict]) -> tuple[list[dict], dict[tuple, int], dict]:
    counts = {
        "stock_duplicate_rows": 0,
        "stock_orphan_rows": 0,
        "stock_id_format_noise_rows": 0,
        "stock_box_unit_rows": 0,
        "stock_missing_closing_rows": 0,
        "stock_missing_issued_rows": 0,
        "stock_reconcile_break_rows": 0,
        "stock_late_rows": 0,
    }
    truth: dict[tuple, int] = {}
    base: list[dict] = []
    for fac in facilities:
        size = FACILITY_TYPES[fac["facility_type"]]
        for commodity, (use, _box) in COMMODITIES.items():
            closing_prev = rng.randint(0, use * size)
            for month in MONTHS:
                demand = max(0, int(use * size * rng.uniform(0.6, 1.4)))
                received = 0 if rng.random() < 0.3 else int(demand * rng.uniform(0.8, 2.2))
                available = closing_prev + received
                issued = min(demand, available)
                closing = available - issued
                truth[(fac["facility_id"], month, commodity)] = closing
                row = {
                    "facility_id": fac["facility_id"],
                    "report_month": month,
                    "commodity": commodity,
                    "unit": "unit",
                    "opening_balance": closing_prev,
                    "received": received,
                    "issued": issued,
                    "closing_balance": closing,
                }
                if rng.random() < RATES["stock_reconcile_break"]:
                    row["closing_balance"] = closing + rng.randint(5, 50)
                    counts["stock_reconcile_break_rows"] += 1
                if rng.random() < RATES["stock_missing_closing"]:
                    row["closing_balance"] = None
                    counts["stock_missing_closing_rows"] += 1
                if rng.random() < RATES["stock_missing_issued"]:
                    row["issued"] = None
                    counts["stock_missing_issued_rows"] += 1
                if rng.random() < RATES["stock_late"]:
                    offset = rng.randint(16, 40)
                    counts["stock_late_rows"] += 1
                else:
                    offset = rng.randint(4, 15)
                row["submitted_date"] = month_end(month) + timedelta(days=offset)
                base.append(row)
                closing_prev = closing

    rows: list[dict] = []
    for row in base:
        rows.append(row)
        if rng.random() < RATES["stock_duplicate"]:
            earlier = dict(row)
            earlier["submitted_date"] = row["submitted_date"] - timedelta(days=rng.randint(1, 3))
            if earlier["issued"] is not None:
                earlier["issued"] = earlier["issued"] + rng.randint(1, 20)
            rows.append(earlier)
            counts["stock_duplicate_rows"] += 1

    used = {(r["facility_id"], r["report_month"], r["commodity"]) for r in rows}
    target = round(len(base) * RATES["orphan"])
    while counts["stock_orphan_rows"] < target:
        key = (facility_code(rng.randint(9001, 9030)), rng.choice(MONTHS), rng.choice(list(COMMODITIES)))
        if key in used:
            continue
        used.add(key)
        opening = rng.randint(0, 200)
        received = rng.randint(0, 200)
        issued = rng.randint(0, opening + received)
        rows.append(
            {
                "facility_id": key[0],
                "report_month": key[1],
                "commodity": key[2],
                "unit": "unit",
                "opening_balance": opening,
                "received": received,
                "issued": issued,
                "closing_balance": opening + received - issued,
                "submitted_date": month_end(key[1]) + timedelta(days=rng.randint(4, 15)),
            }
        )
        counts["stock_orphan_rows"] += 1

    rows.sort(key=lambda r: (r["submitted_date"], r["facility_id"], r["commodity"]))
    for i, row in enumerate(rows, start=1):
        row["report_id"] = f"R{i:06d}"
        is_orphan = row["facility_id"].startswith("F9")
        if not is_orphan and rng.random() < RATES["stock_box_unit"]:
            box = COMMODITIES[row["commodity"]][1]
            for col in ("opening_balance", "received", "issued", "closing_balance"):
                if row[col] is not None:
                    row[col] = f"{row[col] / box:.6f}"
            row["unit"] = "box"
            counts["stock_box_unit_rows"] += 1
        row["facility_id"], noisy = noisy_id(rng, row["facility_id"]) if not is_orphan else (row["facility_id"], False)
        counts["stock_id_format_noise_rows"] += noisy
        row["submitted_date"] = row["submitted_date"].isoformat()
    return rows, truth, counts


def build_survey(rng: random.Random, facilities: list[dict], truth: dict[tuple, int]) -> tuple[list[dict], dict]:
    counts = {
        "survey_repeat_rows": 0,
        "survey_orphan_rows": 0,
        "survey_id_format_noise_rows": 0,
        "survey_big_deviation_rows": 0,
        "survey_missing_rows": 0,
    }
    rows: list[dict] = []
    visit_no = 0

    def visit_rows(fac_id: str, month: str, visit_date: date) -> list[dict]:
        nonlocal visit_no
        visit_no += 1
        enumerator = f"E{rng.randint(1, 12):02d}"
        out = []
        for commodity in COMMODITIES:
            true_stock = truth[(fac_id, month, commodity)]
            spread = round(true_stock * 0.03)
            observed: int | None = max(0, true_stock + rng.randint(-spread, spread))
            if rng.random() < RATES["survey_big_deviation"] and true_stock >= 20:
                factor = rng.choice([rng.uniform(0.4, 0.7), rng.uniform(1.3, 1.6)])
                observed = round(true_stock * factor)
                counts["survey_big_deviation_rows"] += 1
            if rng.random() < RATES["survey_missing"]:
                observed = None
                counts["survey_missing_rows"] += 1
            out.append(
                {
                    "submission_id": f"S{visit_no:06d}",
                    "facility_id": fac_id,
                    "visit_date": visit_date,
                    "enumerator_code": enumerator,
                    "commodity": commodity,
                    "observed_count": observed,
                }
            )
        return out

    for month in MONTHS:
        for fac in facilities:
            if rng.random() >= RATES["survey_visit"]:
                continue
            first_day = month_start(month)
            visit_date = first_day + timedelta(days=rng.randint(4, 24))
            rows.extend(visit_rows(fac["facility_id"], month, visit_date))
            if rng.random() < RATES["survey_repeat_visit"]:
                rows.extend(visit_rows(fac["facility_id"], month, visit_date + timedelta(days=rng.randint(1, 4))))
                counts["survey_repeat_rows"] += len(COMMODITIES)

    used = {(r["facility_id"], r["visit_date"].strftime("%Y-%m"), r["commodity"]) for r in rows}
    target = round(len(rows) * RATES["orphan"])
    while counts["survey_orphan_rows"] < target:
        month = rng.choice(MONTHS)
        key = (facility_code(rng.randint(9001, 9030)), month, rng.choice(list(COMMODITIES)))
        if key in used:
            continue
        used.add(key)
        rows.append(
            {
                "submission_id": f"S{visit_no + counts['survey_orphan_rows'] + 1:06d}",
                "facility_id": key[0],
                "visit_date": month_start(month) + timedelta(days=rng.randint(4, 24)),
                "enumerator_code": f"E{rng.randint(1, 12):02d}",
                "commodity": key[2],
                "observed_count": rng.randint(0, 200),
            }
        )
        counts["survey_orphan_rows"] += 1

    rows.sort(key=lambda r: (r["visit_date"], r["submission_id"], r["commodity"]))
    for row in rows:
        if not row["facility_id"].startswith("F9"):
            row["facility_id"], noisy = noisy_id(rng, row["facility_id"])
            counts["survey_id_format_noise_rows"] += noisy
        row["visit_date"] = row["visit_date"].isoformat()
    return rows, counts


def build_indicators(rng: random.Random, facilities: list[dict]) -> tuple[list[dict], dict]:
    counts = {
        "indicator_duplicate_rows": 0,
        "indicator_orphan_rows": 0,
        "indicator_id_format_noise_rows": 0,
        "indicator_blank_rows": 0,
        "indicator_na_rows": 0,
        "indicator_positive_above_tests_rows": 0,
    }
    base: list[dict] = []
    for fac in facilities:
        size = FACILITY_TYPES[fac["facility_type"]]
        for month in MONTHS:
            period = month.replace("-", "")
            updated = month_end(month) + timedelta(days=rng.randint(5, 20))
            tests = rng.randint(10 * size, 60 * size)
            positive = rng.randint(0, tests // 2)
            if rng.random() < RATES["indicator_positive_above_tests"]:
                positive = tests + rng.randint(1, 10)
                counts["indicator_positive_above_tests_rows"] += 1
            values = {
                "malaria_tests": tests,
                "malaria_positive": positive,
                "ors_zinc_treatments": rng.randint(5 * size, 30 * size),
                "deliveries": rng.randint(0, 6 * size),
            }
            for element in DATA_ELEMENTS:
                value: object = values[element]
                roll = rng.random()
                if roll < RATES["indicator_blank"]:
                    value = ""
                    counts["indicator_blank_rows"] += 1
                elif roll < RATES["indicator_blank"] + RATES["indicator_na"]:
                    value = "NA"
                    counts["indicator_na_rows"] += 1
                base.append(
                    {
                        "org_unit": fac["facility_id"],
                        "period": period,
                        "data_element": element,
                        "value": value,
                        "last_updated": updated,
                    }
                )

    rows: list[dict] = []
    for row in base:
        rows.append(row)
        if rng.random() < RATES["indicator_duplicate"]:
            later = dict(row)
            later["last_updated"] = row["last_updated"] + timedelta(days=rng.randint(1, 5))
            rows.append(later)
            counts["indicator_duplicate_rows"] += 1

    used = {(r["org_unit"], r["period"], r["data_element"]) for r in rows}
    target = round(len(base) * RATES["orphan"])
    while counts["indicator_orphan_rows"] < target:
        key = (facility_code(rng.randint(9001, 9030)), rng.choice(MONTHS).replace("-", ""), rng.choice(DATA_ELEMENTS))
        if key in used:
            continue
        used.add(key)
        rows.append(
            {
                "org_unit": key[0],
                "period": key[1],
                "data_element": key[2],
                "value": rng.randint(0, 100),
                "last_updated": SNAPSHOT_DATE - timedelta(days=rng.randint(20, 200)),
            }
        )
        counts["indicator_orphan_rows"] += 1

    rows.sort(key=lambda r: (r["last_updated"], r["org_unit"], r["data_element"]))
    for row in rows:
        if not row["org_unit"].startswith("F9"):
            row["org_unit"], noisy = noisy_id(rng, row["org_unit"])
            counts["indicator_id_format_noise_rows"] += noisy
        row["last_updated"] = row["last_updated"].isoformat()
    return rows, counts


def generate(out_dir: Path, seed: int = SEED) -> dict:
    """Write the four raw files and the manifest of planted errors. Return the manifest."""
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    facilities, register_rows, register_counts = build_register(rng)
    stock_rows, truth, stock_counts = build_stock(rng, facilities)
    survey_rows, survey_counts = build_survey(rng, facilities, truth)
    indicator_rows, indicator_counts = build_indicators(rng, facilities)

    write_csv(out_dir / "facility_register.csv", REGISTER_COLUMNS, register_rows)
    write_csv(out_dir / "stock_reports.csv", STOCK_COLUMNS, stock_rows)
    write_csv(out_dir / "survey_submissions.csv", SURVEY_COLUMNS, survey_rows)
    write_csv(out_dir / "indicators.csv", INDICATOR_COLUMNS, indicator_rows)

    manifest = {
        "seed": seed,
        "rows_written": {
            "facility_register": len(register_rows),
            "stock_reports": len(stock_rows),
            "survey_submissions": len(survey_rows),
            "indicators": len(indicator_rows),
        },
        "planted": {**register_counts, **stock_counts, **survey_counts, **indicator_counts},
    }
    (out_dir / "_planted_errors.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    manifest = generate(args.out, args.seed)
    for name, n in manifest["rows_written"].items():
        print(f"{name}: {n} rows")


if __name__ == "__main__":
    main()
