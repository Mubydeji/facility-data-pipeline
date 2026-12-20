-- Every raw row that did not reach a fact table, and why.
select 'stock_report' as source, report_id as record_id, facility_id, 'unknown_facility' as reason
from {{ ref('stg_stock_report') }}
where facility_id not in (select facility_id from {{ ref('dim_facility') }})
union all
select 'stock_report', report_id, facility_id, 'superseded_submission'
from {{ ref('stg_stock_report') }}
where submission_rank > 1 and facility_id in (select facility_id from {{ ref('dim_facility') }})
union all
select 'survey', submission_id || '/' || commodity, facility_id, 'unknown_facility'
from {{ ref('stg_survey') }}
where facility_id not in (select facility_id from {{ ref('dim_facility') }})
union all
select 'survey', submission_id || '/' || commodity, facility_id, 'superseded_visit'
from {{ ref('stg_survey') }}
where visit_rank > 1 and facility_id in (select facility_id from {{ ref('dim_facility') }})
union all
select 'indicator', facility_id || '/' || strftime(report_month, '%Y%m') || '/' || data_element,
    facility_id, 'unknown_facility'
from {{ ref('stg_indicator') }}
where facility_id not in (select facility_id from {{ ref('dim_facility') }})
union all
select 'indicator', facility_id || '/' || strftime(report_month, '%Y%m') || '/' || data_element,
    facility_id, 'superseded_update'
from {{ ref('stg_indicator') }}
where update_rank > 1 and facility_id in (select facility_id from {{ ref('dim_facility') }})
