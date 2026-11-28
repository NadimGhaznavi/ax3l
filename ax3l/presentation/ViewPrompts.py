"""Render separate result evaluation and configuration prompts for each view."""

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ax3l.constants.DViewConversation import DViewConversation
from ax3l.entities.ExperimentView import ExperimentView
from ax3l.presentation.RunComparisonImage import run_comparison_image


class ViewPrompts:
    def __init__(self):
        self._templates = Environment(
            loader=FileSystemLoader(Path(__file__).with_name("prompts")),
            undefined=StrictUndefined, autoescape=False, keep_trailing_newline=True,
        )

    def render(self, view: ExperimentView, context: dict, *, no_history: bool = False,
               duplicate: bool = False, invalid: bool = False,
               show_reasoning: bool = True) -> list[dict]:
        folder = "selections-no-history" if no_history else "selections"
        prompt = self._templates.get_template(f"{folder}/{view.name}.md").render(
            **context, historical_simulation_json=json.dumps(
                context["historical_simulation_data"], indent=2, allow_nan=False),
        )
        if invalid:
            notice = self.render_invalid_proposal(context["rejected_hypothesis"], context["rejected_values"])
            prompt = notice + "\n\n" + prompt
        elif duplicate:
            notice = self._templates.get_template("common/duplicate-configuration.md").render(**context)
            prompt = notice.strip() + "\n\n" + prompt
        image = run_comparison_image(view, context["reference_episodes"],
                                     None if no_history else context["latest_episodes"])
        return [dict(type="text", text=self._reasoning_prompt(prompt, show_reasoning)),
                dict(type="image_url", image_url=dict(url=image))]

    def _reasoning_prompt(self, prompt: str, show_reasoning: bool) -> str:
        if show_reasoning:
            return prompt
        instruction = self._templates.get_template("common/no-reasoning.md").render().strip()
        return prompt.rstrip() + "\n\n" + instruction + "\n"

    def render_invalid_proposal(self, hypothesis: str, values: object) -> str:
        return self._templates.get_template("common/invalid-configuration.md").render(
            rejected_hypothesis=hypothesis, rejected_values=values,
        ).strip()

    def render_evaluation(self, view: ExperimentView, context: dict, *, show_reasoning: bool = True) -> list[dict]:
        prompt = self._templates.get_template(f"evaluations/{view.name}.md").render(
            **context, observations_max_length=DViewConversation.OBSERVATIONS_MAX_LENGTH,
        )
        image = run_comparison_image(view, context["reference_episodes"], context["latest_episodes"])
        return [dict(type="text", text=self._reasoning_prompt(prompt, show_reasoning)),
                dict(type="image_url", image_url=dict(url=image))]
