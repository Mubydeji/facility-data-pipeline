select report_id, report_month
from {{ ref('fct_stock_monthly') }}
where report_month < date '2025-01-01' or report_month > date '2025-12-01'
