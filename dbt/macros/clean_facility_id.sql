{# F12, f0012 and " F0012 " all become F0012. A value with no digits becomes F0000, which matches no facility. #}
{% macro clean_facility_id(column) -%}
('F' || lpad(regexp_extract({{ column }}, '(\d+)', 1), 4, '0'))
{%- endmacro %}
