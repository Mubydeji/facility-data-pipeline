"""Run the whole pipeline on generated data, then run it on data with one bad row added."""

import csv
import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from generator.generate import COMMODITIES, N_FACILITIES, generate

ROOT = Path(__file__).resolve().parent.parent


def build(raw: Path, db: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["make", "-C", str(ROOT), "build", f"RAW_DIR={raw}", f"DB={db}"],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    base = tmp_path_factory.mktemp("clean")
    raw, db = base / "raw", base / "p.duckdb"
    manifest = generate(raw)
    result = build(raw, db)
    return {"raw": raw, "db": db, "result": result, "manifest": manifest}


def query(clean, sql):
    con = duckdb.connect(str(clean["db"]), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_clean_data_passes_every_dbt_test(clean):
    assert clean["result"].returncode == 0, clean["result"].stdout[-3000:]
    assert "ERROR=0" in clean["result"].stdout


def test_one_row_per_facility_month_and_commodity(clean):
    assert query(clean, "select count(*) from fct_stock_monthly")[0][0] == N_FACILITIES * 12 * len(COMMODITIES)
    assert query(clean, "select count(*) from dim_facility")[0][0] == N_FACILITIES


def test_every_planted_duplicate_orphan_and_bad_id_is_found(clean):
    planted = clean["manifest"]["planted"]
    rejected = dict(query(clean, "select source || '/' || reason, count(*) from rejected_records group by 1"))
    assert rejected["stock_report/superseded_submission"] == planted["stock_duplicate_rows"]
    assert rejected["stock_report/unknown_facility"] == planted["stock_orphan_rows"]
    assert rejected["survey/superseded_visit"] == planted["survey_repeat_rows"]
    assert rejected["survey/unknown_facility"] == planted["survey_orphan_rows"]
    assert rejected["indicator/superseded_update"] == planted["indicator_duplicate_rows"]
    assert rejected["indicator/unknown_facility"] == planted["indicator_orphan_rows"]


def test_latest_submission_is_the_one_kept(clean):
    raw = clean["raw"]
    wrong = query(
        clean,
        f"""
        with raw as (
            select 'F' || lpad(regexp_extract(facility_id, '(\\d+)', 1), 4, '0') as fid,
                report_month, commodity, max(cast(submitted_date as date)) as latest
            from read_csv('{raw}/stock_reports.csv', all_varchar=true)
            group by all
        )
        select count(*) from fct_stock_monthly f
        join raw on raw.fid = f.facility_id
            and cast(raw.report_month || '-01' as date) = f.report_month and raw.commodity = f.commodity
        where f.submitted_date <> raw.latest
        """,
    )
    assert wrong[0][0] == 0


def test_box_units_are_converted_to_base_units(clean):
    raw = clean["raw"]
    rows = query(
        clean,
        f"""
        select r.report_id, cast(r.closing_balance as double) * u.box_size, s.closing_balance
        from read_csv('{raw}/stock_reports.csv', all_varchar=true) r
        join stg_stock_report s using (report_id)
        join commodity_units u on u.commodity = r.commodity
        where r.unit = 'box' and r.closing_balance is not null
        """,
    )
    assert len(rows) > 50
    assert all(abs(expected - got) < 0.5 for _, expected, got in rows)


def test_bad_values_are_flagged_not_hidden(clean):
    assert query(clean, "select count(*) from fct_stock_monthly where reconciles = false")[0][0] > 0
    assert query(clean, "select count(*) from fct_stock_monthly where is_late")[0][0] > 0
    assert query(clean, "select count(*) from fct_indicator_monthly where positive_exceeds_tests")[0][0] > 0


def edit_stock(raw: Path):
    # A later report for an existing facility, month and commodity, with negative stock issued.
    with (raw / "stock_reports.csv").open("a", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerow(["R999999", "F0001", "2025-03", "AL", "unit", 100, 0, -50, 150, "2026-02-20"])


def edit_register(raw: Path):
    # A later register entry that puts a facility in an area that does not exist.
    with (raw / "facility_register.csv").open("a", newline="", encoding="utf-8") as handle:
        row = ["F0001", "Facility 0001", "LGA_Z", "Dispensary", "Public", "2020-01-01", "2025-12-31"]
        csv.writer(handle).writerow(row)


def edit_drop_a_month(raw: Path):
    # The feed lost every stock report for June.
    path = raw / "stock_reports.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    kept = [rows[0]] + [r for r in rows[1:] if r[2] != "2025-06"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(kept)


def edit_stop_the_feed(raw: Path):
    # The feed stopped: nothing was submitted after October.
    path = raw / "stock_reports.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    kept = [rows[0]] + [r for r in rows[1:] if r[9] <= "2025-11-30"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(kept)


@pytest.mark.parametrize(
    ("edit", "failing_test"),
    [
        (edit_stock, "assert_no_negative_stock"),
        (edit_register, "accepted_values_dim_facility_lga_code"),
        (edit_drop_a_month, "assert_all_months_have_normal_volume"),
        (edit_stop_the_feed, "assert_stock_is_fresh"),
    ],
)
def test_a_seeded_bad_row_makes_the_tests_fail(tmp_path, clean, edit, failing_test):
    raw = tmp_path / "raw"
    shutil.copytree(clean["raw"], raw)
    edit(raw)
    result = build(raw, tmp_path / "bad.duckdb")
    assert result.returncode != 0
    assert any(failing_test in line and "FAIL" in line for line in result.stdout.splitlines()), result.stdout[-3000:]
