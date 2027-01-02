"""Render one conversation from the designer’s current Markdown templates."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, FunctionLoader, StrictUndefined

from ax3l.entities.RenderedPrompt import RenderedPrompt


class AstraPrompts:
    def __init__(self, root: Path = Path(__file__).with_name("prompts") / "astra"):
        self.loader = FileSystemLoader(root)

    def _render(self, template: str, **variables) -> RenderedPrompt:
        # A new environment per conversation keeps included files current.
        # Capture the source at load time so later edits cannot change the record.
        sources = {}

        def load(name):
            source, filename, _ = self.loader.get_source(environment, name)
            sources[name] = source
            return source, filename, None

        environment = Environment(loader=FunctionLoader(load), undefined=StrictUndefined,
                                  autoescape=False, keep_trailing_newline=True)
        text = environment.get_template(template).render(**variables)
        return RenderedPrompt(text, template, variables, sources)

    def experiment(self, *, defaults: str, epochs: int, seed_count: int) -> RenderedPrompt:
        return self._render("experiment.md", defaults=defaults,
                            scoring=dict(epochs=epochs, seed_count=seed_count))

    def feedback(self, *, context: str, submission: str, observations: str) -> RenderedPrompt:
        return self._render("feedback.md", context=context, submission=submission,
                            observations=observations)
