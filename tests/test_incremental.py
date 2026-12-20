"""The fact tables load in steps. The result must equal a full load, and a rerun must change nothing."""

import csv
import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from generator.generate import generate

ROOT = Path(__file__).resolve().parent.parent
TABLES = {
    "fct_stock_monthly": "facility_id, report_month, commodity",
    "fct_survey_visit": "facility_id, report_month, commodity",
}


def make(target: str, raw: Path, db: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["make", "-C", str(ROOT), target, f"RAW_DIR={raw}", f"DB={db}"], capture_output=True, text=True, check=False
    )


def table(db: Path, name: str) -> list[tuple]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        return con.execute(f"select * from {name} order by {TABLES[name]}").fetchall()
    finally:
        con.close()


def keep_rows_up_to(path: Path, date_column: int, cutoff: str) -> None:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    kept = [rows[0]] + [r for r in rows[1:] if r[date_column] <= cutoff]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(kept)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("incremental")
    full_raw, part_raw = base / "full", base / "part"
    generate(full_raw)
    shutil.copytree(full_raw, part_raw)
    # First load: only what was submitted or visited by 31 July 2025.
    keep_rows_up_to(part_raw / "stock_reports.csv", 9, "2025-07-31")
    keep_rows_up_to(part_raw / "survey_submissions.csv", 2, "2025-07-31")
    first = make("load", part_raw, base / "step.duckdb")
    rows_after_first = {name: len(table(base / "step.duckdb", name)) for name in TABLES}
    # Second load: the full files arrive, the database is kept.
    shutil.copy(full_raw / "stock_reports.csv", part_raw / "stock_reports.csv")
    shutil.copy(full_raw / "survey_submissions.csv", part_raw / "survey_submissions.csv")
    second = make("incremental", part_raw, base / "step.duckdb")
    third = make("incremental", part_raw, base / "step.duckdb")
    after_second = {name: table(base / "step.duckdb", name) for name in TABLES}
    make("build", full_raw, base / "full.duckdb")
    return {
        "base": base,
        "first": first,
        "second": second,
        "third": third,
        "rows_after_first": rows_after_first,
        "after_second": after_second,
    }


def test_both_loads_succeed_and_all_tests_pass(runs):
    assert runs["first"].returncode == 0, runs["first"].stdout[-2000:]
    assert runs["second"].returncode == 0, runs["second"].stdout[-2000:]


def test_the_first_load_holds_only_part_of_the_data(runs):
    for name, n in runs["rows_after_first"].items():
        assert 0 < n < len(table(runs["base"] / "full.duckdb", name))


@pytest.mark.parametrize("name", list(TABLES))
def test_loading_in_two_steps_gives_the_same_table_as_one_full_load(runs, name):
    assert runs["after_second"][name] == table(runs["base"] / "full.duckdb", name)


@pytest.mark.parametrize("name", list(TABLES))
def test_running_again_with_no_new_data_changes_nothing(runs, name):
    assert runs["third"].returncode == 0, runs["third"].stdout[-2000:]
    assert table(runs["base"] / "step.duckdb", name) == runs["after_second"][name]
