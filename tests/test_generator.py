import csv
import json
import re

from generator.generate import COMMODITIES, N_FACILITIES, generate


def facility_number(raw_id: str) -> int:
    """The number inside an id, whatever its format (F0012, f12, ' F0012 ')."""
    return int(re.search(r"\d+", raw_id).group())


def read(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_same_seed_gives_the_same_files(tmp_path):
    generate(tmp_path / "a", seed=1)
    generate(tmp_path / "b", seed=1)
    for name in ("facility_register", "stock_reports", "survey_submissions", "indicators"):
        assert (tmp_path / "a" / f"{name}.csv").read_bytes() == (tmp_path / "b" / f"{name}.csv").read_bytes()


def test_different_seed_gives_different_files(tmp_path):
    generate(tmp_path / "a", seed=1)
    generate(tmp_path / "b", seed=2)
    assert (tmp_path / "a" / "stock_reports.csv").read_bytes() != (tmp_path / "b" / "stock_reports.csv").read_bytes()


def test_manifest_matches_the_files(tmp_path):
    manifest = generate(tmp_path)
    saved = json.loads((tmp_path / "_planted_errors.json").read_text(encoding="utf-8"))
    assert saved == manifest
    stock = read(tmp_path / "stock_reports.csv")
    assert len(stock) == manifest["rows_written"]["stock_reports"]
    assert sum(r["unit"] == "box" for r in stock) == manifest["planted"]["stock_box_unit_rows"]
    orphans = sum(facility_number(r["facility_id"]) >= 9000 for r in stock)
    assert orphans == manifest["planted"]["stock_orphan_rows"]


def test_register_has_only_made_up_codes(tmp_path):
    generate(tmp_path)
    register = read(tmp_path / "facility_register.csv")
    assert {r["facility_id"] for r in register} == {f"F{n:04d}" for n in range(1, N_FACILITIES + 1)}
    assert all(r["facility_name"].startswith("Facility ") for r in register)
    assert {r["lga_code"] for r in register} <= {f"LGA_{c}" for c in "ABCDEF"}


def test_stock_covers_every_facility_month_and_commodity(tmp_path):
    generate(tmp_path)
    stock = read(tmp_path / "stock_reports.csv")
    keys = {(facility_number(r["facility_id"]), r["report_month"], r["commodity"]) for r in stock}
    real = {k for k in keys if k[0] < 9000}
    assert len(real) == N_FACILITIES * 12 * len(COMMODITIES)
