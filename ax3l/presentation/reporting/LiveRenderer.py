"""Render public record configurations and replay pages without private reports."""

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape


class LiveRenderer:
    def __init__(self):
        self._templates = Environment(
            loader=FileSystemLoader(Path(__file__).with_name("templates")),
            autoescape=select_autoescape(["html"]),
        )

    def configuration(self, record: dict, config: dict) -> bytes:
        return self._templates.get_template("live_record.html").render(
            record=record, config=json.dumps(config, indent=2, ensure_ascii=False),
        ).encode("utf-8")

    def game(self, record: dict, gif_url: str, config_url: str) -> bytes:
        return self._templates.get_template("live_record.html").render(
            record=record, gif_url=f"../{gif_url}", config_url=f"../{config_url}",
        ).encode("utf-8")
