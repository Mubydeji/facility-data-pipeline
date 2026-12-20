-- Every month of 2025 must be present, with at least 80% of the usual number of stock reports.
-- A missing month, or a file cut short, makes this fail.
with months as (
    select cast(m as date) as report_month from generate_series(date '2025-01-01', date '2025-12-01', interval 1 month) t(m)
),
counts as (
    select m.report_month, count(f.report_id) as n_reports
    from months m
    left join {{ ref('fct_stock_monthly') }} f on f.report_month = m.report_month
    group by m.report_month
)
select report_month, n_reports
from counts
where n_reports < 0.8 * (select median(n_reports) from counts)
