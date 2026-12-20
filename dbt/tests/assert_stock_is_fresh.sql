-- The data was taken on 1 March 2026. The newest stock report must be less than 30 days older.
-- If the feed stops, this fails instead of the tables quietly going stale.
select max(submitted_date) as newest_report
from {{ ref('fct_stock_monthly') }}
having max(submitted_date) < date '2026-03-01' - interval 30 day
