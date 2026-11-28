"""Persist simulation prompt settings through the shared event database."""

import json

from ax3l.constants.DEventCategory import DEventCategory as Events
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.EventLogDb import EventLogDb


class SimulationSettingsDb:
    def __init__(self, db: DbMgr):
        self._db = db

    def show_reasoning(self) -> bool:
        rows = self._db.query("""
            SELECT m.content FROM events e JOIN event_messages m USING (event_id)
            WHERE e.category = %s AND e.name = %s
            ORDER BY e.event_id DESC LIMIT 1
        """, (Events.Configuration.CATEGORY, Events.Configuration.SIMULATION_SETTINGS_UPDATED))
        return json.loads(rows[0]["content"])["show_reasoning"] if rows else True

    def set_show_reasoning(self, show_reasoning: bool) -> None:
        EventLogDb(self._db).log(
            Events.Configuration.SIMULATION_SETTINGS_UPDATED, Events.Configuration.CATEGORY, "INFO",
            json.dumps(dict(show_reasoning=show_reasoning)),
        )
