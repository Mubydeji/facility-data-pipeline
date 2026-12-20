select facility_id, report_month, malaria_tests, malaria_positive
from {{ ref('fct_indicator_monthly') }}
where malaria_positive > malaria_tests
