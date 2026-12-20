{{ config(
    materialized='incremental',
    unique_key=['facility_id', 'report_month', 'commodity'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}

-- One row per facility, month and commodity: the latest submission, for known facilities only.
select
    s.report_id,
    s.facility_id,
    s.report_month,
    s.commodity,
    s.opening_balance,
    s.received,
    s.issued,
    s.closing_balance,
    s.opening_balance + s.received - s.issued as expected_closing,
    case
        when s.opening_balance is null or s.received is null or s.issued is null or s.closing_balance is null
            then null
        else s.closing_balance = s.opening_balance + s.received - s.issued
    end as reconciles,
    s.submitted_date,
    date_diff('day', last_day(s.report_month), s.submitted_date) as days_after_month_end,
    date_diff('day', last_day(s.report_month), s.submitted_date) > 15 as is_late,
    s.closing_balance = 0 as is_stockout
from {{ ref('stg_stock_report') }} s
inner join {{ ref('dim_facility') }} d on d.facility_id = s.facility_id
where s.submission_rank = 1
{% if is_incremental() %}
  -- Only rows at or after the newest row already loaded. The same row twice is replaced, not added.
  and s.submitted_date >= (select coalesce(max(submitted_date), date '1900-01-01') from {{ this }})
{% endif %}
