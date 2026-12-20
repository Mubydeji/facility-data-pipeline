# Design

## Problem

Health facility data arrives from several places, in different shapes, with errors. A stock
report can come twice. A facility code can be typed three ways. A quantity can be in boxes
when the rest are in units. This project builds one pipeline that turns four raw files into
clean tables, checks them, and says what it threw away and why.

All data here is made up. There is no real facility, place, form or figure in this repo.

## Sources

| File | One row is | Main problems planted |
|---|---|---|
| facility_register.csv | a facility entry | the same facility twice, with an old entry |
| stock_reports.csv | one commodity at one facility in one month | repeat submissions, late reports, missing figures, quantities in boxes, bad ids, unknown facilities, closing stock that does not add up |
| survey_submissions.csv | one commodity counted at one visit | repeat visits, bad ids, unknown facilities, missing counts, counts far from reported stock |
| indicators.csv | one data value (facility, month, data element) | repeat updates, blank and "NA" values, positive tests above tests run, bad ids, unknown facilities |

Facilities are codes F0001 to F0150 in six areas, LGA_A to LGA_F. Five commodities: AL, RDT,
oxytocin, ORS, zinc. Twelve months, January to December 2025.

The indicator file follows the way DHIS2 stores aggregate data: a value is described by a data
element, an organisation unit and a period
([DHIS2 documentation](https://docs.dhis2.org/en/implement/database-design/aggregate-system-design/data-elements-and-custom-dimensions.html)).
The stock report layout (opening balance, received, issued, closing balance) is my own design.
I read [The Logistics Handbook](https://pdf.usaid.gov/pdf_docs/pnaeb974.pdf) (USAID | DELIVER
PROJECT, second edition, 2011) for background on logistics information systems. I did not copy
a form from it and I did not check page numbers.

## Flow

```
generator (seeded)  ->  data/raw/*.csv
                              |
                      dbt staging (views): fix ids, set types, convert boxes to units,
                              |            rank repeat submissions
                      dbt marts (tables):  dim_facility, fct_stock_monthly, fct_survey_visit,
                              |            fct_indicator_monthly, rejected_records,
                              |            mart_stock_audit, mart_lga_summary
                      dbt tests (31)  ->  pass or the build fails
                              |
                      scripts/report.py  ->  outputs/report.md
```

## Rules the pipeline follows

- Facility ids: `F12`, `f0012` and ` F0012 ` all become `F0012`. A row whose id matches no
  facility in the register is rejected, not guessed.
- Repeat submissions: the latest one wins. The others go to `rejected_records` with a reason.
- Boxes: converted to base units with the `commodity_units` seed. Box quantities are stored
  with six decimals, so no rounding loss.
- Bad values are kept and flagged when they can be flagged: a late report has `is_late`, a
  report whose figures do not add up has `reconciles = false`, a missing figure leaves
  `reconciles` empty. One exception: positive tests above tests run cannot be true, so the
  positive count is set to empty and `positive_exceeds_tests` is set.
- Nothing is dropped without a row in `rejected_records`.

## Running it safely

- Contract: `scripts/check_contract.py` compares each raw file's columns with
  `contracts/raw_files.json` before dbt starts.
- Incremental loads: the two fact tables use dbt's `delete+insert` strategy with a key of
  facility, month and commodity. The filter is `>=` on the newest date already loaded, so the
  boundary day is read again and replaced. A rerun is safe.
- Freshness and volume: `assert_stock_is_fresh` and `assert_all_months_have_normal_volume`
  fail when the feed stops or a month is short.
- Schedule: `scheduled-run.yml` runs `make all` every Monday.

## What done means

1. `make all` runs from a clean clone and ends with all data tests passing.
2. CI runs the same thing on every push.
3. A test adds one bad row to the raw data and checks the build fails on the right test.
4. The report compares planted errors with errors found. Every row in that table matches.
