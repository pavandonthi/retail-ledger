{% macro customer_key(column) -%}
    coalesce('customer:' || nullif(trim({{ column }}), ''), 'unknown')
{%- endmacro %}
