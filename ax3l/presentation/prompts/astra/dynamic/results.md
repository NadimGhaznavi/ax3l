{% if results is not none %}

## Experimental results for {{ results.trial }}

| Master seed | Epochs | High score |
| --- | ---: | ---: |
{% for run in results.runs -%}
| {{ run.seed }} | {{ "{:,}".format(run.epochs) }} | {{ run.high_score }} |
{% endfor %}
Average high score — {% if results.kpi is none %}pending{% else %}{{ "%.4f"|format(results.kpi) }}{% endif %}
{% endif -%}
