-- One row per facility and month. A positive count above the test count cannot be true.
-- It is set to null and flagged, so the error stays visible and does not enter any total.
with latest as (
    select s.*
    from {{ ref('stg_indicator') }} s
    inner join {{ ref('dim_facility') }} d on d.facility_id = s.facility_id
    where s.update_rank = 1
),
wide as (
    select
        facility_id,
        report_month,
        max(case when data_element = 'malaria_tests' then value end) as malaria_tests,
        max(case when data_element = 'malaria_positive' then value end) as malaria_positive_reported,
        max(case when data_element = 'ors_zinc_treatments' then value end) as ors_zinc_treatments,
        max(case when data_element = 'deliveries' then value end) as deliveries
    from latest
    group by facility_id, report_month
)
select
    facility_id,
    report_month,
    malaria_tests,
    case when malaria_positive_reported > malaria_tests then null else malaria_positive_reported end
        as malaria_positive,
    coalesce(malaria_positive_reported > malaria_tests, false) as positive_exceeds_tests,
    ors_zinc_treatments,
    deliveries
from wide
