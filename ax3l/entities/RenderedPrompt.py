"""The exact message and render inputs for one private Astra session."""

from dataclasses import dataclass
from hashlib import sha256
import json


@dataclass(frozen=True)
class RenderedPrompt:
    text: str
    template: str
    variables: dict
    sources: dict[str, str]

    def manifest(self) -> dict:
        revision = json.dumps(self.sources, sort_keys=True, separators=(",", ":"))
        return dict(template=self.template, sources=self.sources, variables=self.variables,
                    template_sha256=sha256(revision.encode()).hexdigest(),
                    prompt_sha256=sha256(self.text.encode()).hexdigest())
