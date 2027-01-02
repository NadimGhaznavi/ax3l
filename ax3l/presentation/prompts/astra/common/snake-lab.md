# Snake Lab {{ release }} · Contents

{% for name, item in tree.items() recursive -%}
{{ "  " * (loop.depth - 1) }}- {% if item is string %}[`{{ name }}`]({{ item }})
{% else %}**{{ name }}/**
{{ loop(item.items()) }}{% endif -%}
{% endfor -%}
