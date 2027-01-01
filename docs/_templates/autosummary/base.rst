{% set title = objname.rpartition(".")[2] -%}
{{ title }}
{{ "=" * title|length }}

.. currentmodule:: {{ module }}

.. auto{{ objtype }}:: {{ objname }}
{% set figure = find_figure(fullname) %}
{%- if figure %}
.. {{ figure }}
{% endif %}
{%- set call = describe_call(fullname) %}
{%- if call %}
.. seealso::

   {{ call }}
{% endif %}
