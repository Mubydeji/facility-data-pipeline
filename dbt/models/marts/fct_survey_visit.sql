{{ config(
    materialized='incremental',
    unique_key=['facility_id', 'report_month', 'commodity'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}

-- One row per facility, month and commodity: the latest visit, for known facilities only.
select
    s.submission_id,
    s.facility_id,
    s.report_month,
    s.visit_date,
    s.enumerator_code,
    s.commodity,
    s.observed_count
from {{ ref('stg_survey') }} s
inner join {{ ref('dim_facility') }} d on d.facility_id = s.facility_id
where s.visit_rank = 1
{% if is_incremental() %}
  -- Only rows at or after the newest row already loaded. The same row twice is replaced, not added.
  and s.visit_date >= (select coalesce(max(visit_date), date '1900-01-01') from {{ this }})
{% endif %}
