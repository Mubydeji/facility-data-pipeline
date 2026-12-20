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
