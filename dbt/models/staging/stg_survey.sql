-- Every raw survey row. visit_rank 1 is the latest visit for a facility, month and commodity.
with typed as (
    select
        submission_id,
        {{ clean_facility_id('facility_id') }} as facility_id,
        cast(visit_date as date) as visit_date,
        date_trunc('month', cast(visit_date as date)) as report_month,
        trim(enumerator_code) as enumerator_code,
        upper(trim(commodity)) as commodity,
        try_cast(observed_count as integer) as observed_count
    from {{ raw_csv('survey_submissions') }}
)
select
    *,
    row_number() over (
        partition by facility_id, report_month, commodity
        order by visit_date desc, submission_id desc
    ) as visit_rank
from typed
