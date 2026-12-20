-- The data was taken on 1 March 2026. A later submission date is an error.
select report_id, submitted_date
from {{ ref('fct_stock_monthly') }}
where submitted_date > date '2026-03-01'
