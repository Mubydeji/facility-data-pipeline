-- Every raw indicator row. Blank and "NA" values become null. update_rank 1 is the latest update.
with typed as (
    select
        {{ clean_facility_id('org_unit') }} as facility_id,
        cast(strptime(period, '%Y%m') as date) as report_month,
        trim(data_element) as data_element,
        try_cast(value as integer) as value,
        cast(last_updated as date) as last_updated
    from {{ raw_csv('indicators') }}
)
select
    *,
    row_number() over (
        partition by facility_id, report_month, data_element
        order by last_updated desc
    ) as update_rank
from typed
