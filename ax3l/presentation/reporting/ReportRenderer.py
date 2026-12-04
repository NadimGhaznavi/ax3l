"""Build HTML reports and keep template configuration beside its assets."""

import json
from pathlib import Path
import socket

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ax3l.activity.ExperimentHighscores import highscores
from ax3l.activity.ScoreDistribution import distribution
from ax3l.activity.SimulationMetrics import metrics
from ax3l.constants.DAx3l import DAx3l
from ax3l.constants.DEventCategory import DEventCategory as Events
from ax3l.constants.DLabel import FIELD_TO_LABEL_MAP
from ax3l.constants.DReportMgr import DReportMgr
from ax3l.presentation.reporting.ExperimentStatus import experiment_sections, experiment_summary, experiment_totals
from ax3l.presentation.reporting.MarkdownReport import markdown_html
from ax3l.presentation.reporting.PromptReport import parts, summary
from ax3l.presentation.reporting.ReplyReport import fields, reply_summary, reasoning_content
from ax3l.presentation.reporting.SimulationBoard import board_svg
from ax3l.presentation.reporting.ToolResult import tool_result_html


class ReportRenderer:
    def __init__(self):
        self._templates = Environment(
            loader=FileSystemLoader(Path(__file__).with_name("templates")),
            autoescape=select_autoescape(["html"]),
        )
        self._templates.globals.update(
            field_labels=FIELD_TO_LABEL_MAP, application_version=DAx3l.VERSION,
            application_codename=DAx3l.CMDB_CODENAME, event_label=Events.label,
            event_choices={category.CATEGORY: sorted(set(category.LABELS.values()))
                           for category in Events.ALL},
            event_catalog={category.CATEGORY: category.LABELS for category in Events.ALL},
            prompt_label=Events.Conversation.LABELS[Events.Conversation.PROMPT],
            simulation_events=Events.SnakeLab,
            request_timeout_seconds=DReportMgr.REQUEST_TIMEOUT_SECONDS,
        )

    def _render(self, template: str, **values) -> bytes:
        return self._templates.get_template(template).render(**values).encode("utf-8")

    def overview(self, data: dict) -> bytes:
        current = data["current_run"]
        values = {key: value for key, value in data.items() if key not in ("current_run", "experiment")}
        sections = experiment_sections(data["experiment"])
        experiment = experiment_summary(data["experiment"], sections)
        stages = sections + ([experiment["simulation"]] if experiment["simulation"] else [])
        return self._render("reports.html", hostname=socket.gethostname(),
                            current_board_svg=board_svg(current.get("high_score_snapshot"))
                            if current else None,
                            experiment_sections=sections, experiment_totals=experiment_totals(stages),
                            experiment_summary=experiment,
                            experiment_navigation=data["experiment"]["navigation"],
                            experiment_id=data["experiment"]["state"].experiment_id
                            if data["experiment"]["state"] else "", **values)

    def events(self, entries: list[dict], *, has_more: bool | None = None) -> bytes:
        events = []
        for original in entries:
            event = dict(original)
            if event["category"] == Events.Conversation.CATEGORY:
                if event["name"] == Events.Conversation.RESPONSE:
                    event["reply_text"] = reply_summary(event["content"])
                elif event["name"] == Events.Conversation.PROMPT:
                    event["prompt_text"] = summary(json.loads(event["content"]))
            elif event["category"] == Events.LLM.CATEGORY and event["name"] == Events.LLM.RESPONSE_CAPTURED:
                capture = json.loads(event["content"])["capture"]
                event["reply_text"] = f"Captured output ({capture['status'].replace('_', ' ')})"
                event["has_reason"] = bool(reasoning_content(event["content"]))
            events.append(event)
        return self._render("events.html", events=events,
                            has_more=len(events) == 500 if has_more is None else has_more)

    def event(self, event: dict, *, reason: bool = False, preview: bool = False) -> bytes | None:
        if reason:
            text = reasoning_content(event["content"])
            if event["name"] not in (Events.Conversation.RESPONSE, Events.LLM.RESPONSE_CAPTURED) or not text:
                return None
            captured = event["name"] == Events.LLM.RESPONSE_CAPTURED
            return self._render("reply.html", event=event, reply_text=text, sections=[],
                                page_title=f"Reason #{event['event_id']}", message_title="Reason",
                                back_url=f"/events/{event['event_id']}" if captured else "/golden-configurations",
                                back_label="Back to captured output" if captured else "Back to golden configurations",
                                capture=json.loads(event["content"])["capture"] if captured else None,
                                preview=preview, markdown_html=markdown_html)
        if event["name"] == Events.Conversation.PROMPT:
            return self._render("prompt.html", event=event, parts=parts(json.loads(event["content"])),
                                preview=preview, markdown_html=markdown_html)
        try:
            response = json.loads(event["content"])
        except json.JSONDecodeError:
            return self._render("reply.html", event=event, reply_text=event["content"], sections=[])
        if not isinstance(response, dict):
            return self._render("reply.html", event=event, reply_text=event["content"],
                                sections=[("Response", fields(response))])
        groups = ("choices", "usage", "timings")
        sections = [("Response", fields({key: value for key, value in response.items() if key not in groups}))]
        sections.extend((key, fields(response[key], key)) for key in groups if key in response)
        if event["name"] == Events.LLM.RESPONSE_CAPTURED:
            reply = reply_summary(event["content"]) if response["choices"] else ""
            text = "\n\n".join(filter(None, (reasoning_content(event["content"]), reply)))
            if not text:
                text = ("Waiting for output from the LLM." if response["capture"]["status"] == "in_progress"
                        else "No output was received from the LLM.")
            return self._render("reply.html", event=event, reply_text=text, sections=sections,
                                page_title=f"Captured output #{event['event_id']}",
                                message_title="Captured reasoning and response", capture=response["capture"])
        return self._render("reply.html", event=event, reply_text=reply_summary(event["content"]), sections=sections)

    def tool_result(self, event: dict) -> bytes:
        return self._render("tool_result.html", event=event, result_html=tool_result_html(event))

    def golden_configurations(self, configurations: list[dict]) -> bytes:
        values = [dict(config, has_reason=bool(reasoning_content(config.get("response"))))
                  for config in configurations]
        return self._render("golden_configurations.html", configs=values)

    def simulation_metrics(self, history: list[dict], bucket_size: int) -> bytes:
        return self._render("simulation_metrics.html", **metrics(history, bucket_size))

    def experiment_highscores(self, history: list[dict], submitted: int) -> bytes:
        return self._render("experiment_highscores.html", **highscores(history, submitted))

    def score_distribution(self, scores: dict[int, int | None]) -> bytes:
        return self._render("score_distribution.html", **distribution(scores))

    def simulation(self, data: dict) -> bytes:
        return self._render("simulation_run.html", board_svg=board_svg(data["run"].get("high_score_snapshot")), **data)

    def configuration(self, run_id: str, config: dict) -> bytes:
        return self._render("config.html", run_id=run_id, rows=fields(config))
