import csv
import shutil
import subprocess
import sys
from pathlib import Path

from generator.generate import generate

ROOT = Path(__file__).resolve().parent.parent


def run_check(raw: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_contract.py"), "--raw", str(raw)],
        capture_output=True,
        text=True,
        check=False,
    )


def rewrite_header(path: Path, change) -> None:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    rows[0] = change(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def test_clean_files_pass(tmp_path):
    generate(tmp_path)
    result = run_check(tmp_path)
    assert result.returncode == 0
    assert "OK" in result.stdout


def test_a_renamed_column_is_stopped_and_named(tmp_path):
    generate(tmp_path)
    rewrite_header(tmp_path / "stock_reports.csv", lambda h: ["closing" if c == "closing_balance" else c for c in h])
    result = run_check(tmp_path)
    assert result.returncode == 1
    assert "stock_reports.csv: missing column closing_balance" in result.stdout
    assert "stock_reports.csv: unexpected column closing" in result.stdout


def test_a_missing_file_is_stopped(tmp_path):
    generate(tmp_path)
    (tmp_path / "indicators.csv").unlink()
    result = run_check(tmp_path)
    assert result.returncode == 1
    assert "indicators.csv: file is missing" in result.stdout


def test_make_build_stops_before_dbt_when_the_contract_is_broken(tmp_path):
    raw = tmp_path / "raw"
    generate(raw)
    rewrite_header(raw / "survey_submissions.csv", lambda h: h[::-1])
    result = subprocess.run(
        ["make", "-C", str(ROOT), "build", f"RAW_DIR={raw}", f"DB={tmp_path / 'p.duckdb'}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "CONTRACT BROKEN" in result.stdout
    assert "Running with dbt" not in result.stdout
    assert not (tmp_path / "p.duckdb").exists()
    shutil.rmtree(raw)
