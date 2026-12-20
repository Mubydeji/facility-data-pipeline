-- Stock cannot be below zero. Any row returned here is a failure.
select report_id, facility_id, report_month, commodity
from {{ ref('fct_stock_monthly') }}
where opening_balance < 0 or received < 0 or issued < 0 or closing_balance < 0
