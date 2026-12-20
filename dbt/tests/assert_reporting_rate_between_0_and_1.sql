select lga_code, report_month, reporting_rate
from {{ ref('mart_lga_summary') }}
where reporting_rate < 0 or reporting_rate > 1
