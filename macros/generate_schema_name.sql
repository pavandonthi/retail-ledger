{% macro generate_schema_name(custom_schema_name, node) -%}
    {# Keep isolated builds, including fixtures, inside their own schema. #}
    {%- if target.schema == 'staging' and custom_schema_name is not none -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}
    {%- endif -%}
{%- endmacro %}
