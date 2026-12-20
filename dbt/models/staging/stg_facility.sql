-- One row per facility. When the register holds the same facility twice, the latest update wins.
with cleaned as (
    select
        {{ clean_facility_id('facility_id') }} as facility_id,
        trim(facility_name) as facility_name,
        upper(trim(lga_code)) as lga_code,
        trim(facility_type) as facility_type,
        trim(ownership) as ownership,
        cast(registered_date as date) as registered_date,
        cast(updated_date as date) as updated_date
    from {{ raw_csv('facility_register') }}
),
ranked as (
    select *, row_number() over (partition by facility_id order by updated_date desc) as rn
    from cleaned
)
select * exclude (rn) from ranked where rn = 1
