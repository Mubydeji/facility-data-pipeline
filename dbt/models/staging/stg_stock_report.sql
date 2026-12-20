-- Every raw stock row, typed and in base units. submission_rank 1 is the latest submission for
-- a facility, month and commodity. Rows ranked 2 or more were replaced by a later submission.
with raw as (
    select * from {{ raw_csv('stock_reports') }}
),
units as (
    select * from {{ ref('commodity_units') }}
),
typed as (
    select
        r.report_id,
        {{ clean_facility_id('r.facility_id') }} as facility_id,
        cast(r.report_month || '-01' as date) as report_month,
        upper(trim(r.commodity)) as commodity,
        lower(trim(r.unit)) as reported_unit,
        case when lower(trim(r.unit)) = 'box' then u.box_size else 1 end as unit_multiplier,
        try_cast(r.opening_balance as double) as opening_raw,
        try_cast(r.received as double) as received_raw,
        try_cast(r.issued as double) as issued_raw,
        try_cast(r.closing_balance as double) as closing_raw,
        cast(r.submitted_date as date) as submitted_date
    from raw r
    left join units u on u.commodity = upper(trim(r.commodity))
)
select
    report_id,
    facility_id,
    report_month,
    commodity,
    reported_unit,
    cast(round(opening_raw * unit_multiplier) as integer) as opening_balance,
    cast(round(received_raw * unit_multiplier) as integer) as received,
    cast(round(issued_raw * unit_multiplier) as integer) as issued,
    cast(round(closing_raw * unit_multiplier) as integer) as closing_balance,
    submitted_date,
    row_number() over (
        partition by facility_id, report_month, commodity
        order by submitted_date desc, report_id desc
    ) as submission_rank
from typed
