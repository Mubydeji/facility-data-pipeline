-- One row per area and month: how many facilities reported, how many on time, and stock problems.
with reports as (
    select d.lga_code, f.report_month, f.facility_id, f.is_late, f.is_stockout, f.reconciles
    from {{ ref('fct_stock_monthly') }} f
    inner join {{ ref('dim_facility') }} d on d.facility_id = f.facility_id
),
registered as (
    select lga_code, count(*) as facilities_registered from {{ ref('dim_facility') }} group by lga_code
)
select
    r.lga_code,
    r.report_month,
    g.facilities_registered,
    count(distinct r.facility_id) as facilities_reporting,
    count(distinct r.facility_id) * 1.0 / g.facilities_registered as reporting_rate,
    count(*) as stock_reports,
    avg(case when r.is_late then 0.0 else 1.0 end) as on_time_rate,
    sum(case when r.is_stockout then 1 else 0 end) as stockout_reports,
    sum(case when r.reconciles = false then 1 else 0 end) as reports_that_do_not_reconcile
from reports r
inner join registered g on g.lga_code = r.lga_code
group by r.lga_code, r.report_month, g.facilities_registered
