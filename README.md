# facility-data-pipeline

A data pipeline for health facility stock, survey and indicator data. It runs on made-up data
and ends with clean tables, 29 data tests and a report of what it rejected and why.

```
make all
```

That one command builds a virtual environment, generates the data, builds the tables with
dbt and DuckDB, runs every test and writes `outputs/report.md`. It needs Python 3.12 and make.

## What is in it

- `generator/`: a seeded generator. Same seed, same files. It plants known errors and writes
  a count of each to `_planted_errors.json`.
- `dbt/`: the models (staging, then marts), the data tests and one seed.
- `scripts/report.py`: compares planted errors with errors found.
- `tests/`: 13 pytest tests, including the ones that run the whole pipeline.
- `docs/design.md`: the design, the rules and what "done" means.

## Result

On the generated data the pipeline kept 9,000 stock reports (150 facilities, 12 months, 5
commodities). It rejected 249 stock rows: 159 replaced by a later submission and 90 from
facilities that are not in the register. It also fixed 192 badly typed facility ids. The full
table of planted errors against errors found is in [outputs/report.md](outputs/report.md).
Every row matches.

## Proof that the tests catch errors

Passing tests prove little unless a bad row can make them fail. `tests/test_pipeline.py` does
two things on a copy of the data:

1. It adds a later stock report with negative stock issued. The build fails on
   `assert_no_negative_stock`.
2. It adds a register entry in an area that does not exist. The build fails on the
   `accepted_values` test for `lga_code`.

## What broke while building it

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

## Sources

- [DHIS2 documentation, aggregate system design](https://docs.dhis2.org/en/implement/database-design/aggregate-system-design/data-elements-and-custom-dimensions.html)
- [The Logistics Handbook, second edition, 2011](https://pdf.usaid.gov/pdf_docs/pnaeb974.pdf), USAID | DELIVER PROJECT
