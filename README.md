# Cleaning health facility records

A data pipeline for health facility stock, survey and indicator data. It runs on made-up data
and ends with clean tables, 31 data tests and a report of what it rejected and why. It loads in
steps, refuses files whose columns change, and runs on a schedule.

```
make all
```

That one command builds a virtual environment, generates the data, builds the tables with
dbt and DuckDB, runs every test and writes `outputs/report.md`. It needs Python 3.12 and make.

## What is in it

- `generator/`: a seeded generator. Same seed, same files. It plants known errors and writes
  a count of each to `_planted_errors.json`.
- `dbt/`: the models (staging, then marts), the data tests and one seed.
- `contracts/` and `scripts/check_contract.py`: the columns each raw file must have.
- `scripts/report.py`: compares planted errors with errors found.
- `tests/`: 25 pytest tests, including the ones that run the whole pipeline.
- `.github/workflows/scheduled-run.yml`: runs the pipeline every Monday.
- `docs/design.md`: the design, the rules and what "done" means.

## Result

On the generated data the pipeline kept 9,000 stock reports (150 facilities, 12 months, 5
commodities). It rejected 249 stock rows: 159 replaced by a later submission and 90 from
facilities that are not in the register. It also fixed 192 badly typed facility ids. The full
table of planted errors against errors found is in [outputs/report.md](outputs/report.md).
Every row matches.

## Checking that the tests catch errors

Passing tests prove little unless bad data can make them fail. `tests/test_pipeline.py` breaks a
copy of the data four ways and checks that the build fails on the right test each time:

1. A later stock report with negative stock issued: `assert_no_negative_stock`.
2. A register entry in an area that does not exist: the `accepted_values` test for `lga_code`.
3. Every June stock report removed: `assert_all_months_have_normal_volume`.
4. Nothing submitted after October: `assert_stock_is_fresh`.

## Adding new data

The two fact tables (`fct_stock_monthly`, `fct_survey_visit`) are incremental: a run adds only
rows at or after the newest row already loaded, and a row seen twice is replaced, not added.
`tests/test_incremental.py` loads the data in two steps, then loads it once in full, and checks
the tables are identical. It then runs the pipeline again with no new data and checks nothing
changes.

The raw files are checked first (`make contract`). A renamed, missing, extra or reordered column
stops the build with a message that names the file and the column. `dim_facility` and
`fct_stock_monthly` also carry a dbt model contract, so a change in a column name or type fails
the build.

## Problems I fixed while building it

- A test counted `F90` (a facility with a badly typed id) as an unknown facility, because the
  code starts with F9. The test was wrong, not the pipeline. It now reads the number in the id.
- A test that checks the latest submission wins grouped the raw ids before they were fixed,
  so `F12` and `F0012` counted as two facilities. It now fixes the id first.
- dbt warned that `send_anonymous_usage_stats` had moved from `profiles.yml` to
  `dbt_project.yml`. Moved.

## Limits

- The data is made up and the errors are ones I planted. "Found every planted error" shows the
  checks work for those errors. It does not show they would find every error in real data.
- The six data areas and five commodities are fixed in the generator. A new commodity needs a
  row in `dbt/seeds/commodity_units.csv` and a line in the generator.
- Versions are pinned in `requirements.lock`: dbt-core 1.12.8, dbt-duckdb 1.12.0, DuckDB 2.0.1.
  dbt v2 is still a release candidate and is not used.
- CI runs on Python 3.12 only.
- The incremental rule uses the submission date. A report that arrives after a later one has
  already been loaded, and carries an older date, would be missed until the next full refresh.
- The scheduled run reads the same made-up files every time. It shows the schedule, the alert
  on a failed test and the report. It does not read a live feed.

## Sources

- [DHIS2 documentation, aggregate system design](https://docs.dhis2.org/en/implement/database-design/aggregate-system-design/data-elements-and-custom-dimensions.html)
- [The Logistics Handbook, second edition, 2011](https://pdf.usaid.gov/pdf_docs/pnaeb974.pdf), USAID | DELIVER PROJECT
