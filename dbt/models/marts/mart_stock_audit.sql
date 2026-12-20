-- Reported closing stock against what the survey team counted, where both exist.
select
    f.facility_id,
    f.report_month,
    f.commodity,
    f.closing_balance as reported_closing,
    v.observed_count,
    v.observed_count - f.closing_balance as difference,
    abs(v.observed_count - f.closing_balance) * 1.0 / nullif(f.closing_balance, 0) as abs_pct_difference,
    coalesce(abs(v.observed_count - f.closing_balance) > 0.10 * greatest(f.closing_balance, 1), false)
        as differs_more_than_10pct
from {{ ref('fct_stock_monthly') }} f
inner join {{ ref('fct_survey_visit') }} v
    on v.facility_id = f.facility_id and v.report_month = f.report_month and v.commodity = f.commodity
where f.closing_balance is not null and v.observed_count is not null
