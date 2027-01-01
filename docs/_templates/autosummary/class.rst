{%- set cls = import_by_name(fullname) -%}
{{ objname }}
{{ "=" * objname|length }}

.. currentmodule:: {{ module }}

.. autoclass:: {{ objname }}

{% for heading, names in group_attributes(cls).items() %}
{{ heading }}
{{ "-" * heading|length }}

{% for name in names %}
{%- if heading == "Values" %}
.. autoattribute:: {{ objname }}.{{ name }}
{%- else %}
.. py:attribute:: {{ objname }}.{{ name }}
   :type: {{ find_type(cls, name) }}

   {{ describe_attribute(cls, name) | indent(3) }}
{%- endif %}

{% endfor %}
{% endfor %}
{%- set methods = group_methods(cls) %}
{%- for heading, names in methods.items() %}
{{ heading }}
{{ "-" * heading|length }}

.. autosummary::
   :nosignatures:

{% for name in names %}
   ~{{ objname }}.{{ name }}
{%- endfor %}

{% for name in names %}
.. automethod:: {{ objname }}.{{ name }}
{% endfor %}
{% endfor %}
{%- set inherited = list_inherited(cls) %}
{%- if inherited %}
Inherited members
-----------------
{% for parent, names in inherited.items() %}
From :class:`{{ parent }}`: {% for name in names %}:any:`{{ name }} <{{ module }}.{{ parent }}.{{ name }}>`{{ ", " if not loop.last }}{% endfor %}.
{% endfor %}
{%- endif %}
