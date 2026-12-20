select
    facility_id,
    facility_name,
    lga_code,
    facility_type,
    ownership,
    registered_date
from {{ ref('stg_facility') }}
