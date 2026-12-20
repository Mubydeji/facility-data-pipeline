{# Read one raw file as text. Types are set in the staging models, so a bad value cannot stop the read. #}
{% macro raw_csv(name) -%}
read_csv('{{ env_var("RAW_DIR") }}/{{ name }}.csv', header = true, all_varchar = true, nullstr = '')
{%- endmacro %}
